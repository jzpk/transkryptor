"""Niepewne słowa szkicu ASR w edytorze (kotwice słów ``SyncController``).

Kropkowane podkreślenie (``UNCERTAIN_LAYER``) słów o pewności poniżej progu
z ustawień, w widocznej części tekstu; poprawione słowo traci podkreślenie.
Podpowiedź nad słowem podaje pewność, a skróty „następne/poprzednie niepewne
słowo” zaznaczają kolejne takie słowo (``word_selected`` - odsłuch w pętli).
"""

from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING

from PySide6.QtCore import QObject, QTimer, Signal
from PySide6.QtGui import QColor, QTextCursor

from transkryptor.document.anchors import WORD
from transkryptor.i18n import tr
from transkryptor.settings import AsrSettings
from transkryptor.ui.editor import TranscriptionEditor
from transkryptor.ui.highlights import UNCERTAIN_LAYER, dotted_underline
from transkryptor.ui.navigation import step
from transkryptor.ui.theme import tokens

if TYPE_CHECKING:
    from transkryptor.ui.sync_controller import TrackedAnchor

# Podkreślenia niepewnych słów po edycji lub przewinięciu (debounce).
UNCERTAIN_DEBOUNCE_MS = 200


class UncertainWords(QObject):
    """Podkreślenia, podpowiedzi i nawigacja po niepewnych słowach."""

    # Słowo zaznaczone nawigacją (kotwica ``Anchor``) - do odsłuchu.
    word_selected = Signal(object)

    def __init__(
        self,
        editor: TranscriptionEditor,
        items: Callable[[], list[TrackedAnchor]],
        asr_settings: Callable[[], AsrSettings],
        show_status: Callable[[str], None],
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self._editor = editor
        self._items = items
        self._asr_settings = asr_settings
        self._show_status = show_status
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(UNCERTAIN_DEBOUNCE_MS)
        self._timer.timeout.connect(self.update)
        editor.tooltip_providers.append(self.tooltip_at)
        editor.document().contentsChanged.connect(self.schedule)
        editor.verticalScrollBar().valueChanged.connect(self.schedule)

    def schedule(self) -> None:
        if any(item.anchor.source == WORD for item in self._items()) or (
            self._editor.highlight_layer(UNCERTAIN_LAYER)
        ):
            self._timer.start()

    def _items_in(self, first: int, last: int) -> list[TrackedAnchor]:
        """Niepoprawione niepewne słowa przecinające zakres pozycji Qt."""
        settings = self._asr_settings()
        if not settings.show_uncertain_words:
            return []
        threshold = settings.word_threshold
        return [
            item
            for item in self._items()
            if item.anchor.is_uncertain(threshold)
            and item.cursor.selectionEnd() >= first
            and item.cursor.selectionStart() <= last
            and item.alive
            and not item.edited
        ]

    def update(self) -> None:
        """Podkreśla niepewne słowa w widocznej części edytora (PERF-06)."""
        self._timer.stop()
        if not any(item.anchor.source == WORD for item in self._items()):
            self._editor.set_highlight_layer(UNCERTAIN_LAYER, [])
            return
        positions = self._editor.position_map()
        first, last = self._editor.visible_range(positions)
        color = QColor(tokens().danger)
        self._editor.set_highlight_layer(
            UNCERTAIN_LAYER,
            [
                dotted_underline(QTextCursor(item.cursor), color)
                for item in self._items_in(
                    positions.to_qt(first), positions.to_qt(last)
                )
            ],
        )

    def words(self) -> list[str]:
        """Tekst wszystkich podkreślanych słów (cały dokument; testy)."""
        return [
            item.cursor.selectedText()
            for item in self._items_in(0, self._editor.document().characterCount())
        ]

    def ranges(self) -> list[tuple[int, int]]:
        """Zakresy (pozycje Pythona) niepewnych słów w całym dokumencie."""
        positions = self._editor.position_map()
        return [
            self._editor.selection_range(item.cursor, positions)
            for item in self._items_in(0, self._editor.document().characterCount())
        ]

    def go_to(self, direction: int) -> bool:
        """Zaznacza następne (1) albo poprzednie (-1) niepewne słowo.

        Z nagraniem słowo jest od razu odtwarzane w pętli (do pauzy), jak
        po ``Ctrl+klik``. False - w tekście nie ma niepewnych słów.
        """
        items = sorted(
            self._items_in(0, self._editor.document().characterCount()),
            key=lambda item: item.cursor.selectionStart(),
        )
        cursor = self._editor.textCursor()
        target = step(
            [(i.cursor.selectionStart(), i.cursor.selectionEnd()) for i in items],
            (cursor.selectionStart(), cursor.selectionEnd()),
            direction,
        )
        if target is None:
            self._show_status(tr("sync.uncertain.none"))
            return False
        index, wrapped = target
        item = items[index]
        self._editor.setTextCursor(QTextCursor(item.cursor))
        self._editor.ensureCursorVisible()
        self._editor.setFocus()
        message = tr(
            "sync.uncertain.position",
            index=index + 1,
            count=len(items),
            percent=round((item.anchor.probability or 0.0) * 100),
        )
        if wrapped:
            message = f"{message} - {tr('sync.uncertain.wrapped')}"
        self._show_status(message)
        self.word_selected.emit(item.anchor)
        return True

    def tooltip_at(self, position: int) -> str | None:
        positions = self._editor.position_map()
        qt_position = positions.to_qt(position)
        for item in self._items_in(qt_position, qt_position):
            if item.cursor.selectionStart() <= qt_position < item.cursor.selectionEnd():
                probability = item.anchor.probability or 0.0
                return tr("sync.uncertain.tooltip", percent=round(probability * 100))
        return None
