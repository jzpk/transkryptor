"""Wątek transkrypcji ASR: wywołanie silnika w tle z postępem i anulowaniem."""

from __future__ import annotations

import logging
from collections.abc import Callable
from pathlib import Path

from PySide6.QtCore import QThread, Signal
from PySide6.QtWidgets import QMessageBox, QWidget

from transkryptor import diagnostics
from transkryptor.asr import engine
from transkryptor.asr.engine import DecodingOptions
from transkryptor.asr.models import AsrModelInfo, format_size
from transkryptor.asr.results import TranscriptionResult
from transkryptor.asr.system import total_memory_bytes
from transkryptor.errors import AppError
from transkryptor.i18n import tr

logger = logging.getLogger(__name__)


class TranscribeThread(QThread):
    """Transkrypcja w tle; anulowanie sprawdzane między segmentami."""

    segment_ready = Signal(object)  # SegmentResult
    progressed = Signal(float)  # ułamek nagrania 0.0-1.0
    succeeded = Signal(object)  # TranscriptionResult
    failed = Signal(object)  # AppError
    cancelled = Signal()

    def __init__(
        self,
        audio_path: Path,
        model_dir: Path,
        transcribe_impl: Callable[..., TranscriptionResult] = engine.transcribe,
        parent=None,
        *,
        model: AsrModelInfo | None = None,
        options: DecodingOptions | None = None,
    ) -> None:
        super().__init__(parent)
        self._audio_path = audio_path
        self._model_dir = model_dir
        self._transcribe_impl = transcribe_impl
        self._model = model
        self._options = options
        self._cancel_requested = False

    def cancel(self) -> None:
        self._cancel_requested = True

    def run(self) -> None:
        try:
            result = self._transcribe_impl(
                self._audio_path,
                self._model_dir,
                should_cancel=lambda: self._cancel_requested,
                on_segment=lambda segment: self.segment_ready.emit(segment),
                on_progress=lambda fraction: self.progressed.emit(fraction),
                **self._extra_arguments(),
            )
        except engine.TranscriptionCancelled:
            self.cancelled.emit()
        except AppError as error:
            self.failed.emit(error)
        else:
            self.succeeded.emit(result)

    def _extra_arguments(self) -> dict[str, object]:
        extra: dict[str, object] = {}
        if self._model is not None:
            extra["model"] = self._model
        if self._options is not None:
            extra["options"] = self._options
        return extra


def log_start(model: AsrModelInfo, audio_path: Path, options: DecodingOptions) -> None:
    # Bez treści kontekstu i słownika - to dane z wywiadu.
    clip = options.clip
    logger.info(
        "Transcription started: model=%s, audio=%s, device=%s, chunked=%s, "
        "word_timestamps=%s, diarize=%s, speakers=%s, clip=%s, prompt=%s, "
        "hotwords=%s",
        model.key,
        diagnostics.file_summary(audio_path),
        options.device,
        options.chunked,
        options.word_timestamps,
        options.diarizes,
        options.speakers or "auto",
        "none" if clip is None else f"{clip[1] - clip[0]:.1f} s",
        bool(options.initial_prompt),
        bool(options.hotwords),
    )


def log_finish(result: TranscriptionResult, seconds: float) -> None:
    logger.info(
        "Transcription finished in %.1f s: %d segments, device=%s%s, speakers=%d",
        seconds,
        len(result.segments),
        result.device,
        f" (GPU fallback: {result.device_note})" if result.device_note else "",
        len({s.speaker for s in result.segments if s.speaker is not None}),
    )


def confirm_memory(parent: QWidget, model: AsrModelInfo) -> bool:
    """Ostrzega, gdy model wymaga więcej RAM, niż ma komputer."""
    memory = total_memory_bytes()
    if memory is None or memory >= model.min_ram_bytes:
        return True
    answer = QMessageBox.question(
        parent,
        tr("asr.memory.title"),
        tr(
            "asr.memory.warning",
            model=model.display_name,
            required=format_size(model.min_ram_bytes),
            available=format_size(memory),
        ),
        QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        QMessageBox.StandardButton.No,
    )
    return answer == QMessageBox.StandardButton.Yes


def device_text(result: TranscriptionResult) -> str:
    """Informacja, na czym liczono szkic; przejście z GPU na CPU (ACC-37)."""
    if result.device_note:
        text = tr("asr.device.fallback", reason=result.device_note)
    elif result.device == "cuda":
        text = tr("asr.device.gpu")
    else:
        text = tr("asr.device.cpu")
    if result.diarization_note:
        text += "\n" + tr("asr.diarize.failed", reason=result.diarization_note)
    return text
