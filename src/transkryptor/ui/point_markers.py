"""Punktowe znaczniki rysowane nad tekstem edytora (ręczne znaczniki czasu).

Jak podświetlenia należą do widoku: nie są tekstem ani formatem dokumentu.
"""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtCore import QPointF, QRect, Qt
from PySide6.QtGui import QColor, QPainter, QPolygonF, QTextCursor
from PySide6.QtWidgets import QWidget


class PointMarkers:
    """Trójkąt z kreską w miejscu każdego kursora (bez zaznaczenia)."""

    def __init__(
        self, viewport: QWidget, cursor_rect: Callable[[QTextCursor], QRect]
    ) -> None:
        self._viewport = viewport
        self._cursor_rect = cursor_rect
        self._cursors: list[QTextCursor] = []
        self._color = QColor("#888888")

    def set(self, cursors: list[QTextCursor], color: QColor) -> None:
        self._cursors = list(cursors)
        self._color = QColor(color)
        self._viewport.update()

    def paint(self, area: QRect) -> None:
        """Rysuje znaczniki przecinające ``area`` (z ``paintEvent`` widoku)."""
        if not self._cursors:
            return
        painter = QPainter(self._viewport)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(self._color)
        for cursor in self._cursors:
            rect = self._cursor_rect(cursor)
            if not rect.intersects(area):
                continue
            x, top = float(rect.x()), float(rect.top())
            size = max(4.0, rect.height() / 4)
            painter.drawPolygon(
                QPolygonF(
                    [
                        QPointF(x - size / 2, top),
                        QPointF(x + size / 2, top),
                        QPointF(x, top + size),
                    ]
                )
            )
            painter.drawRect(int(x), int(top), 1, rect.height())
        painter.end()
