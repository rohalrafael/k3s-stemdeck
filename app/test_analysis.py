import wave

import numpy as np
import pytest

import analysis
from analysis import BadSong, analyse_song, find_bpm, find_key, load_audio

SAMPLE_RATE = 44100


def drum_loop(bpm, seconds=30):
    """A kick and a snare on the beat, and a quiet hi-hat between the beats."""
    rng = np.random.default_rng(seed=0)
    t = np.arange(int(0.15 * SAMPLE_RATE)) / SAMPLE_RATE
    kick = 0.8 * np.sin(2 * np.pi * 60 * t) * np.exp(-25 * t)
    snare = 0.4 * rng.standard_normal(len(t)) * np.exp(-30 * t)
    hat = 0.1 * rng.standard_normal(len(t)) * np.exp(-90 * t)

    samples = np.zeros((seconds + 1) * SAMPLE_RATE)
    beat_length = 60 / bpm
    for beat in range(int(seconds / beat_length)):
        for time, sound in ((beat, snare if beat % 2 else kick), (beat + 0.5, hat)):
            start = int(time * beat_length * SAMPLE_RATE)
            samples[start : start + len(sound)] += sound
    return samples[: seconds * SAMPLE_RATE].astype(np.float32)


def chords(*roots_and_scales, seconds=2):
    """One triad after the other. The root is in semitones above A."""
    t = np.arange(seconds * SAMPLE_RATE) / SAMPLE_RATE
    song = []
    for root, scale in roots_and_scales:
        notes = (root, root + (3 if scale == "minor" else 4), root + 7)
        song.append(sum(0.2 * np.sin(2 * np.pi * 220 * 2 ** (note / 12) * t) for note in notes))
    return np.tile(np.concatenate(song), 3).astype(np.float32)


def write_wav(path, samples):
    with wave.open(str(path), "wb") as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(SAMPLE_RATE)
        f.writeframes((np.clip(samples, -1, 1) * 32767).astype("<i2").tobytes())
    return path


@pytest.mark.parametrize("bpm", [90, 124])
def test_finds_bpm_of_a_file(tmp_path, bpm):
    song = write_wav(tmp_path / "song.wav", drum_loop(bpm))

    result = find_bpm(load_audio(song))

    assert result == {"bpm": pytest.approx(bpm, abs=0.5)}


def test_refuses_song_without_beat():
    with pytest.raises(BadSong, match="no beat found"):
        find_bpm(np.zeros(30 * SAMPLE_RATE, dtype=np.float32))


@pytest.mark.parametrize(
    "key, audio",
    [
        ("E minor", chords((7, "minor"), (0, "minor"), (2, "major"), (7, "minor"))),
        ("C major", chords((3, "major"), (8, "major"), (10, "major"), (3, "major"))),
    ],
)
def test_finds_key(key, audio):
    assert find_key(audio) == {"key": key}


def test_refuses_silence_for_key():
    with pytest.raises(BadSong, match="no key found"):
        find_key(np.zeros(30 * SAMPLE_RATE, dtype=np.float32))


def test_refuses_file_that_is_not_audio(tmp_path):
    text = tmp_path / "song.wav"
    text.write_text("this is not audio")

    with pytest.raises(BadSong, match="cannot read audio"):
        load_audio(text)


def test_missing_file_is_not_a_bad_song(tmp_path):
    # Storage can be away for a moment, so the job must be tried again.
    with pytest.raises(FileNotFoundError):
        load_audio(tmp_path / "missing.wav")


def test_refuses_song_that_is_too_long(tmp_path, monkeypatch):
    monkeypatch.setattr(analysis, "MAX_SECONDS", 2)
    song = write_wav(tmp_path / "song.wav", np.zeros(5 * SAMPLE_RATE))

    with pytest.raises(BadSong, match="longer than"):
        load_audio(song)


def test_one_failed_analysis_keeps_the_other_result(tmp_path, monkeypatch):
    song = write_wav(tmp_path / "song.wav", chords((7, "minor"), (0, "minor"), (2, "major"), (7, "minor")))

    def no_beat(audio):
        raise BadSong("no beat found")

    monkeypatch.setitem(analysis.ANALYSES, "bpm", no_beat)

    assert analyse_song(song) == {"key": "E minor", "errors": {"bpm": "no beat found"}}
