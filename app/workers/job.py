"""The message that the API sends to the workers."""

import json
from dataclasses import dataclass


@dataclass(frozen=True)
class Job:
    version: int
    song_id: str
    type: str
    # Relative to the shared storage folder, because the mount point can differ between containers.
    input: str


def parse_job(message: str) -> Job:
    fields = json.loads(message)
    # Read each field by name, so that extra fields from a newer API do not cause an error.
    return Job(
        version=fields["version"],
        song_id=fields["song_id"],
        type=fields["type"],
        input=fields["input"],
    )
