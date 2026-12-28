"""Takes jobs from a Redis stream, analyses the song and saves the result."""

import json
import logging
import os
import signal
import socket
import threading
from pathlib import Path

import redis

from analysis import BadSong, find_bpm, find_key, load_audio
from job import Job, parse_job

JOB_VERSION = 1
GROUP = "workers"
MAX_ATTEMPTS = 3

ANALYSES = {
    "bpm": lambda path: find_bpm(load_audio(path)),
    "key": lambda path: find_key(load_audio(path)),
}

log = logging.getLogger("worker")


class Worker:
    def __init__(self, client, data_dir, queue, name, claim_after, analyses, wait=2):
        self.redis = client
        self.data_dir = Path(data_dir)
        self.queue = queue
        self.name = name
        self.claim_after_ms = int(claim_after * 1000)
        self.analyses = analyses
        self.wait_ms = int(wait * 1000)

    def create_group(self):
        try:
            # id="0" also gives us jobs that arrived before the first worker started.
            self.redis.xgroup_create(self.queue, GROUP, id="0", mkstream=True)
        except redis.ResponseError as error:
            if "BUSYGROUP" not in str(error):  # BUSYGROUP: another worker already made it.
                raise

    def run_once(self) -> bool:
        """Do one job. Return False if there was none."""
        entry = self.take_job()
        if entry is None:
            return False
        entry_id, fields = entry
        try:
            job = parse_job(fields["job"])
        except (ValueError, KeyError, TypeError):
            log.error("removed a message that is not a job: %s", fields)
            self.finish(entry_id)
            return True

        try:
            self.check(job, entry_id)
            self.redis.hset(status_key(job), job.type, "running")
            result = self.analyses[job.type](self.data_dir / job.input)
            self.save_result(job, result)
        except BadSong as error:
            log.warning("%s of song %s failed: %s", job.type, job.song_id, error)
            self.finish(entry_id, job, {job.type: "failed", f"{job.type}:error": str(error)})
        except Exception:
            # Without an acknowledgement, a worker takes the job again after claim_after.
            log.exception("%s of song %s stopped, it will be tried again", job.type, job.song_id)
        else:
            log.info("%s of song %s is done: %s", job.type, job.song_id, result)
            self.finish(entry_id, job, {job.type: "done"})
        return True

    def take_job(self):
        # Jobs of dead workers come first, because they already waited longer.
        _, entries, _ = self.redis.xautoclaim(
            self.queue, GROUP, self.name, min_idle_time=self.claim_after_ms, count=1
        )
        if not entries:
            streams = self.redis.xreadgroup(GROUP, self.name, {self.queue: ">"}, count=1, block=self.wait_ms)
            entries = streams[0][1] if streams else []
        return entries[0] if entries else None

    def check(self, job: Job, entry_id):
        if job.version != JOB_VERSION:
            raise BadSong(f"unknown job version {job.version}")
        if job.type not in self.analyses:
            raise BadSong(f"unknown job type {job.type}")
        # Redis counts the attempts, so the count is correct even if a job kills its worker each time.
        pending = self.redis.xpending_range(self.queue, GROUP, min=entry_id, max=entry_id, count=1)
        if pending and pending[0]["times_delivered"] > MAX_ATTEMPTS:
            raise BadSong(f"stopped after {MAX_ATTEMPTS} attempts")

    def save_result(self, job: Job, result: dict):
        path = self.data_dir / "songs" / job.song_id / f"{job.type}.json"
        # Two workers can do the same job at the same time, so each one needs its own temporary file.
        temporary = path.with_name(f"{path.name}.{self.name}.tmp")
        with open(temporary, "w") as f:
            json.dump(result, f)
            f.flush()
            os.fsync(f.fileno())
        temporary.rename(path)

    def finish(self, entry_id, job: Job | None = None, status: dict | None = None):
        """Set the status and remove the job in one transaction."""
        with self.redis.pipeline(transaction=True) as tx:
            if job:
                tx.hset(status_key(job), mapping=status)
            tx.xack(self.queue, GROUP, entry_id)
            # Redis keeps acknowledged entries in the stream, so without this it would grow forever.
            tx.xdel(self.queue, entry_id)
            tx.execute()


def status_key(job: Job) -> str:
    return f"song:{job.song_id}"


def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    host, _, port = os.environ.get("REDIS_ADDR", "localhost:6379").partition(":")
    worker = Worker(
        # The Redis library stops waiting after 5 seconds by default. Worker.wait must stay below that.
        redis.Redis(host=host, port=int(port or 6379), password=os.environ.get("REDIS_PASSWORD"), decode_responses=True),
        data_dir=os.environ.get("DATA_DIR", "data"),
        queue=os.environ.get("QUEUE", "jobs:light"),
        name=socket.gethostname(),  # In a container, this is the container or pod name.
        # It must be longer than the longest job, or two workers do the same job.
        claim_after=float(os.environ.get("CLAIM_AFTER_SECONDS", "120")),
        analyses=ANALYSES,
    )

    # Kubernetes sends SIGTERM before it stops a pod. The worker then completes its current job.
    stop = threading.Event()
    for signal_number in (signal.SIGTERM, signal.SIGINT):
        signal.signal(signal_number, lambda *_: stop.set())

    log.info("worker %s waits for jobs in %s", worker.name, worker.queue)
    while not stop.is_set():
        try:
            worker.create_group()
            while not stop.is_set():
                worker.run_once()
        except redis.RedisError as error:
            log.error("Redis is not available: %s", error)
            stop.wait(2)
    log.info("worker stopped")


if __name__ == "__main__":
    main()
