"""Pytania sesji o zgodę na utratę lub zastąpienie pracy (REQ-09, ACC-10, BUG-01).

Same okna dialogowe - decyzję, co zrobić z odpowiedzią, podejmuje
``SessionController``.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Protocol

from PySide6.QtWidgets import QMessageBox, QWidget

from transkryptor.i18n import tr


class Discard(Enum):
    """Odpowiedź na pytanie o niezapisane zmiany."""

    SAVE = "save"
    DISCARD = "discard"
    CANCEL = "cancel"


def ask_discard(parent: QWidget, project_name: str | None) -> Discard:
    """Pyta o niezapisane zmiany; „Zapisz” zapisuje projekt (bez pliku - nowy).

    Przyciski mówią, co zrobią - zamiast ogólnych „Zachowaj” i „Odrzuć”.
    """
    if project_name is not None:
        text = tr("session.unsaved.text", name=project_name)
        save = tr("session.unsaved.save")
    else:
        text = tr("session.discard.text")
        save = tr("session.discard.save")
    buttons = QMessageBox.StandardButton
    box = QMessageBox(
        QMessageBox.Icon.Question,
        tr("session.unsaved.title"),
        text,
        buttons.Save | buttons.Discard | buttons.Cancel,
        parent,
    )
    box.setDefaultButton(buttons.Cancel)
    _set_button_text(box, buttons.Save, save)
    _set_button_text(box, buttons.Discard, tr("session.unsaved.discard"))
    answer = box.exec()
    if answer == buttons.Save:
        return Discard.SAVE
    if answer == buttons.Discard:
        return Discard.DISCARD
    return Discard.CANCEL


def _set_button_text(
    box: QMessageBox, which: QMessageBox.StandardButton, text: str
) -> None:
    button = box.button(which)
    if button is not None:
        button.setText(text)


@dataclass(frozen=True)
class AudioChange:
    """Co zastąpi zmiana nagrania (bez niczego - zmiana bez pytania)."""

    has_audio: bool
    has_asr: bool
    has_anchors: bool
    has_verified: bool


def confirm_audio_change(parent: QWidget, name: str, change: AudioChange) -> bool:
    """Zmiana nagrania usuwa szkic ASR, kotwice i sprawdzone zakresy.

    Pyta tylko, gdy coś zostanie zastąpione: nagranie albo dane z nim związane.
    """
    if not (
        change.has_audio or change.has_asr or change.has_anchors or change.has_verified
    ):
        return True
    text = tr("session.change_audio.text", name=name)
    if change.has_asr:
        text = f"{text}\n\n{tr('session.change_audio.asr')}"
    if change.has_anchors:
        text = f"{text}\n\n{tr('session.change_audio.anchors')}"
    if change.has_verified:
        text = f"{text}\n\n{tr('session.change_audio.verified')}"
    answer = QMessageBox.question(
        parent,
        tr("session.change_audio.title"),
        text,
        QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.Cancel,
        QMessageBox.StandardButton.Cancel,
    )
    return answer == QMessageBox.StandardButton.Yes


def tell_transcribing(parent: QWidget) -> None:
    """Okna nie da się zamknąć w trakcie transkrypcji."""
    QMessageBox.information(
        parent, tr("session.transcribing.title"), tr("session.transcribing.text")
    )


def confirm_stop_download(parent: QWidget) -> bool:
    """Zamknięcie okna przerwie pobieranie modelu."""
    answer = QMessageBox.question(
        parent,
        tr("session.downloading.title"),
        tr("session.downloading.text"),
        QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        QMessageBox.StandardButton.No,
    )
    return answer == QMessageBox.StandardButton.Yes


def tell_download_busy(parent: QWidget) -> None:
    """Pobieranie nie zatrzymało się na czas - okno zostaje otwarte."""
    QMessageBox.information(
        parent, tr("session.downloading.title"), tr("session.downloading.busy")
    )


class Downloads(Protocol):
    """Pobieranie modelu ASR (``AsrPanel``)."""

    def is_downloading(self) -> bool: ...

    def cancel_download_and_wait(self, timeout_ms: int) -> bool: ...


def stop_download(parent: QWidget, downloads: Downloads, wait_ms: int) -> bool:
    """BUG-01: pobieranie modelu przerwane za zgodą, zanim okno zniknie."""
    if not downloads.is_downloading():
        return True
    if not confirm_stop_download(parent):
        return False
    if downloads.cancel_download_and_wait(wait_ms):
        return True
    # Działający QThread nie może zostać zniszczony razem z oknem.
    tell_download_busy(parent)
    return False


def import_summary(name: str, skipped: list[str]) -> str:
    """Treść raportu po imporcie DOCX (pozycje z ``ImportReport.lines``)."""
    summary = (
        tr("session.import_docx.skipped", items="\n• ".join(skipped))
        if skipped
        else tr("session.import_docx.lossless")
    )
    return f"{tr('session.import_docx.summary', name=name)}\n\n{summary}"


def tell_import_summary(parent: QWidget, name: str, skipped: list[str]) -> None:
    """Raport po imporcie DOCX: co przeszło bez strat, a co pominięto."""
    QMessageBox.information(
        parent, tr("session.import_docx.title"), import_summary(name, skipped)
    )


__all__ = [
    "AudioChange",
    "Discard",
    "ask_discard",
    "confirm_audio_change",
    "confirm_stop_download",
    "import_summary",
    "tell_download_busy",
    "tell_import_summary",
    "tell_transcribing",
]
