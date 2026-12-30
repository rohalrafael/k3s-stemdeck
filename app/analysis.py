"""Reads a song and finds its BPM and its key.

Usage: python analysis.py FILE
"""

import json
import os
import sys

import essentia.standard as es
import numpy as np

SAMPLE_RATE = 44100  # RhythmExtractor2013 accepts only this rate.
# A small compressed file can contain many hours of audio and fill the memory.
MAX_SECONDS = 20 * 60
# The default search range of RhythmExtractor2013.
MIN_BPM, MAX_BPM = 40, 208


class BadSong(Exception):
    """The song itself is the problem, so a second try cannot help."""


def load_audio(path) -> np.ndarray:
    """Return the song as mono samples."""
    # Essentia gives the same error for a missing file and for a bad file, but a missing file can come back.
    os.stat(path)
    try:
        # One second more than the limit is enough to see that a song is too long.
        audio = es.EasyLoader(filename=str(path), sampleRate=SAMPLE_RATE, endTime=MAX_SECONDS + 1)()
    except RuntimeError as error:
        raise BadSong("cannot read audio") from error
    if len(audio) > MAX_SECONDS * SAMPLE_RATE:
        raise BadSong(f"song is longer than {MAX_SECONDS // 60} minutes")
    return audio


def find_bpm(audio: np.ndarray) -> dict:
    bpm = es.RhythmExtractor2013(method="multifeature", minTempo=MIN_BPM, maxTempo=MAX_BPM)(audio)[0]
    # Essentia gives a BPM of more than 700 for silence.
    if not MIN_BPM <= bpm <= MAX_BPM:
        raise BadSong("no beat found")
    return {"bpm": round(float(bpm), 1)}


def find_key(audio: np.ndarray) -> dict:
    key, scale, strength = es.KeyExtractor(sampleRate=SAMPLE_RATE)(audio)
    # Essentia gives A minor with strength 0 for silence.
    if strength <= 0:
        raise BadSong("no key found")
    return {"key": f"{key} {scale}"}


ANALYSES = {"bpm": find_bpm, "key": find_key}


def analyse_song(path) -> dict:
    audio = load_audio(path)
    result, errors = {}, {}
    for name, analysis in ANALYSES.items():
        try:
            result |= analysis(audio)
        except BadSong as error:
            # A song without a beat can still have a key.
            errors[name] = str(error)
    if errors:
        result["errors"] = errors
    return result


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    try:
        answer = analyse_song(sys.argv[1])
    except BadSong as error:
        answer = {"error": str(error)}
    print(json.dumps(answer))
