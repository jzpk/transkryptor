"""Wiersze i napisy, które w wąskim oknie nie wymuszają jego szerokości (#99).

``WrapRow`` przenosi dalszą część wiersza do drugiej linii, gdy obie części
nie mieszczą się obok siebie, ``ElidedLabel`` skraca napis wielokropkiem,
a ``CompactToolButton`` zostawia samą ikonę.
Bez nich najmniejsza szerokość okna była sumą szerokości wszystkich
przycisków w wierszu, a wymuszone węższe okno nakładało kontrolki na siebie.
"""

from __future__ import annotations

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QResizeEvent
from PySide6.QtWidgets import (
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QSizePolicy,
    QToolButton,
    QWidget,
)

# Najkrótszy fragment skracanego napisu (w znakach „x”) przed wielokropkiem.
ELIDED_MIN_CHARS = 6


class WrapRow(QWidget):
    """Część główna i dalsza: obok siebie, a gdy brakuje miejsca - pod sobą.

    Najmniejsza szerokość to szersza z części, nie ich suma. Część główna
    może się rozciągać (np. suwak pozycji), dalsza ma naturalną szerokość.
    """

    def __init__(self, main: QHBoxLayout, extra: QHBoxLayout, spacing: int = 8) -> None:
        super().__init__()
        self._main = _holder(main)
        self._extra = _holder(extra)
        self._grid = QGridLayout(self)
        self._grid.setContentsMargins(0, 0, 0, 0)
        self._grid.setHorizontalSpacing(spacing)
        self._grid.setVerticalSpacing(spacing)
        self._grid.addWidget(self._main, 0, 0)
        self._grid.setColumnStretch(0, 1)
        self._wide: bool | None = None
        self._arrange(wide=True)

    @property
    def wrapped(self) -> bool:
        """Czy dalsza część jest teraz w drugiej linii."""
        return self._wide is False

    def minimumSizeHint(self) -> QSize:  # API Qt
        main = self._main.minimumSizeHint()
        extra = self._extra.minimumSizeHint()
        height = super().minimumSizeHint().height()
        return QSize(max(main.width(), extra.width()), height)

    def sizeHint(self) -> QSize:  # API Qt
        # Szerokość jednej linii także po zawinięciu - inaczej rodzic nie
        # oddałby miejsca na powrót do jednej linii.
        return QSize(self._wide_width(), super().sizeHint().height())

    def resizeEvent(self, event: QResizeEvent) -> None:  # API Qt
        self._arrange(wide=event.size().width() >= self._wide_width())
        super().resizeEvent(event)

    def _wide_width(self) -> int:
        return (
            self._main.sizeHint().width()
            + self._grid.horizontalSpacing()
            + self._extra.sizeHint().width()
        )

    def _arrange(self, wide: bool) -> None:
        if wide == self._wide:
            return
        self._wide = wide
        self._grid.removeWidget(self._extra)
        if wide:
            self._grid.addWidget(self._extra, 0, 1)
        else:
            self._grid.addWidget(self._extra, 1, 0, Qt.AlignmentFlag.AlignLeft)


def _holder(layout: QHBoxLayout) -> QWidget:
    widget = QWidget()
    layout.setContentsMargins(0, 0, 0, 0)
    widget.setLayout(layout)
    return widget


class ElidedLabel(QLabel):
    """Jednowierszowy napis skracany wielokropkiem; pełny tekst w podpowiedzi."""

    def __init__(self, text: str = "") -> None:
        super().__init__()
        self._full_text = ""
        self.setText(text)

    def text(self) -> str:  # API Qt
        return self._full_text

    def setText(self, text: str) -> None:  # API Qt
        self._full_text = text
        self._elide()
        self.updateGeometry()

    def sizeHint(self) -> QSize:  # API Qt
        hint = super().sizeHint()
        metrics = self.fontMetrics()
        extra = metrics.horizontalAdvance(self._full_text) - metrics.horizontalAdvance(
            super().text()
        )
        return QSize(hint.width() + extra, hint.height())

    def minimumSizeHint(self) -> QSize:  # API Qt
        hint = super().minimumSizeHint()
        shortest = self.fontMetrics().horizontalAdvance("x" * ELIDED_MIN_CHARS)
        width = min(
            self.sizeHint().width(), hint.width() - self._text_width() + shortest
        )
        return QSize(max(width, 0), hint.height())

    def resizeEvent(self, event: QResizeEvent) -> None:  # API Qt
        super().resizeEvent(event)
        self._elide()

    def _text_width(self) -> int:
        return self.fontMetrics().horizontalAdvance(super().text())

    def _elide(self) -> None:
        available = self.contentsRect().width()
        shown = self.fontMetrics().elidedText(
            self._full_text, Qt.TextElideMode.ElideRight, max(available, 0)
        )
        if not self.isVisible() or available <= 0:
            shown = self._full_text
        super().setText(shown)
        self.setToolTip(self._full_text if shown != self._full_text else "")


class CompactToolButton(QToolButton):
    """Przycisk z ikoną i tekstem obok, który w ciasnym miejscu zostawia ikonę.

    Podpowiedź i nazwa dostępna (pełny tekst) zostają, więc przycisk nadal
    jest opisany. Szerokości są liczone na bieżąco, tak jak liczy je Qt
    dla ``ToolButtonTextBesideIcon`` (ikona + 4 px + tekst).
    """

    def __init__(self) -> None:
        super().__init__()
        self._full_text = ""
        # Domyślnie QToolButton ma stały rozmiar - nie zszedłby do samej ikony.
        self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)

    def text(self) -> str:  # API Qt
        return self._full_text

    def setText(self, text: str) -> None:  # API Qt
        self._full_text = text
        self.setAccessibleName(text)
        super().setText(text)
        self._fit(self.width() if self.isVisible() else self.sizeHint().width())
        self.updateGeometry()

    def sizeHint(self) -> QSize:  # API Qt
        hint = super().sizeHint()
        width = self._icon_only_width(hint) + self._text_width(self._full_text)
        return QSize(width, hint.height())

    def minimumSizeHint(self) -> QSize:  # API Qt
        hint = super().sizeHint()
        return QSize(self._icon_only_width(hint), super().minimumSizeHint().height())

    def resizeEvent(self, event: QResizeEvent) -> None:  # API Qt
        super().resizeEvent(event)
        self._fit(event.size().width())

    def _icon_only_width(self, hint: QSize) -> int:
        return hint.width() - self._text_width(super().text())

    def _text_width(self, text: str) -> int:
        if not text or self.toolButtonStyle() == Qt.ToolButtonStyle.ToolButtonIconOnly:
            return 0
        size = self.fontMetrics().size(Qt.TextFlag.TextShowMnemonic, text)
        return size.width() + 4

    def _fit(self, width: int) -> None:
        shown = self._full_text if width >= self.sizeHint().width() else ""
        if super().text() != shown:
            super().setText(shown)
