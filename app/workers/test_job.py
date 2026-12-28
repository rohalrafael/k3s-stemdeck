from pathlib import Path

from job import Job, parse_job

# The Go API tests against the same file, so the two sides cannot drift apart.
EXAMPLE_FILE = Path(__file__).parent.parent / "testdata" / "job_v1.json"


def test_reads_shared_example():
    assert parse_job(EXAMPLE_FILE.read_text()) == Job(
        version=1,
        song_id="0b9f6c1e-5d0a-4c53-9a53-3f1f6f0f7a11",
        type="bpm",
        input="songs/0b9f6c1e-5d0a-4c53-9a53-3f1f6f0f7a11/input.wav",
    )
