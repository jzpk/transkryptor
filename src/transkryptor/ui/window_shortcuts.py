"""Skróty okna głównego: akcje według identyfikatorów z ``SHORTCUT_ACTIONS``.

Zbiera akcje okna i jego kontrolerów pod identyfikatorami skrótów i stosuje
skróty z ustawień bez restartu (ACC-43). Nowa akcja ze skrótem trafia
do :func:`collect_shortcut_actions`.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from PySide6.QtGui import QAction

from transkryptor.ui.navigation import BACKWARD, FORWARD
from transkryptor.ui.shortcuts import (
    ADD_COMMENT_ID,
    MARK_VERIFIED_ID,
    NEXT_COMMENT_ID,
    NEXT_GAP_ID,
    NEXT_UNCERTAIN_ID,
    NEXT_UNVERIFIED_ID,
    PREVIOUS_COMMENT_ID,
    PREVIOUS_GAP_ID,
    PREVIOUS_UNCERTAIN_ID,
    SERIES_NEXT_ID,
    SHORTCUT_ACTIONS_BY_ID,
    SUPERSCRIPT_ID,
    apply_shortcuts,
    marker_id,
    player_id,
    project_id,
    search_id,
)

if TYPE_CHECKING:
    from transkryptor.ui.main_window import MainWindow


def create_review_actions(window: MainWindow) -> dict[str, QAction]:
    """Przejścia po niepewnych słowach i komentarzach oraz postęp weryfikacji."""
    actions: dict[str, QAction] = {
        MARK_VERIFIED_ID: window.verification.mark_action,
        NEXT_UNVERIFIED_ID: window.verification.next_action,
    }
    handlers = {
        NEXT_UNCERTAIN_ID: lambda: window.sync.uncertain.go_to(FORWARD),
        PREVIOUS_UNCERTAIN_ID: lambda: window.sync.uncertain.go_to(BACKWARD),
        NEXT_COMMENT_ID: lambda: window.comments.go_to(FORWARD),
        PREVIOUS_COMMENT_ID: lambda: window.comments.go_to(BACKWARD),
    }
    for action_id, handler in handlers.items():
        action = QAction(SHORTCUT_ACTIONS_BY_ID[action_id].label, window)
        action.triggered.connect(lambda _checked=False, run=handler: run())
        window.addAction(action)
        actions[action_id] = action
    return actions


def collect_shortcut_actions(window: MainWindow) -> dict[str, QAction]:
    """Akcje okna według identyfikatorów z ``SHORTCUT_ACTIONS``."""
    actions: dict[str, QAction] = {
        SUPERSCRIPT_ID: window.superscript_action,
        project_id("new"): window.new_action,
        project_id("open"): window.open_action,
        project_id("save"): window.save_action,
        project_id("save_as"): window.save_as_action,
        project_id("export"): window.export_action,
        project_id("settings"): window.settings_action,
        project_id("close"): window.close_action,
        project_id("corpus"): window.corpus_action,
        SERIES_NEXT_ID: window.series.next_action,
    }
    for key, action in window.marker_actions.items():
        actions[marker_id(key)] = action
    for key, action in window.player_actions.items():
        actions[player_id(key)] = action
    for key, action in window.search_actions.items():
        actions[search_id(key)] = action
    actions.update(window.speaker_actions)
    actions[ADD_COMMENT_ID] = window.comments.add_action
    actions[NEXT_GAP_ID] = window.coverage.next_action
    actions[PREVIOUS_GAP_ID] = window.coverage.previous_action
    actions.update(window.review_actions)
    actions.update(window.zoom.actions)
    return actions


def apply_window_shortcuts(
    window: MainWindow, shortcuts: dict[str, tuple[str, ...]]
) -> None:
    """ACC-43: nowe skróty i podpowiedzi działają od razu, bez restartu."""
    for action_id, action in window.shortcut_actions.items():
        apply_shortcuts(action, shortcuts.get(action_id, ()))
    window.player_bar.apply_shortcuts(
        {key: shortcuts.get(player_id(key), ()) for key in window.player_actions}
    )
    window.search_bar.apply_shortcuts(
        shortcuts.get(search_id("find_next"), ()),
        shortcuts.get(search_id("find_previous"), ()),
    )
