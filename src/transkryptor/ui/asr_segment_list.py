"""Lista segmentów szkicu ASR: czas, pewność i tekst; klik przewija nagranie."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import QListWidget, QListWidgetItem, QWidget

from transkryptor.asr.results import SegmentResult, format_timestamp
from transkryptor.i18n import tr
from transkryptor.ui import icons
from transkryptor.ui.theme import tokens

# Segmenty poniżej tej pewności są wyróżnione jako warte uważnego odsłuchu.
LOW_CONFIDENCE = 0.6
# Czasy po VAD bywają przesunięte o ułamki sekundy - start nieco wcześniej.
DEFAULT_SEGMENT_PREROLL_MS = 500


class SegmentList(QListWidget):
    """Segmenty ostatniego szkicu; klik albo Enter emituje ``seek_requested``."""

    seek_requested = Signal(int)  # pozycja nagrania w ms

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._preroll_ms = DEFAULT_SEGMENT_PREROLL_MS
        self.setObjectName("asr_segments_list")
        self.setToolTip(tr("asr.segments.tooltip"))
        self.setMinimumHeight(110)
        self.setWordWrap(True)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.itemClicked.connect(self._on_activated)
        self.itemActivated.connect(self._on_activated)

    @property
    def preroll_ms(self) -> int:
        return self._preroll_ms

    def set_preroll_ms(self, preroll_ms: int) -> None:
        """Ile przed początkiem segmentu startuje odsłuch (z ustawień)."""
        self._preroll_ms = max(0, preroll_ms)

    def add_segment(self, segment: SegmentResult) -> None:
        item = QListWidgetItem(
            f"{format_timestamp(segment.start_s)}-{format_timestamp(segment.end_s)} "
            f"({segment.confidence:.0%}) {segment.text.strip()}"
        )
        item.setData(Qt.ItemDataRole.UserRole, int(segment.start_s * 1000))
        if segment.confidence < LOW_CONFIDENCE:
            # Ikona obok koloru: niska pewność widoczna bez rozróżniania barw.
            item.setIcon(icons.icon("alert", tokens().warning))
            item.setForeground(QColor(tokens().warning))
            item.setToolTip(tr("asr.low_confidence.tooltip"))
        self.addItem(item)

    def _on_activated(self, item: QListWidgetItem) -> None:
        start_ms = item.data(Qt.ItemDataRole.UserRole)
        if isinstance(start_ms, int):
            self.seek_requested.emit(max(0, start_ms - self._preroll_ms))
