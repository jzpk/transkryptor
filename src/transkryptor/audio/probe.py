"""Długość nagrania z nagłówka pliku i test, czy da się je odczytać (bez Qt)."""

from __future__ import annotations

from pathlib import Path

# Formaty, w których długość pochodzi z nagłówka MP3 (Xing/VBRI) albo
# z szacunku z bitrate - ucięty plik zachowuje długość oryginału (#98).
_ESTIMATED_FORMATS = frozenset({"mp3", "aac"})
# Sprawdzenie: skok na 95% długości z nagłówka; pierwszy pakiet przed 90%
# znaczy, że dźwięku jest mniej, niż podaje nagłówek.
_CHECK_AT = 0.95
_REACHED = 0.9

# Wynik ``is_decodable`` dla (ścieżka, rozmiar, czas zmiany): seria pyta
# o te same pliki przy każdym odświeżeniu licznika.
_decodable_cache: dict[tuple[str, int, int], bool] = {}


def duration_ms(path: Path) -> int | None:
    """Długość nagrania w ms (None - nie udało się jej odczytać)."""
    return truncated_duration_ms(path) or _header_duration_ms(path)


def _header_duration_ms(path: Path) -> int | None:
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


def truncated_duration_ms(path: Path) -> int | None:
    """Faktyczna długość pliku krótszego, niż podaje jego nagłówek (#98).

    None - nagłówek się zgadza (albo pliku nie da się odczytać). Normalny
    plik kosztuje jeden skok w okolice końca; pakiety są przeliczane tylko
    w uciętym pliku.
    """
    import av

    try:
        with av.open(str(path)) as container:
            if container.format.name not in _ESTIMATED_FORMATS:
                return None
            if not container.duration or not container.streams.audio:
                return None
            stream = container.streams.audio[0]
            header = int(container.duration)
            container.seek(int(header * _CHECK_AT))
            packet = next((p for p in container.demux(stream) if p.pts), None)
            reached = 0
            if packet is not None and packet.pts and packet.time_base:
                reached = int(packet.pts * packet.time_base * av.time_base)
            if reached >= header * _REACHED:
                return None
        return _demuxed_duration_ms(path)
    except (OSError, ValueError, av.FFmpegError):
        return None


def _demuxed_duration_ms(path: Path) -> int | None:
    """Długość z czasów wszystkich pakietów (bez dekodowania dźwięku)."""
    import av

    with av.open(str(path)) as container:
        stream = container.streams.audio[0]
        start = stream.start_time or 0
        end = start
        for packet in container.demux(stream):
            if packet.pts is not None:
                end = max(end, packet.pts + (packet.duration or 0))
        if stream.time_base is None or end <= start:
            return None
        return int((end - start) * stream.time_base * 1000)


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
