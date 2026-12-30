import io
import json
import subprocess
import uuid

import pytest

import app as app_module
from app import create_app
from test_analysis import drum_loop, write_wav

RESULT = {"bpm": 124.0, "key": "E minor"}


@pytest.fixture
def analysed(monkeypatch):
    """Replace the real analysis, which has its own tests. Returns the files that the app sent to it."""
    files = []

    def analyse(path):
        files.append((path.name, path.read_bytes()))
        return dict(RESULT)

    monkeypatch.setattr(app_module, "analyse", analyse)
    return files


@pytest.fixture
def client(tmp_path):
    return create_app(tmp_path, max_upload_mb=1).test_client()


def upload(client, name="song.wav", content=b"audio bytes", field="file"):
    return client.post("/songs", data={field: (io.BytesIO(content), name)})


def saved_files(tmp_path):
    return sorted(str(p.relative_to(tmp_path)) for p in tmp_path.rglob("*") if p.is_file())


def test_upload_answers_with_bpm_and_key(client, tmp_path, analysed):
    # The path and the capital letters must not reach the storage path.
    response = upload(client, "../../My Song.WAV")

    assert response.status_code == 200
    song_id = response.json["song_id"]
    assert response.json == {"song_id": song_id, **RESULT}
    assert analysed == [("input.wav", b"audio bytes")]
    assert saved_files(tmp_path) == [f"songs/{song_id}/input.wav", f"songs/{song_id}/result.json"]


def test_another_copy_of_the_app_finds_the_result(client, tmp_path, analysed):
    song_id = upload(client).json["song_id"]
    other_copy = create_app(tmp_path).test_client()

    response = other_copy.get(f"/songs/{song_id}")

    assert response.status_code == 200
    assert response.json == {"song_id": song_id, **RESULT}


@pytest.mark.parametrize("song_id", [str(uuid.uuid4()), "..%2F..%2Fsecret", "x"])
def test_unknown_song(client, song_id):
    assert client.get(f"/songs/{song_id}").status_code == 404


@pytest.mark.parametrize(
    "request_data, status",
    [
        ({"name": "song.pdf"}, 400),
        ({"name": "song"}, 400),
        ({"field": "other"}, 400),
        ({"content": b"x" * 1_100_000}, 413),
    ],
)
def test_refuses_bad_upload(client, tmp_path, analysed, request_data, status):
    response = upload(client, **request_data)

    assert response.status_code == status
    assert response.json["error"]
    assert analysed == []
    assert saved_files(tmp_path) == []


@pytest.mark.parametrize(
    "error, status, message",
    [
        (app_module.BadSong("cannot read audio"), 422, "cannot read audio"),
        (subprocess.CalledProcessError(-9, "python"), 500, "the analysis failed"),
        (subprocess.TimeoutExpired("python", 1), 500, "the analysis failed"),
    ],
)
def test_failed_analysis_leaves_no_files(client, tmp_path, monkeypatch, error, status, message):
    def fail(path):
        raise error

    monkeypatch.setattr(app_module, "analyse", fail)

    response = upload(client)

    assert (response.status_code, response.json) == (status, {"error": message})
    assert saved_files(tmp_path) == []
    # The app must still work after a failure.
    monkeypatch.setattr(app_module, "analyse", lambda path: dict(RESULT))
    assert upload(client).status_code == 200


def test_busy_app_asks_to_try_again(client, tmp_path, analysed, monkeypatch):
    monkeypatch.setattr(app_module, "MAX_WAIT_SECONDS", 0.01)
    with app_module.one_at_a_time:
        response = upload(client)

    assert response.status_code == 503
    assert saved_files(tmp_path) == []


def test_front_page_names_the_copy(client, monkeypatch):
    monkeypatch.setattr(app_module.socket, "gethostname", lambda: "app-1")

    response = client.get("/")

    assert (response.status_code, response.text) == (200, "app-1 is ready\n")


# These tests start the real analysis program.


def test_real_song(client, tmp_path):
    song = write_wav(tmp_path / "loop.wav", drum_loop(124, seconds=10))

    response = upload(client, content=song.read_bytes())

    assert response.status_code == 200
    assert response.json["bpm"] == pytest.approx(124, abs=0.5)
    song_id = response.json["song_id"]
    assert json.loads((tmp_path / "songs" / song_id / "result.json").read_text())["bpm"] == response.json["bpm"]


def test_real_file_that_is_not_audio(client):
    response = upload(client, "song.mp3", b"this is not audio")

    assert (response.status_code, response.json) == (422, {"error": "cannot read audio"})
