"""Pomocnicze funkcje składania kart i nagłówków okna głównego."""

from __future__ import annotations

from collections.abc import Iterable

from PySide6.QtCore import QDate, Qt
from PySide6.QtWidgets import (
    QDateEdit,
    QDockWidget,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from transkryptor.document.words import count_words
from transkryptor.i18n import tr, tr_plural
from transkryptor.ui.theme import set_props
from transkryptor.ui.wrap_row import WrapRow

# Najmniejsza szerokość pola autora - dłuższy opis podpowiedzi się ucina.
AUTHOR_MIN_WIDTH = 160


def card(
    header: QHBoxLayout,
    *widgets: QWidget,
    stretch_first: bool = False,
    stretch_index: int | None = None,
) -> QFrame:
    """Karta z nagłówkiem i widżetami pod nim (jeden może się rozciągać)."""
    if stretch_first:
        stretch_index = 0
    frame = QFrame()
    set_props(frame, card=True)
    layout = QVBoxLayout(frame)
    layout.setContentsMargins(0, 0, 0, 0)
    layout.setSpacing(0)
    layout.addLayout(header)
    for index, widget in enumerate(widgets):
        layout.addWidget(widget, stretch=1 if index == stretch_index else 0)
    return frame


def header_row(
    margins: tuple[int, int, int, int], *items: QWidget | int | None
) -> QHBoxLayout:
    """Wiersz nagłówka karty: widżety, ``None`` = rozciągnięcie, liczba = odstęp."""
    row = QHBoxLayout()
    row.setContentsMargins(*margins)
    row.setSpacing(8)
    for item in items:
        if item is None:
            row.addStretch(1)
        elif isinstance(item, int):
            row.addSpacing(item)
        else:
            row.addWidget(item)
    return row


def editor_header(
    word_count: QLabel, author: QLineEdit, date: QDateEdit
) -> QHBoxLayout:
    """Nagłówek karty edytora; w wąskim oknie autor i data pod tytułem (#99)."""
    title = header_row(
        (0, 0, 0, 0), label(tr("main.transcription"), "section"), word_count, None
    )
    fields = header_row(
        (0, 0, 0, 0),
        buddy_caption(tr("main.author"), author),
        author,
        8,
        buddy_caption(tr("main.date"), date),
        date,
    )
    row = QHBoxLayout()
    row.setContentsMargins(16, 10, 12, 10)
    row.addWidget(WrapRow(title, fields))
    return row


def label(text: str, role: str) -> QLabel:
    widget = QLabel(text)
    set_props(widget, role=role)
    return widget


def muted_label(text: str = "") -> QLabel:
    """Zawijany napis pomocniczy (wyciszony kolor)."""
    widget = label(text, "muted")
    widget.setWordWrap(True)
    return widget


def shrinkable(widget: QLabel) -> QLabel:
    """Napis, który w wąskim oknie ucina się zamiast poszerzać okno."""
    policy = widget.sizePolicy()
    policy.setHorizontalPolicy(QSizePolicy.Policy.Ignored)
    widget.setSizePolicy(policy)
    return widget


def buddy_caption(text: str, buddy: QWidget) -> QLabel:
    caption = label(text, "caption")
    caption.setBuddy(buddy)
    if not buddy.accessibleName():
        buddy.setAccessibleName(text)
    return caption


def author_field() -> QLineEdit:
    field = QLineEdit()
    field.setPlaceholderText(tr("main.author.placeholder"))
    field.setClearButtonEnabled(True)
    field.setMinimumWidth(AUTHOR_MIN_WIDTH)
    return field


def date_field() -> QDateEdit:
    field = QDateEdit(QDate.currentDate())
    field.setCalendarPopup(True)
    field.setDisplayFormat("dd.MM.yyyy")
    field.setSpecialValueText(" ")
    return field


def side_dock(
    window: QMainWindow, title: str, name: str, widget: QWidget
) -> QDockWidget:
    """Dok po prawej stronie okna (przenośny, odczepialny, zamykany)."""
    dock = QDockWidget(title, window)
    dock.setObjectName(name)
    dock.setWidget(widget)
    dock.setFeatures(
        QDockWidget.DockWidgetFeature.DockWidgetMovable
        | QDockWidget.DockWidgetFeature.DockWidgetFloatable
        | QDockWidget.DockWidgetFeature.DockWidgetClosable
    )
    window.addDockWidget(Qt.DockWidgetArea.RightDockWidgetArea, dock)
    window.resizeDocks([dock], [420], Qt.Orientation.Horizontal)
    return dock


def words_label(count: int) -> str:
    """Odmiana „słowo” po liczebniku (1 słowo, 2 słowa, 5 słów)."""
    return tr_plural("main.words", count)


def word_count_text(text: str, informant: Iterable[tuple[int, int]] | None) -> str:
    """Licznik słów w nagłówku edytora; z mówcami - też słowa informatorów."""
    words = count_words(text)
    label = f"{words} {words_label(words)}"
    if informant is None:
        return label
    informant_words = sum(count_words(text[start:end]) for start, end in informant)
    return tr("main.words_informant", words=label, informant=informant_words)
