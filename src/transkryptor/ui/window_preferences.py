"""Okno „Ustawienia…” i zapamiętywane wybory okna głównego.

``WindowPreferences`` otwiera okno ustawień i zapisuje jego wynik (także
reguły użytkownika), przełącza motyw i zapamiętuje drobne wybory zrobione
w oknie głównym: rozwinięcie fali, spektrogramu i ostrzeżeń, dźwięk, opcje
eksportu i podpis komentarzy.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace
from typing import TYPE_CHECKING

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication

from transkryptor.errors import AppError
from transkryptor.i18n import tr
from transkryptor.notation.rules import PhoneticRule
from transkryptor.settings import ExportSettings, PlayerSettings
from transkryptor.ui import icons
from transkryptor.ui.messages import show_error
from transkryptor.ui.rules_editor import show_rule_errors
from transkryptor.ui.settings_dialog import SettingsDialog, SettingsStep
from transkryptor.ui.theme import apply_theme, resolve_tokens, tokens

if TYPE_CHECKING:
    from transkryptor.ui.main_window import MainWindow


class WindowPreferences:
    """Ustawienia z okna „Ustawienia…” i wybory zapamiętywane w oknie."""

    def __init__(self, window: MainWindow) -> None:
        self._window = window
        self._store = window.settings_store

    # --- okno „Ustawienia…” -------------------------------------------------

    def open_settings(self, prepare: SettingsStep | None = None) -> None:
        """Okno ustawień; ``prepare`` może od razu wybrać zakładkę."""
        dialog = self.create_dialog()
        if prepare is not None:
            prepare(dialog)
        if dialog.exec() == SettingsDialog.DialogCode.Accepted:
            self.accept_dialog(dialog)

    def create_dialog(self) -> SettingsDialog:
        window = self._window
        return SettingsDialog(
            self._store.current,
            window,
            builtin_rules=window.rules_store.builtin,
            user_rules=window.rules_store.user_rules,
            document_text=window.editor.plain_text(),
            model_manager=window.asr_panel.manager,
            profiles=window.profiles,
        )

    def accept_dialog(self, dialog: SettingsDialog) -> None:
        """Zapisuje ustawienia i - gdy się zmieniły - reguły użytkownika."""
        window = self._window
        user_rules = dialog.user_rules()
        if user_rules != window.rules_store.user_rules:
            try:
                window.rules_store.save_user_rules(user_rules)
            except AppError as error:
                show_error(window, tr("settings.rules.save_error"), error)
        # Zmiany pól należą do bieżącego profilu; wybrany profil - po nich.
        window.profiles.save_settings(dialog.settings())
        if dialog.requested_tutorial is not None:
            window.tutorials.start(dialog.requested_tutorial)

    def edit_new_rule(self, rule: PhoneticRule) -> None:
        """Ustawienia na zakładce reguł z regułą zaproponowaną z poprawek."""
        self.open_settings(lambda dialog: dialog.open_rules_with(rule))

    def open_snippets(self) -> None:
        self.open_settings(SettingsDialog.open_snippets)

    def report_rule_errors(self) -> None:
        """ACC-42: błędne reguły z pliku użytkownika - komunikat przy starcie."""
        rules = self._window.rules_store
        show_rule_errors(self._window, rules.path, rules.errors)

    # --- motyw --------------------------------------------------------------

    def on_color_scheme_changed(self, _scheme: Qt.ColorScheme) -> None:
        """Motyw „zgodny z systemem” podąża za przełączeniem trybu systemu."""
        self.apply_theme(self._store.current.appearance.theme)

    def apply_theme(self, choice: str) -> None:
        """Przełącza motyw aplikacji i przerysowuje ikony w nowych kolorach."""
        app = QApplication.instance()
        if not isinstance(app, QApplication):
            return
        target = resolve_tokens(choice, app)
        if target is tokens():
            return
        window = self._window
        apply_theme(app, target)
        icons.refresh(window)
        window.sync.refresh_theme()
        window.waveform.view.update()
        # Ikony listy ostrzeżeń powstają przy walidacji.
        window.notation.schedule_validation()

    # --- wybory zapamiętywane w oknie ---------------------------------------

    def set_readiness_check(self, enabled: bool) -> None:
        export = self._store.current.export
        self.save_export(replace(export, readiness_check=enabled))

    def save_export(self, export: ExportSettings) -> None:
        """Ostatni format i opcje okna „Eksportuj jako…” są pamiętane."""
        current = self._store.current
        if current.export != export:
            self._store.save(replace(current, export=export))

    def on_waveform_expanded(self, expanded: bool) -> None:
        """Zwinięcie fali jest zapamiętywane w ustawieniach."""
        self._update_player(lambda p: replace(p, waveform_visible=expanded))

    def on_spectrogram_expanded(self, expanded: bool) -> None:
        """Rozwinięcie spektrogramu jest zapamiętywane w ustawieniach."""
        self._update_player(lambda p: replace(p, spectrogram_visible=expanded))

    def on_sound_changed(self) -> None:
        """Głośność i filtry z menu „Dźwięk” są zapamiętywane w ustawieniach."""
        self._update_player(self._window.player_bar.sound_settings)

    def _update_player(
        self, change: Callable[[PlayerSettings], PlayerSettings]
    ) -> None:
        current = self._store.current
        player = change(current.player)
        if player != current.player:
            self._store.save(replace(current, player=player))

    def on_warnings_expanded(self, expanded: bool) -> None:
        """Zwinięcie listy ostrzeżeń jest zapamiętywane w ustawieniach."""
        current = self._store.current
        if current.editor.warnings_visible != expanded:
            editor = replace(current.editor, warnings_visible=expanded)
            self._store.save(replace(current, editor=editor))

    def comment_author(self) -> str:
        """Podpis komentarzy: zapamiętany, a za pierwszym razem autor transkrypcji."""
        return (
            self._store.current.review.comment_author
            or self._window.author_edit.text().strip()
        )

    def remember_comment_author(self, author: str) -> None:
        current = self._store.current
        review = replace(current.review, comment_author=author)
        self._store.save(replace(current, review=review))
