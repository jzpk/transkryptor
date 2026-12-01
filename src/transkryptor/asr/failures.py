"""Opis nieudanej transkrypcji dla użytkownika (bez Qt).

Wyjątek z backendu ASR (faster-whisper, CTranslate2, FFmpeg) ma komunikat
po angielsku. Użytkownik dostaje opis w języku interfejsu - brak pamięci
i uszkodzone nagranie mają własne - a techniczny tekst wyjątku trafia do
``details`` (okno błędu pokazuje go po „Pokaż szczegóły”).
"""

from __future__ import annotations

from dataclasses import dataclass

from transkryptor.i18n import tr

# Fragmenty natywnych komunikatów o braku pamięci (CTranslate2/MKL, C++, numpy).
_OUT_OF_MEMORY_MARKERS = (
    "failed to allocate",
    "bad_alloc",
    "out of memory",
    "unable to allocate",
)


@dataclass(frozen=True)
class Failure:
    message: str
    hint: str
    details: str = ""


def describe_failure(error: Exception) -> Failure:
    """Komunikat, podpowiedź i szczegóły techniczne błędu transkrypcji."""
    if is_out_of_memory(error):
        return Failure(
            tr("asr.error.out_of_memory"), tr("asr.error.out_of_memory.hint")
        )
    if is_decode_error(error):
        return Failure(tr("asr.error.decode"), tr("player.error.read.hint"), str(error))
    return Failure(
        tr("asr.error.transcribe"),
        tr("asr.error.transcribe.hint"),
        f"{type(error).__name__}: {error}",
    )


def is_out_of_memory(error: BaseException) -> bool:
    """Czy wyjątek oznacza brak pamięci (Python lub natywne biblioteki)."""
    if isinstance(error, MemoryError):
        return True
    message = str(error).lower()
    return any(marker in message for marker in _OUT_OF_MEMORY_MARKERS)


def is_decode_error(error: BaseException) -> bool:
    """Błąd dekodowania nagrania przez FFmpeg (PyAV), np. uszkodzony plik."""
    try:
        import av
    except ImportError:  # pragma: no cover - PyAV jest zależnością faster-whisper
        return False
    return isinstance(error, av.error.FFmpegError)
