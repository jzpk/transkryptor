"""Pauza odtwarzania przy pisaniu (zgłoszenie #124).

Gdy opcja jest włączona, naciśnięcie klawisza zmieniającego tekst
w edytorze wstrzymuje trwające odtwarzanie. Każde kolejne naciśnięcie
odnawia licznik, a po ``typing_resume_ms`` bez pisania odtwarzanie wraca
tą samą drogą co przycisk „Odtwórz” - z auto-cofaniem, jeśli jest włączone.

Odtwarzanie nie wraca, gdy użytkownik w międzyczasie sam zmienił stan
odtwarzacza: uruchomił je, przewinął nagranie albo wczytał inne
(``AudioPlayer.can_auto_rewind`` jest wtedy fałszywe).
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Protocol

from PySide6.QtCore import QEvent, QObject, Qt, QTimer
from PySide6.QtGui import QKeyEvent
from PySide6.QtWidgets import QTextEdit

from transkryptor.settings import PlayerSettings

# Klawisze edycji bez znaku do wstawienia (Backspace, Delete, Enter).
EDIT_KEYS = frozenset(
    {
        Qt.Key.Key_Backspace,
        Qt.Key.Key_Delete,
        Qt.Key.Key_Return,
        Qt.Key.Key_Enter,
    }
)


class Playback(Protocol):
    """Odtwarzacz widziany przez pauzę przy pisaniu (``AudioPlayer``)."""

    @property
    def is_playing(self) -> bool: ...

    @property
    def can_auto_rewind(self) -> bool: ...

    def pause(self) -> None: ...


def is_typing(event: QKeyEvent) -> bool:
    """Czy klawisz zmienia tekst: znak drukowalny albo klawisz edycji.

    Skróty z Ctrl (w macOS Cmd) nie są pisaniem; polskie znaki z AltGr
    (w Windows Ctrl+Alt) - tak.
    """
    modifiers = event.modifiers()
    if (
        modifiers & Qt.KeyboardModifier.ControlModifier
        and not modifiers & Qt.KeyboardModifier.AltModifier
    ):
        return False
    text = event.text()
    if text and text.isprintable():
        return True
    return Qt.Key(event.key()) in EDIT_KEYS


class TypingPause(QObject):
    """Wstrzymuje odtwarzanie przy pisaniu w edytorze i wznawia je po chwili."""

    def __init__(
        self,
        editor: QTextEdit,
        player: Playback,
        resume: Callable[[], None],
        settings: Callable[[], PlayerSettings],
    ) -> None:
        """``resume`` wznawia odtwarzanie jak przycisk (z auto-cofaniem)."""
        super().__init__(editor)
        self._editor = editor
        self._player = player
        self._resume = resume
        self._settings = settings
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self._on_idle)
        self._paused_by_typing = False
        editor.installEventFilter(self)

    @property
    def paused_by_typing(self) -> bool:
        """Czy odtwarzanie czeka na wznowienie po pisaniu."""
        return self._paused_by_typing

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        if (
            watched is self._editor
            and event.type() == QEvent.Type.KeyPress
            and isinstance(event, QKeyEvent)
            and is_typing(event)
        ):
            self.on_typing()
        return False

    def on_typing(self) -> None:
        """Naciśnięcie klawisza piszącego w edytorze."""
        settings = self._settings()
        if not settings.pause_while_typing or self._editor.isReadOnly():
            return
        if self._player.is_playing:
            self._player.pause()
            self._paused_by_typing = True
        if self._paused_by_typing:
            self._timer.start(settings.typing_resume_ms)

    def on_playback_changed(self, playing: bool) -> None:
        """Ręczne uruchomienie odtwarzania kończy oczekiwanie na wznowienie."""
        if playing:
            self.cancel()

    def cancel(self) -> None:
        self._timer.stop()
        self._paused_by_typing = False

    def _on_idle(self) -> None:
        waiting = self._paused_by_typing
        self._paused_by_typing = False
        if waiting and self._player.can_auto_rewind:
            self._resume()
