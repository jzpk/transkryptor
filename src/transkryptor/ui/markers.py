"""Definicje markerów notacji i skrótów klawiaturowych edytora.

Jedno źródło prawdy dla przycisków paska narzędzi, skrótów oraz testów UI.
Teksty wstawiane do dokumentu pochodzą z zasad transkrypcji.
"""

from __future__ import annotations

from dataclasses import dataclass

from PySide6.QtGui import QKeySequence, QTextCursor

from transkryptor.i18n import tr
from transkryptor.notation.ellipsis import EllipsisStyle, pause_text


@dataclass(frozen=True)
class MarkerAction:
    """Akcja edytora: wstawienie markera lub przełączenie formatowania."""

    key: str
    label_key: str
    inserted_text: str
    shortcut: str

    @property
    def label(self) -> str:
        return tr(self.label_key)


SUPERSCRIPT_SHORTCUT = "Ctrl+Shift+Up"

# Pauza w zapisie trzech kropek; tekst wstawiany przez narzędzie zależy od
# ustawienia stylu wielokropka - zob. ``marker_text``.
PAUSE_TEXT = pause_text(EllipsisStyle.ASCII)
ODDITY_TEXT = "(!)"
DOUBT_TEXT = "(?)"
OMITTED_TEXT = "[…?]"
ASIDE_TEXT = "[...]"  # stała postać, niezależna od stylu wielokropka

MARKERS: tuple[MarkerAction, ...] = (
    MarkerAction(
        key="pause",
        label_key="marker.pause",
        inserted_text=PAUSE_TEXT,
        shortcut="Ctrl+.",
    ),
    MarkerAction(
        key="oddity",
        label_key="marker.oddity",
        inserted_text=ODDITY_TEXT,
        shortcut="Ctrl+1",
    ),
    MarkerAction(
        key="doubt",
        label_key="marker.doubt",
        inserted_text=DOUBT_TEXT,
        shortcut="Ctrl+2",
    ),
    MarkerAction(
        key="omitted",
        label_key="marker.omitted",
        inserted_text=OMITTED_TEXT,
        shortcut="Ctrl+3",
    ),
    MarkerAction(
        key="aside",
        label_key="marker.aside",
        inserted_text=ASIDE_TEXT,
        shortcut="Ctrl+[",
    ),
)


MARKERS_BY_KEY: dict[str, MarkerAction] = {marker.key: marker for marker in MARKERS}


def marker_text(key: str, style: EllipsisStyle) -> str:
    """Tekst wstawiany przez marker przy danym stylu wielokropka (ACC-03)."""
    if key == "pause":
        return pause_text(style)
    return MARKERS_BY_KEY[key].inserted_text


def key_sequence(shortcut: str) -> QKeySequence:
    """Zwraca QKeySequence dla skrótu z definicji markera."""
    return QKeySequence(shortcut)


def mark_selection(cursor: QTextCursor, text: str) -> bool:
    """Wstawia marker przy zaznaczeniu, nie usuwając zaznaczonego tekstu (#95).

    Dopisek ``[...]`` obejmuje zaznaczenie nawiasami, pozostałe markery
    trafiają tuż za nie. Kursor ląduje za wstawionym tekstem, a całość to
    jeden krok cofania. Zwraca ``False``, gdy nie ma zaznaczenia.
    """
    if not cursor.hasSelection():
        return False
    before, after = ("[", "]") if text == ASIDE_TEXT else ("", text)
    start, end = cursor.selectionStart(), cursor.selectionEnd()
    cursor.beginEditBlock()
    cursor.setPosition(end)
    cursor.insertText(after)
    cursor.setPosition(start)
    cursor.insertText(before)
    cursor.endEditBlock()
    # Markery mają znaki tylko z BMP, więc długość w UTF-16 = len().
    cursor.setPosition(end + len(before) + len(after))
    return True
