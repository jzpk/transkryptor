"""Układ okna głównego: karta edytora, kolumna porównania, doki i pasek stanu.

``EditorArea`` to środek okna - karta edytora z metryczką i paskiem
wyszukiwania, kolumna porównania wersji (faza 14) i zwijana karta ostrzeżeń.
``WindowDocks`` - doki ASR, porównania i komentarzy po prawej stronie.
``WindowStatus`` - pasek stanu oraz tytuł okna z gwiazdką niezapisanych zmian.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import QSplitter, QVBoxLayout, QWidget

from transkryptor.i18n import tr
from transkryptor.ui.layout import (
    card,
    editor_header,
    header_row,
    label,
    shrinkable,
    side_dock,
    word_count_text,
)
from transkryptor.ui.status_links import changelog_button, report_button
from transkryptor.ui.theme import set_props
from transkryptor.ui.warnings_panel import WarningsCard
from transkryptor.ui.wrap_row import ElidedLabel

if TYPE_CHECKING:
    from transkryptor.ui.main_window import MainWindow

# Pełna synchronizacja edytora z dokumentem (licznik słów, stan) po przerwie
# w pisaniu; zapis, eksport i walidacja synchronizują od razu.
SYNC_DEBOUNCE_MS = 300
WINDOW_TITLE = "Transkryptor"


class EditorArea(QWidget):
    """Edytor z kolumną porównania nad zwijaną kartą ostrzeżeń."""

    def __init__(self, window: MainWindow) -> None:
        super().__init__()
        self.setObjectName("central")
        # Nagłówek karty edytora: tytuł oraz metadane trafiające do DOCX.
        self.word_count_label = label("", "badge")
        header = editor_header(
            self.word_count_label, window.author_edit, window.date_edit
        )
        editor_card = card(
            header,
            window.metadata_form,
            window.editor,
            window.search_bar,
            stretch_index=1,
        )
        self.compare_title = shrinkable(label("", "muted"))
        self.compare_card = card(
            header_row(
                (16, 10, 12, 10),
                label(tr("compare.column"), "section"),
                self.compare_title,
            ),
            window.compare_view,
            stretch_index=0,
        )
        self.compare_card.hide()
        self.compare_columns = columns = QSplitter(Qt.Orientation.Horizontal)
        columns.setChildrenCollapsible(False)
        columns.setHandleWidth(12)
        columns.addWidget(editor_card)
        columns.addWidget(self.compare_card)

        self.unify_ellipses_action = window.notation.create_unify_action(window)
        self.warnings_card: WarningsCard = WarningsCard(
            window.warnings_panel,
            window.warning_count_label,
            self.unify_ellipses_action,
        )

        # Edytor dostaje większość wysokości; ostrzeżenia można zwinąć (#58).
        splitter = QSplitter(Qt.Orientation.Vertical)
        splitter.setChildrenCollapsible(False)
        splitter.setHandleWidth(12)
        splitter.addWidget(columns)
        splitter.addWidget(self.warnings_card)
        splitter.setStretchFactor(0, 1)
        splitter.setStretchFactor(1, 0)
        splitter.setSizes([600, 120])

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 12)
        layout.setSpacing(12)
        layout.addWidget(window.player_bar)
        layout.addWidget(splitter, stretch=1)

    def show_compare_column(self, name: str | None) -> None:
        """Kolumna porównania z nazwą projektu (None - schowana)."""
        self.compare_card.setVisible(name is not None)
        if name is not None:
            # Obie wersje równej szerokości.
            half = max(self.compare_columns.width() // 2, 1)
            self.compare_columns.setSizes([half, half])
            self.compare_title.setText(name)


class WindowDocks:
    """Doki po prawej: panel ASR, lista porównania i komentarze (w zakładkach)."""

    def __init__(self, window: MainWindow) -> None:
        self._window = window
        self.asr_dock = side_dock(
            window, tr("main.asr_dock"), "asr_dock", window.asr_panel
        )
        self.compare_dock = side_dock(
            window, tr("compare.dock"), "compare_dock", window.compare.panel
        )
        window.tabifyDockWidget(self.asr_dock, self.compare_dock)
        self.comments_dock = side_dock(
            window, tr("comments.dock"), "comments_dock", window.comments.panel
        )
        window.tabifyDockWidget(self.asr_dock, self.comments_dock)
        self.asr_dock.raise_()
        self.compare_dock.hide()
        # Zamknięcie doku kończy porównanie (kolumna nie zostaje bez listy).
        self.compare_dock.visibilityChanged.connect(self._on_compare_visibility)

    def show_compare(self, name: str | None) -> None:
        """Kolumna i lista porównania z nazwą projektu (None - schowane)."""
        self._window.editor_area.show_compare_column(name)
        if name is not None:
            self.compare_dock.show()
            self.compare_dock.raise_()
        else:
            self.compare_dock.hide()

    def _on_compare_visibility(self, visible: bool) -> None:
        # Dok schowany za zakładką ASR też jest „niewidoczny” - porównanie
        # kończy dopiero zamknięcie doku.
        compare = self._window.compare
        if not visible and self.compare_dock.isHidden() and compare.active:
            compare.finish()


class WindowStatus:
    """Pasek stanu, licznik słów i tytuł okna (gwiazdka - niezapisane zmiany)."""

    def __init__(self, window: MainWindow) -> None:
        self._window = window
        status = window.statusBar()
        status.setSizeGripEnabled(False)
        # Lewy dolny róg: historia zmian i formularz zgłoszeń (``status_links``).
        self.changelog_button = changelog_button(window)
        status.addWidget(self.changelog_button)
        self.report_button = report_button()
        status.addWidget(self.report_button)
        # Samouczki: menu z listą przewodników po oknie.
        status.addWidget(window.tutorials.button)
        # Propozycja reguły z powtarzalnych poprawek szkicu (ukryta bez niej).
        status.addPermanentWidget(window.learning.button)
        status.addPermanentWidget(window.series.button)
        status.addPermanentWidget(window.profiles.switcher)
        status.addPermanentWidget(window.progress.goal_label)
        self.export_status_label: ElidedLabel = ElidedLabel()
        self.export_status_label.setObjectName("export_status_label")
        status.addPermanentWidget(self.export_status_label)
        # Odroczone odświeżanie tytułu i komentarzy po edycji (PERF-02).
        self._timer: QTimer = QTimer(window)
        self._timer.setSingleShot(True)
        self._timer.setInterval(SYNC_DEBOUNCE_MS)
        self._timer.timeout.connect(self.update_title)
        self._timer.timeout.connect(window.comments.refresh)

    def text_edited(self) -> None:
        """Każde naciśnięcie klawisza: tylko gwiazdka i odroczone odświeżenie."""
        self.show_dirty_state(unsaved=True, dirty=True)
        self._timer.start()

    def update_title(self) -> None:
        """Odświeża tytuł okna, licznik słów i stan eksportu w pasku stanu.

        Gwiazdka w tytule: niezapisane zmiany projektu, a bez pliku
        projektu - niewyeksportowane zmiany.
        """
        self._timer.stop()
        window = self._window
        document = window.document
        uses_speakers = bool(document.paragraph_speakers)
        informant = window.informant_spans() if uses_speakers else None
        window.word_count_label.setText(word_count_text(document.text, informant))
        window.search_bar.set_informant_filter_available(uses_speakers)
        # Cofnięcie przypisania mówcy zmienia tylko format bloku.
        window.editor.refresh_speakers()
        self.show_dirty_state(window.session.has_unsaved_work, document.is_dirty)

    def show_dirty_state(self, unsaved: bool, dirty: bool) -> None:
        """Gwiazdka w tytule i stan eksportu w pasku stanu."""
        marker = "*" if unsaved else ""
        if self._window.project_lock.read_only:
            marker += " " + tr("project_lock.read_only.title_marker")
        name = self._window.session.project_name
        self._window.setWindowTitle(
            f"{WINDOW_TITLE} - {name}{marker}" if name else f"{WINDOW_TITLE}{marker}"
        )
        self.export_status_label.setText(
            tr("session.status_dirty") if dirty else tr("session.status_clean")
        )
        set_props(
            self.export_status_label, role="badge", tone="warning" if dirty else ""
        )
