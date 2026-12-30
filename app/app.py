"""Accepts a song over HTTP and answers with its BPM and key.

Songs and results are on shared storage, so several copies of this program can work side by side.
"""

import json
import logging
import os
import shutil
import socket
import subprocess
import sys
import threading
import uuid
from pathlib import Path

from flask import Flask, jsonify, request
from waitress import serve
from werkzeug.exceptions import HTTPException

from analysis import BadSong

# The extension only finds honest mistakes early. The analysis proves that the file is audio when it decodes it.
ALLOWED_EXTENSIONS = {".wav", ".mp3", ".flac", ".m4a", ".ogg", ".aiff"}
ANALYSIS_PROGRAM = Path(__file__).with_name("analysis.py")
MAX_ANALYSIS_SECONDS = 300
MAX_WAIT_SECONDS = 60

log = logging.getLogger("app")
# One analysis uses a full CPU and a lot of memory, so several at the same time could overload the node.
one_at_a_time = threading.Lock()


def create_app(data_dir, max_upload_mb=100) -> Flask:
    app = Flask(__name__)
    app.config["MAX_CONTENT_LENGTH"] = max_upload_mb * 1_000_000
    app.json.sort_keys = False
    songs = Path(data_dir) / "songs"

    @app.get("/")
    def front_page():
        """Kubernetes uses this to see if the app is alive. In a pod, the host name is the pod name."""
        return f"{socket.gethostname()} is ready\n", {"Content-Type": "text/plain"}

    @app.post("/songs")
    def upload():
        file = request.files.get("file")
        if file is None:
            return jsonify(error='send the song as form field "file"'), 400
        # Only the extension comes from the user, so a file name cannot change the storage path.
        extension = Path(file.filename or "").suffix.lower()
        if extension not in ALLOWED_EXTENSIONS:
            return jsonify(error=f"file type must be one of: {' '.join(sorted(ALLOWED_EXTENSIONS))}"), 400

        if not one_at_a_time.acquire(timeout=MAX_WAIT_SECONDS):
            return jsonify(error="busy with other songs, try again later"), 503
        song_id = str(uuid.uuid4())
        song_dir = songs / song_id
        try:
            song_dir.mkdir(parents=True)
            song = song_dir / f"input{extension}"
            file.save(song)
            result = analyse(song)
            save_result(song_dir, result)
        except Exception as error:
            shutil.rmtree(song_dir, ignore_errors=True)
            if isinstance(error, BadSong):
                return jsonify(error=str(error)), 422
            # The log gets the details, and the user does not.
            log.exception("song %s", song_id)
            return jsonify(error="the analysis failed"), 500
        finally:
            one_at_a_time.release()
        log.info("song %s: %s", song_id, result)
        return jsonify(song_id=song_id, **result)

    # The uuid converter also protects the storage path: only a real ID can pass it.
    @app.get("/songs/<uuid:song_id>")
    def show(song_id):
        try:
            result = json.loads((songs / str(song_id) / "result.json").read_text())
        except FileNotFoundError:
            return jsonify(error="unknown song"), 404
        return jsonify(song_id=str(song_id), **result)

    @app.errorhandler(HTTPException)
    def show_error_as_json(error):
        return jsonify(error=error.description), error.code

    return app


def analyse(song: Path) -> dict:
    """Run the analysis as its own program. A crash or a full memory then stops only this song, not the app."""
    done = subprocess.run(
        [sys.executable, ANALYSIS_PROGRAM, song],
        stdout=subprocess.PIPE,
        timeout=MAX_ANALYSIS_SECONDS,
        check=True,
        text=True,
    )
    # Essentia can print its own messages first.
    result = json.loads(done.stdout.splitlines()[-1])
    if "error" in result:
        raise BadSong(result["error"])
    return result


def save_result(song_dir: Path, result: dict):
    """Rename the file at the end, so that another copy of the app never reads a partial result."""
    temporary = song_dir / "result.json.tmp"
    temporary.write_text(json.dumps(result))
    temporary.rename(song_dir / "result.json")


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    max_upload_mb = int(os.environ.get("MAX_UPLOAD_MB", "100"))
    serve(
        create_app(os.environ.get("DATA_DIR", "data"), max_upload_mb),
        # Only this computer can connect, unless the container image changes it.
        listen=os.environ.get("LISTEN", "127.0.0.1:8080"),
        threads=8,
        # Waitress saves an upload to a temporary file first, so it must also refuse one that is too large.
        max_request_body_size=max_upload_mb * 1_000_000,
    )
