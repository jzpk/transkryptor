"""Pauza odtwarzania przy pisaniu w edytorze (zgłoszenie #124)."""

from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QTextEdit

from transkryptor.settings import PlayerSettings
from transkryptor.ui.typing_pause import TypingPause

RESUME_MS = 300


class FakePlayer:
    """Odtwarzacz: stan odtwarzania i uzbrojone auto-cofanie (pauza bez przewinięcia)."""

    def __init__(self) -> None:
        self.is_playing = True
        self.can_auto_rewind = False
        self.pauses = 0
        self.resumes = 0

    def pause(self) -> None:
        self.pauses += 1
        self.is_playing = False
        self.can_auto_rewind = True

    def resume(self) -> None:
        self.resumes += 1
        self.is_playing = True
        self.can_auto_rewind = False


@pytest.fixture
def setup(qtbot):
    editor = QTextEdit()
    qtbot.addWidget(editor)
    player = FakePlayer()
    settings = {
        "value": PlayerSettings(pause_while_typing=True, typing_resume_ms=RESUME_MS)
    }
    pause = TypingPause(editor, player, player.resume, lambda: settings["value"])
    return editor, player, pause, settings


def test_typing_pauses_and_resumes_after_idle(qtbot, setup) -> None:
    editor, player, pause, _settings = setup
    qtbot.keyClicks(editor, "ab")
    assert player.pauses == 1
    assert pause.paused_by_typing
    qtbot.waitUntil(lambda: player.resumes == 1, timeout=3000)
    assert player.is_playing
    assert not pause.paused_by_typing


def test_each_key_restarts_the_idle_timer(qtbot, setup) -> None:
    editor, player, _pause, _settings = setup
    qtbot.keyClick(editor, "a")
    qtbot.wait(RESUME_MS // 2)
    qtbot.keyClick(editor, Qt.Key.Key_Backspace)
    qtbot.wait(RESUME_MS // 2 + 50)
    assert player.resumes == 0
    qtbot.waitUntil(lambda: player.resumes == 1, timeout=3000)


def test_typing_while_paused_does_not_start_playback(qtbot, setup) -> None:
    editor, player, pause, _settings = setup
    player.is_playing = False
    qtbot.keyClicks(editor, "x")
    qtbot.wait(RESUME_MS + 100)
    assert player.pauses == 0
    assert player.resumes == 0
    assert not pause.paused_by_typing


def test_navigation_and_shortcuts_are_not_typing(qtbot, setup) -> None:
    editor, player, _pause, _settings = setup
    qtbot.keyClick(editor, Qt.Key.Key_Left)
    qtbot.keyClick(editor, Qt.Key.Key_Shift)
    qtbot.keyClick(editor, "a", Qt.KeyboardModifier.ControlModifier)
    assert player.pauses == 0


def test_manual_play_cancels_the_resume(qtbot, setup) -> None:
    editor, player, pause, _settings = setup
    qtbot.keyClick(editor, "a")
    pause.on_playback_changed(True)
    assert not pause.paused_by_typing
    qtbot.wait(RESUME_MS + 100)
    assert player.resumes == 0


def test_seeking_during_the_pause_cancels_the_resume(qtbot, setup) -> None:
    editor, player, _pause, _settings = setup
    qtbot.keyClick(editor, "a")
    player.can_auto_rewind = False  # przewinięcie rozbraja auto-cofanie
    qtbot.wait(RESUME_MS + 100)
    assert player.resumes == 0


def test_disabled_option_and_read_only_editor_do_nothing(qtbot, setup) -> None:
    editor, player, _pause, settings = setup
    settings["value"] = PlayerSettings(pause_while_typing=False)
    qtbot.keyClicks(editor, "a")
    assert player.pauses == 0
    settings["value"] = PlayerSettings(pause_while_typing=True)
    editor.setReadOnly(True)
    qtbot.keyClicks(editor, "a")
    assert player.pauses == 0
