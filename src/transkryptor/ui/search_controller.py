"""Logika paska wyszukiwania: trafienia, podświetlenia i zamiana (propozycja 20).

Wyszukiwanie i parsowanie zamiennika to czyste funkcje z
``document/search.py``; kontroler łączy je z edytorem. Podświetlenia są
warstwą ``ExtraSelections`` (widok), więc nie trafiają do dokumentu ani do
DOCX. Podświetlane są tylko trafienia w widocznej części edytora (PERF-06)
- przewinięcie i zmiana rozmiaru odświeżają je bez ponownego wyszukiwania;
licznik pokazuje wszystkie trafienia. Zamiana idzie przez
``apply_tracked_replacements`` - „zamień wszystkie” to jeden krok cofania
(NFR-04). Trafienia i pozycje kursora są w punktach kodowych Pythona
(przeliczane przez ``PositionMap``).
"""

from __future__ import annotations

from bisect import bisect_left, bisect_right
from collections.abc import Callable

import regex
from PySide6.QtCore import QEvent, QObject, Qt, QTimer
from PySide6.QtGui import QAction, QColor, QKeySequence, QTextCursor
from PySide6.QtWidgets import QWidget

from transkryptor.document.search import (
    ParsedReplacement,
    SearchError,
    compile_query,
    expand_matches,
    find_all,
    parse_replacement,
    restrict_to,
)
from transkryptor.i18n import tr
from transkryptor.ui.editor import TranscriptionEditor
from transkryptor.ui.highlights import SEARCH_LAYER
from transkryptor.ui.highlights import background as highlight
from transkryptor.ui.search_bar import SearchBar
from transkryptor.ui.shortcuts import (
    FIND_NEXT_SHORTCUT,
    FIND_PREVIOUS_SHORTCUT,
    FIND_SHORTCUT,
    REPLACE_SHORTCUT,
)
from transkryptor.ui.theme import tokens

SEARCH_DEBOUNCE_MS = 150
MATCH_ALPHA = 70
CURRENT_MATCH_ALPHA = 170
# Bezpiecznik na bardzo gęste trafienia w jednym ekranie (np. „e”).
MAX_VISIBLE_HIGHLIGHTS = 1000


class SearchController(QObject):
    """Steruje paskiem ``SearchBar`` dla edytora transkrypcji."""

    def __init__(
        self,
        editor: TranscriptionEditor,
        bar: SearchBar,
        parent: QObject | None = None,
        informant_spans: Callable[[], list[tuple[int, int]]] | None = None,
    ) -> None:
        super().__init__(parent)
        self.editor = editor
        self.bar = bar
        # Akapity informatorów dla filtra „tylko informator” (faza 12).
        self._informant_spans = informant_spans
        self._matches: list[tuple[int, int]] = []
        self._current: int | None = None
        self._query_error: str | None = None
        self._compiled: regex.Pattern[str] | None = None

        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(SEARCH_DEBOUNCE_MS)
        self._timer.timeout.connect(self.refresh)

        editor.document().contentsChanged.connect(self._on_text_changed)
        editor.verticalScrollBar().valueChanged.connect(self._on_view_changed)
        editor.horizontalScrollBar().valueChanged.connect(self._on_view_changed)
        editor.viewport().installEventFilter(self)
        bar.query_changed.connect(self._on_query_changed)
        bar.replacement_changed.connect(self._update_preview)
        bar.next_requested.connect(self.find_next)
        bar.previous_requested.connect(self.find_previous)
        bar.replace_requested.connect(self.replace_current)
        bar.replace_all_requested.connect(self.replace_all)
        bar.close_requested.connect(self.close)

    def create_actions(self, owner: QWidget) -> dict[str, QAction]:
        """Ctrl+F / Ctrl+H / F3 / Shift+F3 z fokusem w edytorze (poza paskiem)."""
        definitions = (
            ("find", tr("search.action.find"), FIND_SHORTCUT, self.open_find),
            (
                "replace",
                tr("search.action.replace"),
                REPLACE_SHORTCUT,
                self.open_replace,
            ),
            (
                "find_next",
                tr("search.action.next"),
                FIND_NEXT_SHORTCUT,
                self.find_next,
            ),
            (
                "find_previous",
                tr("search.action.previous"),
                FIND_PREVIOUS_SHORTCUT,
                self.find_previous,
            ),
        )
        actions: dict[str, QAction] = {}
        for key, label, shortcut, handler in definitions:
            action = QAction(label, owner)
            action.setShortcut(QKeySequence(shortcut))
            action.setShortcutContext(Qt.ShortcutContext.ApplicationShortcut)
            action.triggered.connect(lambda _checked=False, run=handler: run())
            owner.addAction(action)
            actions[key] = action
        return actions

    # --- otwieranie i zamykanie --------------------------------------------

    @property
    def matches(self) -> list[tuple[int, int]]:
        return list(self._matches)

    @property
    def current_index(self) -> int | None:
        return self._current

    def is_open(self) -> bool:
        # ``isHidden`` nie zależy od widoczności okna (testy offscreen).
        return not self.bar.isHidden()

    def open_find(self) -> None:
        self._open(replace=False)

    def open_replace(self) -> None:
        self._open(replace=True)

    def _open(self, replace: bool) -> None:
        selected = self.editor.textCursor().selectedText()
        # Zaznaczenie w jednym wierszu wypełnia pole „Szukaj” (U+2029 = akapit).
        if selected and " " not in selected:
            self.bar.find_edit.setText(selected)
        self.bar.set_replace_mode(replace)
        self.bar.show()
        if replace and self.bar.find_edit.text():
            self.bar.replace_edit.setFocus()
            self.bar.replace_edit.selectAll()
        else:
            self.bar.find_edit.setFocus()
            self.bar.find_edit.selectAll()
        self.refresh()
        self._update_preview()

    def close(self) -> None:
        """Esc: chowa pasek, usuwa podświetlenia i oddaje fokus edytorowi."""
        self._timer.stop()
        self.bar.hide()
        self._matches = []
        self._current = None
        self.editor.set_highlight_layer(SEARCH_LAYER, [])
        self.editor.setFocus()

    # --- trafienia ----------------------------------------------------------

    def _on_text_changed(self) -> None:
        if self.is_open():
            self._timer.start()

    def _on_query_changed(self) -> None:
        self._current = None
        self.refresh()
        # Tryb wyrażeń regularnych zmienia znaczenie ``\\1`` w zamienniku.
        self._update_preview()

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:  # API Qt
        if event.type() == QEvent.Type.Resize:
            self._on_view_changed()
        return super().eventFilter(watched, event)

    def _on_view_changed(self) -> None:
        if self.is_open() and self._matches:
            self._update_highlights()

    def _pattern(self) -> regex.Pattern[str] | None:
        query = self.bar.find_edit.text()
        self._query_error = None
        self._compiled = None
        if not query:
            return None
        try:
            self._compiled = compile_query(query, self.bar.options())
        except SearchError as error:
            self._query_error = str(error)
        return self._compiled

    def refresh(self) -> None:
        """Przelicza trafienia i podświetlenia (ACC-27: błąd → komunikat)."""
        self._timer.stop()
        pattern = self._pattern()
        self._matches = []
        if pattern is not None:
            try:
                self._matches = find_all(self.editor.plain_text(), pattern)
            except SearchError as error:  # SEC-03: wzorzec zbyt kosztowny
                self._query_error = str(error)
            if self.bar.informant_only and self._informant_spans is not None:
                self._matches = restrict_to(self._matches, self._informant_spans())
        if self._current is not None and self._current >= len(self._matches):
            self._current = None
        self._show_state()

    def _show_state(self) -> None:
        self.bar.set_error(self._query_error or self._replacement_error())
        self.bar.set_count(self._current, len(self._matches))
        self._update_highlights()

    def _update_highlights(self) -> None:
        """Podświetla trafienia w widocznej części edytora (PERF-06)."""
        if not self._matches:
            self.editor.set_highlight_layer(SEARCH_LAYER, [])
            return
        positions = self.editor.position_map()
        first, last = self.editor.visible_range(positions)
        # Trafienia nie nakładają się, więc są posortowane po obu końcach.
        lo = bisect_right(self._matches, first, key=lambda match: match[1])
        hi = bisect_left(self._matches, last, key=lambda match: match[0])
        hi = min(hi, lo + MAX_VISIBLE_HIGHLIGHTS)
        t = tokens()
        selections = []
        for index in range(lo, hi):
            start, end = self._matches[index]
            color = QColor(t.accent)
            color.setAlpha(
                CURRENT_MATCH_ALPHA if index == self._current else MATCH_ALPHA
            )
            cursor = self.editor.track_range(start, end, positions)
            selections.append(highlight(cursor, color))
        self.editor.set_highlight_layer(SEARCH_LAYER, selections)

    def find_next(self) -> None:
        self._step(forward=True)

    def find_previous(self) -> None:
        self._step(forward=False)

    def _step(self, forward: bool) -> None:
        if not self.is_open():
            self.open_find()
        self.refresh()
        if not self._matches:
            return
        # Pozycje kursora (Qt, UTF-16) → punkty kodowe, jak trafienia (BUG-02).
        selection_start, selection_end = self.editor.selection_range(
            self.editor.textCursor()
        )
        if forward:
            following = bisect_left(
                self._matches, selection_end, key=lambda match: match[0]
            )
            self._current = following if following < len(self._matches) else 0
        else:
            preceding = bisect_right(
                self._matches, selection_start, key=lambda match: match[1]
            )
            self._current = preceding - 1 if preceding else len(self._matches) - 1
        self._select_current()

    def _select_current(self) -> None:
        if self._current is None:
            return
        start, end = self._matches[self._current]
        self.editor.setTextCursor(self.editor.track_range(start, end))
        self.editor.ensureCursorVisible()
        self._show_state()

    # --- zamiana ------------------------------------------------------------

    def _parse_replacement(self) -> ParsedReplacement:
        """Zamiennik z pola; w trybie wyrażeń regularnych z grupami (``\\1``)."""
        groups = self.bar.options().regex
        replacement = parse_replacement(self.bar.replace_edit.text(), groups)
        pattern = self._compiled
        if pattern is not None and replacement.max_group() > pattern.groups:
            raise SearchError(tr("search.error.group", group=replacement.max_group()))
        return replacement

    def _replacement(self) -> ParsedReplacement | None:
        try:
            return self._parse_replacement()
        except SearchError:
            return None

    def _replacement_error(self) -> str | None:
        if not self.bar.is_replace_mode():
            return None
        try:
            self._parse_replacement()
        except SearchError as error:
            return str(error)
        return None

    def _replacements(
        self, replacement: ParsedReplacement
    ) -> list[ParsedReplacement] | None:
        """Zamiennik każdego trafienia (z tekstem grup); błąd - w pasku."""
        if self._compiled is None:
            return None
        try:
            return expand_matches(
                self.editor.plain_text(), self._compiled, self._matches, replacement
            )
        except SearchError as error:
            self.bar.set_error(str(error))
            return None

    def _update_preview(self) -> None:
        replacement = self._replacement()
        if replacement is not None:
            # Odwołania do grup podgląd pokazuje dosłownie (``\1``).
            replacement = replacement.expand(lambda number: f"\\{number}")
        self.bar.set_preview(replacement)
        self.bar.set_error(self._query_error or self._replacement_error())

    def replace_current(self) -> None:
        """Zamienia bieżące trafienie i przechodzi do następnego."""
        replacement = self._replacement()
        self.refresh()
        if replacement is None or not self._matches:
            return
        if self._current is None:
            self.find_next()
            return
        start, end = self._matches[self._current]
        expanded = self._replacements(replacement)
        if expanded is None:
            return
        replacement = expanded[self._current]
        cursor = self.editor.track_range(start, end)
        self.editor.apply_tracked_replacements(
            [(cursor, replacement.text, replacement.superscript_ranges)]
        )
        after = QTextCursor(self.editor.document())
        after.setPosition(cursor.selectionEnd())
        self.editor.setTextCursor(after)
        self._current = None
        self.refresh()
        if self._matches:
            self.find_next()

    def replace_all(self) -> int:
        """ACC-26: zamienia wszystkie trafienia jednym krokiem cofania."""
        replacement = self._replacement()
        self.refresh()
        if replacement is None or not self._matches:
            return 0
        expanded = self._replacements(replacement)
        if expanded is None:
            return 0
        cursors = [self.editor.track_range(s, e) for s, e in self._matches]
        self.editor.apply_tracked_replacements(
            [
                (cursor, item.text, item.superscript_ranges)
                for cursor, item in zip(cursors, expanded, strict=True)
            ]
        )
        count = len(cursors)
        self._current = None
        self.refresh()
        self.bar.count_label.setText(tr("search.replaced", count=count))
        return count
