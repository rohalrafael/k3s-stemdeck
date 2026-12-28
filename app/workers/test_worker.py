import json
import uuid

import pytest
import redis

from analysis import BadSong
from worker import GROUP, Worker

# The tests use a real Redis, because the behaviour of its streams is what we want to test.
# Start it with: docker run --rm -d --name windhelm-test-redis -p 127.0.0.1:6390:6379 redis:8.12.2
TEST_REDIS = {"host": "localhost", "port": 6390}


class Setup:
    """One queue for each test, and one uploaded song."""

    def __init__(self, data_dir):
        self.redis = redis.Redis(**TEST_REDIS, decode_responses=True)
        self.data_dir = data_dir
        self.queue = f"test:{uuid.uuid4()}"
        self.song_id = str(uuid.uuid4())
        self.song_dir = data_dir / "songs" / self.song_id
        self.song_dir.mkdir(parents=True)
        (self.song_dir / "input.wav").write_text("audio")

    def worker(self, analysis, name="worker-1", claim_after=60):
        worker = Worker(self.redis, self.data_dir, self.queue, name, claim_after, {"bpm": analysis}, wait=0.01)
        worker.create_group()
        return worker

    def add_job(self, **changes):
        job = {"version": 1, "song_id": self.song_id, "type": "bpm", "input": f"songs/{self.song_id}/input.wav"}
        self.add_message(json.dumps(job | changes))

    def add_message(self, message):
        self.redis.xadd(self.queue, {"job": message})

    def status(self):
        return self.redis.hgetall(f"song:{self.song_id}")

    def jobs_left(self):
        return self.redis.xlen(self.queue)


@pytest.fixture
def setup(tmp_path):
    s = Setup(tmp_path)
    yield s
    s.redis.delete(s.queue, f"song:{s.song_id}")


def test_saves_result_and_removes_job(setup):
    seen = []

    def analysis(path):
        seen.append((path, setup.status()))
        return {"bpm": 124.0}

    setup.add_job()

    assert setup.worker(analysis).run_once()

    assert seen == [(setup.song_dir / "input.wav", {"bpm": "running"})]
    assert json.loads((setup.song_dir / "bpm.json").read_text()) == {"bpm": 124.0}
    assert sorted(p.name for p in setup.song_dir.iterdir()) == ["bpm.json", "input.wav"]
    assert setup.status() == {"bpm": "done"}
    assert setup.jobs_left() == 0


def test_does_nothing_without_a_job(setup):
    assert not setup.worker(lambda path: {}).run_once()


def test_bad_song_fails_at_once(setup):
    def analysis(path):
        raise BadSong("cannot read audio")

    setup.add_job()
    setup.worker(analysis).run_once()

    assert setup.status() == {"bpm": "failed", "bpm:error": "cannot read audio"}
    assert setup.jobs_left() == 0


def test_takes_job_of_a_dead_worker(setup):
    setup.add_job()
    worker = setup.worker(lambda path: {"bpm": 124.0}, claim_after=0)
    # A worker that takes a job and then dies never acknowledges it.
    setup.redis.xreadgroup(GROUP, "dead-worker", {setup.queue: ">"}, count=1)

    assert worker.run_once()

    assert setup.status() == {"bpm": "done"}
    assert setup.jobs_left() == 0


def test_leaves_job_of_a_busy_worker(setup):
    setup.add_job()
    worker = setup.worker(lambda path: {"bpm": 124.0}, claim_after=60)
    setup.redis.xreadgroup(GROUP, "busy-worker", {setup.queue: ">"}, count=1)

    assert not worker.run_once()
    assert setup.jobs_left() == 1


def test_tries_again_after_unexpected_error(setup):
    results = iter([OSError("storage is away"), {"bpm": 124.0}])

    def analysis(path):
        result = next(results)
        if isinstance(result, Exception):
            raise result
        return result

    setup.add_job()
    worker = setup.worker(analysis, claim_after=0)

    worker.run_once()
    assert setup.status() == {"bpm": "running"}
    assert setup.jobs_left() == 1

    worker.run_once()
    assert setup.status() == {"bpm": "done"}
    assert setup.jobs_left() == 0


def test_gives_up_after_three_attempts(setup):
    attempts = []

    def analysis(path):
        attempts.append(path)
        raise MemoryError

    setup.add_job()
    worker = setup.worker(analysis, claim_after=0)
    for _ in range(4):
        worker.run_once()

    assert len(attempts) == 3
    assert setup.status() == {"bpm": "failed", "bpm:error": "stopped after 3 attempts"}
    assert setup.jobs_left() == 0


@pytest.mark.parametrize(
    "changes, field, reason",
    [
        ({"version": 2}, "bpm", "unknown job version 2"),
        ({"type": "lyrics"}, "lyrics", "unknown job type lyrics"),
    ],
)
def test_refuses_unknown_job(setup, changes, field, reason):
    setup.add_job(**changes)
    setup.worker(lambda path: {"bpm": 124.0}).run_once()

    assert setup.status() == {field: "failed", f"{field}:error": reason}
    assert setup.jobs_left() == 0


@pytest.mark.parametrize("message", ["not json", "[]", "{}"])
def test_removes_message_that_is_not_a_job(setup, message):
    setup.add_message(message)
    setup.worker(lambda path: {"bpm": 124.0}).run_once()

    assert setup.status() == {}
    assert setup.jobs_left() == 0
