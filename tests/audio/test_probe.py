"""Testy długości nagrania z nagłówka i uciętych plików (#98)."""

from pathlib import Path

import pytest

from transkryptor.audio.probe import duration_ms, truncated_duration_ms

SAMPLE_MP3 = Path("tests/fixtures/audio/sample.mp3")
SAMPLE_AAC = Path("tests/fixtures/audio/sample.aac")


@pytest.mark.parametrize("sample", [SAMPLE_MP3, SAMPLE_AAC])
def test_complete_files_keep_the_header_duration(sample: Path) -> None:
    assert truncated_duration_ms(sample) is None
    assert 85_000 < (duration_ms(sample) or 0) < 95_000


def test_truncated_mp3_is_measured_from_its_packets(tmp_path) -> None:
    """Nagłówek Xing opisuje cały plik (90 s); zostało ok. 22 s dźwięku."""
    truncated = tmp_path / "truncated.mp3"
    truncated.write_bytes(SAMPLE_MP3.read_bytes()[:90_000])
    measured = truncated_duration_ms(truncated)
    assert measured is not None and 20_000 < measured < 25_000
    assert duration_ms(truncated) == measured


def test_unreadable_files_have_no_duration(tmp_path) -> None:
    empty = tmp_path / "empty.mp3"
    empty.write_bytes(b"")
    assert truncated_duration_ms(empty) is None
    assert duration_ms(empty) is None
