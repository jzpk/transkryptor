"""Edytor rich text ręcznej transkrypcji.

Edytor jest źródłem prawdy dla tekstu i formatowania w fazie 02: natywny
stos undo/redo QTextDocument obsługuje cofanie (NFR-04), a model ``Document``
jest synchronizowaną projekcją używaną przez walidator i metadane.

Publiczne API edytora przyjmuje i zwraca pozycje Pythona (punkty kodowe);
przeliczenie na pozycje Qt (UTF-16) odbywa się tutaj (``ui/positions.py``).

UI nie zawiera reguł lingwistycznych - jedynie wstawia markery i formatowanie
zdefiniowane w ``ui/markers.py`` oraz prezentuje wyniki ``notation``.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Sequence

from PySide6.QtCore import QEvent, QPoint, Qt, Signal
from PySide6.QtGui import (
    QColor,
    QContextMenuEvent,
    QFont,
    QHelpEvent,
    QKeyEvent,
    QMouseEvent,
    QPaintEvent,
    QResizeEvent,
    QTextBlock,
    QTextBlockFormat,
    QTextCharFormat,
    QTextCursor,
    QWheelEvent,
)
from PySide6.QtWidgets import QMenu, QTextEdit, QToolTip

from transkryptor.document.model import Document
from transkryptor.i18n import tr
from transkryptor.settings import EditorSettings
from transkryptor.ui import editor_document as content
from transkryptor.ui.fonts import text_font_family
from transkryptor.ui.highlights import REVIEW_LAYER, HighlightLayers
from transkryptor.ui.highlights import background as highlight
from transkryptor.ui.markers import ASIDE_TEXT, mark_selection
from transkryptor.ui.point_markers import PointMarkers
from transkryptor.ui.positions import PositionMap
from transkryptor.ui.speaker_gutter import SpeakerGutter, block_speaker

# Półprzezroczyste tło czytelne w jasnym i ciemnym motywie.
REVIEW_HIGHLIGHT = QColor(255, 200, 0, 90)

# Tekst transkrypcji czyta się godzinami - większy niż reszta interfejsu.
EDITOR_FONT_SCALE = 1.25


class TranscriptionEditor(QTextEdit):
    """QTextEdit z akcjami notacji transkrypcji."""

    # Ctrl+klik lewym przyciskiem: pozycja tekstu (punkty kodowe) - odtworzenie
    # nagrania od kotwicy czasowej (faza 11).
    ctrl_clicked = Signal(int)
    # Klik w etykietę mówcy: pozycja początku akapitu (punkty kodowe) i punkt
    # ekranu dla menu wyboru mówcy (faza 12).
    speaker_label_clicked = Signal(int, QPoint)
    # Ctrl + kółko myszy: krok powiększenia tekstu (+1 większy, -1 mniejszy).
    zoom_requested = Signal(int)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setAcceptRichText(True)
        # Brak autokorekty/automatycznego formatowania: tekst transkrybenta
        # nie może być normalizowany (ACC-01).
        self.setAutoFormatting(QTextEdit.AutoFormattingFlag.AutoNone)
        self.setObjectName("editor")
        self.setPlaceholderText(tr("editor.placeholder"))
        self._base_font = QFont(self.font())
        self._layers = HighlightLayers()
        # Podpowiedzi i menu kontekstowe dla pozycji tekstu (punkty kodowe) -
        # dopisują kontrolery (opis ostrzeżenia, „Ignoruj tutaj”, znaczniki
        # czasu). Podpowiedzi pierwszego dostawcy, który coś zwrócił.
        self.tooltip_providers: list[Callable[[int], str | None]] = []
        self.context_menu_extenders: list[Callable[[QMenu, int], None]] = []
        # Punktowe znaczniki rysowane nad tekstem (ręczne znaczniki czasu).
        self._point_markers = PointMarkers(self.viewport(), self.cursorRect)
        # Autouzupełnianie: obsługa klawisza przed edytorem (True = obsłużony)
        # i powiadomienie po wpisaniu znaku.
        self.key_filter: Callable[[QKeyEvent], bool] | None = None
        self.after_key: Callable[[QKeyEvent], None] | None = None
        self._speaker_gutter = SpeakerGutter(self, self._on_speaker_label_clicked)
        self.verticalScrollBar().valueChanged.connect(self._speaker_gutter.update)
        self.document().documentLayout().documentSizeChanged.connect(
            self._speaker_gutter.update
        )
        self.apply_settings(EditorSettings())
        self.document().setDocumentMargin(16)

    def apply_settings(self, settings: EditorSettings) -> None:
        """Ustawia czcionkę tekstu; puste pole = dołączona Charis SIL.

        Czcionka należy do widoku, nie do dokumentu: nie zmienia tekstu ani
        historii cofania (eksport używa tego samego ustawienia). Powiększenie
        (``zoom_pct``) mnoży rozmiar czcionki - indeks górny, podkreślenia
        i etykiety mówców skalują się razem z nią.
        """
        font = QFont(self._base_font)
        family = text_font_family(settings.font_family)
        if family:
            font.setFamily(family)
        if settings.font_size_pt:
            size = float(settings.font_size_pt)
        else:
            size = self._base_font.pointSizeF() * EDITOR_FONT_SCALE
        font.setPointSizeF(size * settings.zoom_pct / 100)
        self.setFont(font)
        self.refresh_speakers()

    def text_position_at(self, viewport_point: QPoint) -> int:
        """Pozycja tekstu (punkty kodowe) pod punktem widoku."""
        cursor = self.cursorForPosition(viewport_point)
        return self.position_map().to_py(cursor.position())

    def viewportEvent(self, event: QEvent) -> bool:
        if (
            event.type() == QEvent.Type.ToolTip
            and isinstance(event, QHelpEvent)
            and self.tooltip_providers
        ):
            position = self.text_position_at(event.pos())
            text = next(
                (
                    tip
                    for provider in self.tooltip_providers
                    if (tip := provider(position))
                ),
                None,
            )
            if text:
                QToolTip.showText(event.globalPos(), text, self.viewport())
            else:
                QToolTip.hideText()
                event.ignore()
            return True
        return super().viewportEvent(event)

    def keyPressEvent(self, event: QKeyEvent) -> None:
        if self.key_filter is not None and self.key_filter(event):
            return
        super().keyPressEvent(event)
        if self.after_key is not None:
            self.after_key(event)

    def wheelEvent(self, event: QWheelEvent) -> None:
        """Ctrl + kółko zmienia zapamiętywane powiększenie, a nie samą czcionkę."""
        if event.modifiers() & Qt.KeyboardModifier.ControlModifier:
            delta = event.angleDelta().y()
            if delta:
                self.zoom_requested.emit(1 if delta > 0 else -1)
            event.accept()
            return
        super().wheelEvent(event)

    def contextMenuEvent(self, event: QContextMenuEvent) -> None:
        menu = self.createStandardContextMenu(event.pos())
        position = self.text_position_at(event.pos())
        for extend in self.context_menu_extenders:
            extend(menu, position)
        menu.exec(event.globalPos())
        menu.deleteLater()

    def mousePressEvent(self, event: QMouseEvent) -> None:
        super().mousePressEvent(event)
        if (
            event.button() == Qt.MouseButton.LeftButton
            and event.modifiers() & Qt.KeyboardModifier.ControlModifier
        ):
            self.ctrl_clicked.emit(self.text_position_at(event.position().toPoint()))

    def set_point_markers(self, cursors: list[QTextCursor], color: QColor) -> None:
        """Znaczniki punktowe (kursory bez zaznaczenia) rysowane w tekście.

        Jak podświetlenia należą do widoku: nie są tekstem ani formatem.
        """
        self._point_markers.set(cursors, color)

    def resizeEvent(self, event: QResizeEvent) -> None:
        super().resizeEvent(event)
        self._speaker_gutter.update_geometry()

    def paintEvent(self, event: QPaintEvent) -> None:
        super().paintEvent(event)
        self._speaker_gutter.update()
        self._point_markers.paint(event.rect())

    def visible_range(self, positions: PositionMap | None = None) -> tuple[int, int]:
        """Zakres tekstu (pozycje Pythona) widoczny w oknie edytora."""
        if positions is None:
            positions = self.position_map()
        # Punkty w marginesie dokumentu dają przypadkowe pozycje - próbkujemy
        # wewnątrz obszaru tekstu.
        inset = int(self.document().documentMargin()) + 1
        area = self.viewport().rect().adjusted(inset, inset, -inset, -inset)
        top = self.cursorForPosition(area.topLeft())
        top.movePosition(QTextCursor.MoveOperation.StartOfLine)
        bottom = self.cursorForPosition(area.bottomRight() + QPoint(1, 1))
        # Koniec ostatniego widocznego wiersza (kursor trafia w jego środek).
        bottom.movePosition(QTextCursor.MoveOperation.EndOfLine)
        first, last = sorted((top.position(), bottom.position()))
        return positions.to_py(first), positions.to_py(last) + 1

    def scroll_to_cursor(self, cursor: QTextCursor) -> None:
        """Przewija widok do początku zakresu bez przesuwania kursora tekstu."""
        start = QTextCursor(cursor)
        start.setPosition(cursor.selectionStart())
        rect = self.cursorRect(start)
        viewport = self.viewport().rect()
        if viewport.top() <= rect.top() and rect.bottom() <= viewport.bottom():
            return
        bar = self.verticalScrollBar()
        bar.setValue(bar.value() + rect.top() - viewport.height() // 3)

    def plain_text(self) -> str:
        """Tekst edytora bez normalizacji (NBSP zostaje, ACC-01).

        ``toPlainText()`` zamienia niełamliwą spację na zwykłą, dlatego tekst
        dla modelu, walidacji i wyszukiwania pochodzi stąd.
        """
        return content.plain_text(self.document())

    def position_map(self) -> PositionMap:
        """Przeliczenie pozycji dla bieżącego tekstu edytora."""
        return PositionMap(self.plain_text())

    def toggle_superscript(self) -> None:
        """Przełącza indeks górny na zaznaczeniu (lub w punkcie kursora)."""
        cursor = self.textCursor()
        if not cursor.hasSelection():
            return
        superscript = content.is_superscript(cursor.charFormat())
        cursor.mergeCharFormat(content.alignment_format(not superscript))

    def insert_marker(self, text: str) -> None:
        """Wstawia marker przy zaznaczeniu (bez usuwania go) albo w miejscu kursora.

        Bez zaznaczenia kursor dopisku ``[...]`` ląduje między nawiasami.
        """
        cursor = self.textCursor()
        if not mark_selection(cursor, text):
            cursor.insertText(text)
            if text == ASIDE_TEXT:
                cursor.setPosition(cursor.position() - 2)
        self.setTextCursor(cursor)

    def insert_formatted(
        self,
        text: str,
        superscript_ranges: tuple[tuple[int, int], ...] = (),
        replace_before: int = 0,
    ) -> None:
        """Wstawia tekst z indeksem górnym jednym krokiem cofania (wstawki).

        Zastępuje zaznaczenie albo - gdy ``replace_before`` > 0 - tyle
        punktów kodowych przed kursorem (dopełnienie autouzupełniania).
        """
        cursor = self.textCursor()
        cursor.beginEditBlock()
        if replace_before and not cursor.hasSelection():
            positions = self.position_map()
            end = positions.to_py(cursor.position())
            start = max(end - replace_before, 0)
            cursor.setPosition(positions.to_qt(start))
            cursor.setPosition(positions.to_qt(end), QTextCursor.MoveMode.KeepAnchor)
        content.replace_tracked(self.document(), cursor, text, superscript_ranges)
        cursor.endEditBlock()
        cursor.clearSelection()
        self.setTextCursor(cursor)

    def insert_draft(
        self,
        text: str,
        append: bool,
        line_speakers: Sequence[str | None] = (),
    ) -> int:
        """Wstawia szkic ASR jako jeden krok cofania (REQ-14).

        ``append=False`` zastępuje całą treść, ``append=True`` dopisuje szkic
        w nowym akapicie na końcu. Szkic dostaje zwykły format znaków, nawet
        gdy tekst kończy się indeksem górnym. ``line_speakers`` to mówcy
        kolejnych wersów szkicu (podział na mówców). Zwraca pozycję początku
        szkicu (w punktach kodowych).
        """
        cursor = QTextCursor(self.document())
        cursor.beginEditBlock()
        if append:
            cursor.movePosition(QTextCursor.MoveOperation.End)
            if not self.document().isEmpty():
                # Nowy akapit bez mówcy poprzedniego.
                cursor.insertBlock(QTextBlockFormat())
        else:
            cursor.select(QTextCursor.SelectionType.Document)
            cursor.removeSelectedText()
            cursor.setBlockFormat(QTextBlockFormat())
        start = cursor.position()
        cursor.insertText(text, QTextCharFormat())
        content.set_line_speakers(self.document(), start, line_speakers)
        cursor.endEditBlock()
        cursor.setPosition(start)
        self.setTextCursor(cursor)
        if line_speakers:
            self.refresh_speakers()
        return self.position_map().to_py(start)

    def load_content(
        self,
        text: str,
        superscript_ranges: Iterable[tuple[int, int]],
        paragraph_speakers: dict[int, str] | None = None,
    ) -> None:
        """Wczytuje tekst z indeksem górnym i mówcami (projekt, import DOCX).

        Wczytanie zaczyna nową historię cofania - stan sprzed otwarcia
        należy do innego dokumentu.
        """
        self.setPlainText(text)
        # ``setPlainText`` tworzy blok z każdej linii: indeks bloku = akapit.
        for index, key in (paragraph_speakers or {}).items():
            block = self.document().findBlockByNumber(index)
            if block.isValid():
                content.set_block_speaker(block, key)
        content.apply_superscript(
            self.document(), superscript_ranges, PositionMap(text)
        )
        self.document().clearUndoRedoStacks()
        cursor = self.textCursor()
        cursor.movePosition(QTextCursor.MoveOperation.Start)
        self.setTextCursor(cursor)
        self.refresh_speakers()

    # --- mówcy akapitów (faza 12) -----------------------------------------

    def set_paragraph_speaker(
        self, key: str | None, blocks: list[QTextBlock] | None = None
    ) -> None:
        """Przypisuje mówcę akapitom zaznaczenia jednym krokiem cofania.

        Gdy wszystkie akapity mają już tego mówcę, przypisanie jest zdejmowane
        (przełącznik). ``key=None`` usuwa mówcę.
        """
        if blocks is None:
            blocks = content.selected_blocks(self.document(), self.textCursor())
        if not blocks:
            return
        if key is not None and all(block_speaker(b) == key for b in blocks):
            key = None
        content.set_speakers_in_one_step(
            self.document(), ((block, key) for block in blocks)
        )
        self.refresh_speakers()

    def assign_paragraph_speakers(
        self, start: int, keys: Sequence[str | None], text: str | None = None
    ) -> None:
        """Ustawia mówców kolejnych akapitów od akapitu zawierającego ``start``.

        Bez przełączania (jak w :meth:`set_paragraph_speaker`): ``keys[i]`` to
        mówca i-tego akapitu, None usuwa przypisanie. Wołane wewnątrz bloku
        edycji, więc nie tworzy osobnego kroku cofania.
        """
        if text is None:
            text = self.plain_text()
        content.assign_paragraph_speakers(self.document(), text, start, keys)
        self.refresh_speakers()

    def remap_speakers(self, mapping: dict[str, str | None]) -> None:
        """Zmienia klucze mówców w akapitach (None usuwa przypisanie)."""
        changes = [
            (block, mapping[key])
            for block in content.document_blocks(self.document())
            if (key := block_speaker(block)) is not None and key in mapping
        ]
        if not changes:
            return
        content.set_speakers_in_one_step(self.document(), changes)
        self.refresh_speakers()

    def paragraph_speakers(self, text: str | None = None) -> dict[int, str]:
        """Indeks akapitu (w ``plain_text``) → klucz mówcy."""
        return content.paragraph_speakers(self.document(), text)

    def speaker_at(self, position: int) -> str | None:
        """Mówca akapitu zawierającego pozycję (punkty kodowe)."""
        qt_position = self.position_map().to_qt(position)
        return block_speaker(self.document().findBlock(qt_position))

    def refresh_speakers(self) -> None:
        """Dopasowuje kolumnę etykiet do mówców obecnych w tekście."""
        self._speaker_gutter.set_keys(content.speaker_keys(self.document()))
        self._speaker_gutter.update()

    @property
    def speaker_gutter(self) -> SpeakerGutter:
        return self._speaker_gutter

    def _on_speaker_label_clicked(self, block: QTextBlock, global_pos: QPoint) -> None:
        cursor = QTextCursor(block)
        self.setTextCursor(cursor)
        self.speaker_label_clicked.emit(
            self.position_map().to_py(block.position()), global_pos
        )

    def track_range(
        self, start: int, end: int, positions: PositionMap | None = None
    ) -> QTextCursor:
        """Zwraca kursor obejmujący zakres i przesuwający się razem z edycją.

        ``start`` i ``end`` to pozycje Pythona w tekście edytora. Przy wielu
        wywołaniach na niezmienionym tekście warto przekazać jedną mapę
        ``positions`` (:meth:`position_map`).
        """
        if positions is None:
            positions = self.position_map()
        return content.qt_cursor(
            self.document(), positions.to_qt(start), positions.to_qt(end)
        )

    def selection_range(
        self, cursor: QTextCursor, positions: PositionMap | None = None
    ) -> tuple[int, int]:
        """Zaznaczenie kursora jako zakres pozycji Pythona."""
        if positions is None:
            positions = self.position_map()
        return (
            positions.to_py(cursor.selectionStart()),
            positions.to_py(cursor.selectionEnd()),
        )

    def apply_tracked_replacements(
        self,
        replacements: list[tuple[QTextCursor, str, tuple[tuple[int, int], ...]]],
    ) -> None:
        """Stosuje zamiany na śledzonych zakresach jednym krokiem cofania.

        Zakresy ``superscript_ranges`` (względem początku zamiany) otrzymują
        format indeksu górnego, a standardowe cofanie (NFR-04) przywraca stan
        sprzed zastosowania (ACC-12, ACC-15). Po zamianie każdy kursor obejmuje
        wstawiony tekst, więc nadaje się do podświetlenia i nawigacji podczas
        przeglądu (REQ-16).
        """
        if not replacements:
            return
        block_cursor = QTextCursor(self.document())
        block_cursor.beginEditBlock()
        for cursor, replacement, superscript_ranges in replacements:
            content.replace_tracked(
                self.document(), cursor, replacement, superscript_ranges
            )
        block_cursor.endEditBlock()

    def set_review_highlights(self, cursors: list[QTextCursor]) -> None:
        """Podświetla zakresy do przeglądu (REQ-16).

        ``ExtraSelections`` należą do widoku, nie do dokumentu: nie są
        formatem znaków, nie trafiają do ``Document`` ani do eksportu DOCX.
        """
        self.set_highlight_layer(
            REVIEW_LAYER, [highlight(cursor, REVIEW_HIGHLIGHT) for cursor in cursors]
        )

    def clear_review_highlights(self) -> None:
        self.set_highlight_layer(REVIEW_LAYER, [])

    def set_highlight_layer(
        self, name: str, selections: list[QTextEdit.ExtraSelection]
    ) -> None:
        """Zastępuje podświetlenia jednej warstwy, zachowując pozostałe."""
        self._layers.set(name, selections)
        self.setExtraSelections(self._layers.ordered())

    def highlight_layer(self, name: str) -> list[QTextEdit.ExtraSelection]:
        """Bieżące podświetlenia jednej warstwy."""
        return self._layers.get(name)

    def sync_to_document(self, doc: Document) -> bool:
        """Przepisuje tekst, indeks górny i mówców akapitów z edytora do dokumentu.

        Zwraca True, gdy dokument się zmienił (rewizja rośnie tylko wtedy).
        """
        text = self.plain_text()
        ranges = content.collect_superscript_ranges(self.document(), PositionMap(text))
        return doc.replace_all(text, ranges, self.paragraph_speakers(text))
