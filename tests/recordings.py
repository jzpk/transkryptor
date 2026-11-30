"""Najmniejsze prawdziwe nagranie do testów serii (#102).

Seria liczy tylko pliki, z których da się zdekodować dźwięk, więc testy nie
mogą udawać nagrań dowolnymi bajtami. Krótki WAV FFmpeg rozpoznaje po
zawartości, także pod rozszerzeniem ``.mp3``; ``tag`` dopisany na końcu
pozwala tworzyć różne pliki (inna treść i rozmiar).
"""

from __future__ import annotations

import io
import wave


def recording_bytes(tag: bytes = b"") -> bytes:
    """Bajty 10 ms ciszy w WAV (mono, 8 kHz) z dopiskiem ``tag``."""
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as output:
        output.setnchannels(1)
        output.setsampwidth(2)
        output.setframerate(8000)
        output.writeframes(b"\0\0" * 80)
    return buffer.getvalue() + tag
