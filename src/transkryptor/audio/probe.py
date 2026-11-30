"""Długość nagrania z nagłówka pliku i test, czy da się je odczytać (bez Qt)."""

from __future__ import annotations

from pathlib import Path

# Wynik ``is_decodable`` dla (ścieżka, rozmiar, czas zmiany): seria pyta
# o te same pliki przy każdym odświeżeniu licznika.
_decodable_cache: dict[tuple[str, int, int], bool] = {}


def duration_ms(path: Path) -> int | None:
    """Długość nagrania w ms (None - nie udało się jej odczytać)."""
    import av

    try:
        with av.open(str(path)) as container:
            if container.duration:
                return int(container.duration * 1000 // av.time_base)
            stream = container.streams.audio[0]
            if stream.duration and stream.time_base:
                return int(stream.duration * stream.time_base * 1000)
    except (OSError, IndexError, av.FFmpegError):
        return None
    return None


def is_decodable(path: Path) -> bool:
    """Czy plik to nagranie, z którego da się zdekodować dźwięk (#102).

    Pusty plik, tekst z rozszerzeniem ``.wav`` albo uszkodzony MP3 → False.
    Dekoduje tylko pierwszą ramkę; wynik jest zapamiętywany do zmiany pliku.
    """
    try:
        stat = path.stat()
    except OSError:
        return False
    key = (str(path), stat.st_size, stat.st_mtime_ns)
    if key not in _decodable_cache:
        _decodable_cache[key] = stat.st_size > 0 and _decodes(path)
    return _decodable_cache[key]


def _decodes(path: Path) -> bool:
    import av

    try:
        with av.open(str(path)) as container:
            if not container.streams.audio:
                return False
            for _frame in container.decode(audio=0):
                return True
    except (OSError, ValueError, av.FFmpegError):
        return False
    return False
