"""Operacje na ``QTextDocument`` edytora: indeks górny, mówcy akapitów, zamiany.

Funkcje nie znają widżetu edytora - działają na dokumencie Qt i przeliczają
pozycje Pythona (punkty kodowe) na pozycje Qt (UTF-16) przez ``PositionMap``.
``TranscriptionEditor`` składa z nich swoje publiczne API.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence

from PySide6.QtGui import QTextBlock, QTextCharFormat, QTextCursor, QTextDocument

from transkryptor.ui.positions import PositionMap, utf16_len
from transkryptor.ui.speaker_gutter import SPEAKER_PROPERTY, block_speaker

# ``toRawText`` zachowuje znaki specjalne Qt; separatory akapitów, wierszy
# i ramek zamieniamy 1:1 na ``\n`` (jak ``toPlainText``), ale NBSP zostaje.
_RAW_SEPARATORS = str.maketrans(
    {"\u2029": "\n", "\u2028": "\n", "\ufdd0": "\n", "\ufdd1": "\n"}
)
_SUPER = QTextCharFormat.VerticalAlignment.AlignSuperScript
_NORMAL = QTextCharFormat.VerticalAlignment.AlignNormal


def plain_text(document: QTextDocument) -> str:
    """Tekst dokumentu bez normalizacji (NBSP zostaje, ACC-01)."""
    return document.toRawText().translate(_RAW_SEPARATORS)


def alignment_format(superscript: bool) -> QTextCharFormat:
    """Format znaków ustawiający (albo zdejmujący) indeks górny."""
    char_format = QTextCharFormat()
    char_format.setVerticalAlignment(_SUPER if superscript else _NORMAL)
    return char_format


def is_superscript(char_format: QTextCharFormat) -> bool:
    return char_format.verticalAlignment() == _SUPER


def qt_cursor(document: QTextDocument, start: int, end: int) -> QTextCursor:
    """Kursor obejmujący zakres pozycji Qt."""
    cursor = QTextCursor(document)
    cursor.setPosition(start)
    cursor.setPosition(end, QTextCursor.MoveMode.KeepAnchor)
    return cursor


def apply_superscript(
    document: QTextDocument,
    ranges: Iterable[tuple[int, int]],
    positions: PositionMap,
) -> None:
    """Nadaje indeks górny zakresom pozycji Pythona."""
    superscript = alignment_format(True)
    for start, end in ranges:
        qt_cursor(
            document, positions.to_qt(start), positions.to_qt(end)
        ).mergeCharFormat(superscript)


def replace_tracked(
    document: QTextDocument,
    cursor: QTextCursor,
    replacement: str,
    superscript_ranges: tuple[tuple[int, int], ...],
) -> None:
    """Zastępuje zaznaczenie kursora i zaznacza nim wstawiony tekst.

    Zakresy ``superscript_ranges`` są względne w punktach kodowych
    zamiennika.
    """
    start = cursor.selectionStart()
    # Zamiennik nie dziedziczy indeksu górnego po sąsiednim znaku - format
    # nadają wyłącznie ``superscript_ranges``.
    plain_format = cursor.charFormat()
    plain_format.setVerticalAlignment(_NORMAL)
    cursor.insertText(replacement, plain_format)
    positions = PositionMap(replacement)
    superscript = alignment_format(True)
    for rel_start, rel_end in superscript_ranges:
        qt_cursor(
            document,
            start + positions.to_qt(rel_start),
            start + positions.to_qt(rel_end),
        ).mergeCharFormat(superscript)
    cursor.setPosition(start)
    cursor.setPosition(start + utf16_len(replacement), QTextCursor.MoveMode.KeepAnchor)


def collect_superscript_ranges(
    document: QTextDocument, positions: PositionMap
) -> list[tuple[int, int]]:
    """Skanuje dokument i zbiera półotwarte zakresy indeksu górnego.

    Zwraca pozycje Pythona; sąsiednie fragmenty scala ``Document``.
    """
    ranges: list[tuple[int, int]] = []
    for block in document_blocks(document):
        iterator = block.begin()
        while not iterator.atEnd():
            fragment = iterator.fragment()
            if fragment.isValid() and is_superscript(fragment.charFormat()):
                start = fragment.position()
                ranges.append(
                    (
                        positions.to_py(start),
                        positions.to_py(start + fragment.length()),
                    )
                )
            iterator += 1
    ranges.sort()
    return ranges


# --- mówcy akapitów ---------------------------------------------------------


def document_blocks(document: QTextDocument) -> list[QTextBlock]:
    blocks: list[QTextBlock] = []
    block = document.begin()
    while block.isValid():
        blocks.append(block)
        block = block.next()
    return blocks


def set_block_speaker(block: QTextBlock, key: str | None) -> None:
    """Ustawia albo usuwa mówcę bloku (edycja dokumentu, z historią cofania)."""
    block_format = block.blockFormat()
    if key is None:
        block_format.clearProperty(SPEAKER_PROPERTY)
    else:
        block_format.setProperty(SPEAKER_PROPERTY, key)
    QTextCursor(block).setBlockFormat(block_format)


def set_line_speakers(
    document: QTextDocument, start: int, keys: Sequence[str | None]
) -> None:
    """Mówcy kolejnych bloków od bloku z pozycją Qt ``start`` (None - pomiń)."""
    block = document.findBlock(start)
    for key in keys:
        if not block.isValid():
            break
        if key is not None:
            set_block_speaker(block, key)
        block = block.next()


def selected_blocks(document: QTextDocument, cursor: QTextCursor) -> list[QTextBlock]:
    """Akapity objęte zaznaczeniem kursora (albo akapit kursora)."""
    block = document.findBlock(cursor.selectionStart())
    last = document.findBlock(cursor.selectionEnd())
    blocks = [block]
    while block != last and block.isValid():
        block = block.next()
        blocks.append(block)
    return [b for b in blocks if b.isValid()]


def set_speakers_in_one_step(
    document: QTextDocument, changes: Iterable[tuple[QTextBlock, str | None]]
) -> None:
    """Ustawia mówców bloków jednym krokiem cofania."""
    edit = QTextCursor(document)
    edit.beginEditBlock()
    for block, key in changes:
        set_block_speaker(block, key)
    edit.endEditBlock()


def assign_paragraph_speakers(
    document: QTextDocument, text: str, start: int, keys: Sequence[str | None]
) -> None:
    """Mówcy kolejnych akapitów ``text`` od akapitu zawierającego ``start``."""
    positions = PositionMap(text)
    paragraph_start = text.rfind("\n", 0, start) + 1
    for key in keys:
        block = document.findBlock(positions.to_qt(paragraph_start))
        if block.isValid() and block_speaker(block) != key:
            set_block_speaker(block, key)
        next_start = text.find("\n", paragraph_start)
        if next_start < 0:
            break
        paragraph_start = next_start + 1


def paragraph_speakers(
    document: QTextDocument, text: str | None = None
) -> dict[int, str]:
    """Indeks akapitu (w ``text``, domyślnie :func:`plain_text`) → klucz mówcy.

    Akapity tekstu rozdziela ``\\n``; blok Qt może zawierać łamanie wiersza
    (``Shift+Enter``), więc indeks liczy się po znakach nowej linii.
    """
    assigned = [
        (block.position(), key)
        for block in document_blocks(document)
        if (key := block_speaker(block)) is not None
    ]
    if not assigned:
        return {}
    if text is None:
        text = plain_text(document)
    positions = PositionMap(text)
    return {
        text.count("\n", 0, positions.to_py(position)): key
        for position, key in assigned
    }


def speaker_keys(document: QTextDocument) -> list[str]:
    """Klucze mówców obecnych w dokumencie, posortowane."""
    return sorted(
        {key for block in document_blocks(document) if (key := block_speaker(block))}
    )
