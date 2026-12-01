"""Zapis czasu nagrania w interfejsie (mm:ss) - odtwarzacz, korpus, luki."""

from __future__ import annotations


def format_ms(milliseconds: int) -> str:
    """Formatuje milisekundy jako mm:ss."""
    total_seconds = max(0, milliseconds // 1000)
    return f"{total_seconds // 60:02d}:{total_seconds % 60:02d}"


def format_length(milliseconds: int) -> str:
    """Długość nagrania; poniżej sekundy - „< 00:01” zamiast mylącego 00:00."""
    return format_ms(milliseconds) if milliseconds >= 1000 else "< 00:01"


def format_loop(start_ms: int | None, end_ms: int | None) -> str:
    """Etykieta zakresu pętli, np. „A 01:12 - B 01:18”; pusta bez znaczników."""
    if start_ms is None:
        return ""
    label = f"A {format_ms(start_ms)}"
    if end_ms is not None:
        label += f" - B {format_ms(end_ms)}"
    return label
