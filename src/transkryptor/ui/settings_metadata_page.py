"""Zakładka „Metryczka” okna „Ustawienia…”: pola metryczki zespołu.

Kolejność pól, włączenie, oznaczenie danych osobowych i własne pola
zespołu (``document/metadata.py``). Spełnia protokół ``SettingsPage``.
"""

from __future__ import annotations

from dataclasses import replace

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QAbstractItemView,
    QHBoxLayout,
    QHeaderView,
    QInputDialog,
    QLabel,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from transkryptor.document.metadata import (
    DEFAULT_FIELDS,
    DEFAULT_KEYS,
    MetadataField,
    encode_fields,
    new_custom_field,
)
from transkryptor.i18n import tr
from transkryptor.settings import Settings
from transkryptor.ui.theme import set_props


class MetadataPage(QWidget):
    """Pola metryczki zespołu: kolejność, włączenie, dane osobowe, własne pola."""

    def __init__(self) -> None:
        super().__init__()
        self.metadata_table = QTableWidget(0, 2)
        self.metadata_table.setHorizontalHeaderLabels(
            [tr("settings.metadata.field"), tr("settings.metadata.personal")]
        )
        self.metadata_table.verticalHeader().setVisible(False)
        header = self.metadata_table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        self.metadata_table.setSelectionBehavior(
            QAbstractItemView.SelectionBehavior.SelectRows
        )
        self.metadata_table.setSelectionMode(
            QAbstractItemView.SelectionMode.SingleSelection
        )
        self.metadata_table.setMinimumWidth(320)
        metadata_hint = QLabel(tr("settings.metadata.hint"))
        metadata_hint.setWordWrap(True)
        set_props(metadata_hint, role="muted")
        self.field_up_button = QPushButton(tr("settings.metadata.up"))
        self.field_down_button = QPushButton(tr("settings.metadata.down"))
        self.add_field_button = QPushButton(tr("settings.metadata.add"))
        self.remove_field_button = QPushButton(tr("settings.metadata.remove"))
        self.remove_field_button.setToolTip(tr("settings.metadata.remove.tooltip"))
        self.field_up_button.clicked.connect(lambda: self._move_field(-1))
        self.field_down_button.clicked.connect(lambda: self._move_field(1))
        self.add_field_button.clicked.connect(self._on_add_field)
        self.remove_field_button.clicked.connect(self._remove_field)
        self.metadata_table.currentCellChanged.connect(
            lambda *_args: self._update_field_buttons()
        )
        field_buttons = QHBoxLayout()
        for button in (
            self.field_up_button,
            self.field_down_button,
            self.add_field_button,
            self.remove_field_button,
        ):
            field_buttons.addWidget(button)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.addWidget(metadata_hint)
        layout.addWidget(self.metadata_table, stretch=1)
        layout.addLayout(field_buttons)

    def load(self, settings: Settings) -> None:
        self.set_fields(settings.metadata.fields)

    def apply(self, settings: Settings) -> Settings:
        return replace(
            settings,
            metadata=replace(
                settings.metadata, fields_spec=_fields_spec(self.fields())
            ),
        )

    def set_fields(self, fields: tuple[MetadataField, ...]) -> None:
        self.metadata_table.setRowCount(0)
        for metadata_field in fields:
            self._append_field(metadata_field)
        self.metadata_table.setCurrentCell(-1, -1)
        self._update_field_buttons()

    def fields(self) -> tuple[MetadataField, ...]:
        fields: list[MetadataField] = []
        for row in range(self.metadata_table.rowCount()):
            name_item = self.metadata_table.item(row, 0)
            personal_item = self.metadata_table.item(row, 1)
            if name_item is None or personal_item is None:
                continue
            key = str(name_item.data(Qt.ItemDataRole.UserRole))
            label = (
                _default_label(key)
                if key in DEFAULT_KEYS
                else name_item.text().strip() or key
            )
            fields.append(
                MetadataField(
                    key,
                    label,
                    personal=personal_item.checkState() == Qt.CheckState.Checked,
                    enabled=name_item.checkState() == Qt.CheckState.Checked,
                )
            )
        return tuple(fields)

    def add_custom_field(self, label: str, personal: bool = False) -> None:
        """Dodaje własne pole zespołu na końcu listy."""
        if not label.strip():
            return
        self._append_field(new_custom_field(label, personal))
        self.metadata_table.setCurrentCell(self.metadata_table.rowCount() - 1, 0)

    def _append_field(self, metadata_field: MetadataField) -> None:
        row = self.metadata_table.rowCount()
        self.metadata_table.insertRow(row)
        name_item = QTableWidgetItem(metadata_field.display_label)
        flags = (
            Qt.ItemFlag.ItemIsEnabled
            | Qt.ItemFlag.ItemIsSelectable
            | Qt.ItemFlag.ItemIsUserCheckable
        )
        if metadata_field.is_custom:
            flags |= Qt.ItemFlag.ItemIsEditable
        name_item.setFlags(flags)
        name_item.setData(Qt.ItemDataRole.UserRole, metadata_field.key)
        name_item.setCheckState(_check(metadata_field.enabled))
        personal_item = QTableWidgetItem()
        personal_item.setFlags(
            Qt.ItemFlag.ItemIsEnabled
            | Qt.ItemFlag.ItemIsSelectable
            | Qt.ItemFlag.ItemIsUserCheckable
        )
        personal_item.setCheckState(_check(metadata_field.personal))
        self.metadata_table.setItem(row, 0, name_item)
        self.metadata_table.setItem(row, 1, personal_item)

    def _on_add_field(self) -> None:
        label, accepted = QInputDialog.getText(
            self, tr("settings.metadata.new_title"), tr("settings.metadata.new_label")
        )
        if accepted:
            self.add_custom_field(label)

    def _move_field(self, delta: int) -> None:
        fields = list(self.fields())
        row = self.metadata_table.currentRow()
        target = row + delta
        if not (0 <= row < len(fields) and 0 <= target < len(fields)):
            return
        fields[row], fields[target] = fields[target], fields[row]
        self.set_fields(tuple(fields))
        self.metadata_table.setCurrentCell(target, 0)

    def _remove_field(self) -> None:
        row = self.metadata_table.currentRow()
        fields = self.fields()
        if 0 <= row < len(fields) and fields[row].is_custom:
            self.metadata_table.removeRow(row)
        self._update_field_buttons()

    def _update_field_buttons(self) -> None:
        row = self.metadata_table.currentRow()
        count = self.metadata_table.rowCount()
        item = self.metadata_table.item(row, 0) if row >= 0 else None
        custom = (
            item is not None and item.data(Qt.ItemDataRole.UserRole) not in DEFAULT_KEYS
        )
        self.field_up_button.setEnabled(row > 0)
        self.field_down_button.setEnabled(0 <= row < count - 1)
        self.remove_field_button.setEnabled(custom)


def _check(checked: bool) -> Qt.CheckState:
    return Qt.CheckState.Checked if checked else Qt.CheckState.Unchecked


def _default_label(key: str) -> str:
    return next((f.label for f in DEFAULT_FIELDS if f.key == key), key)


def _fields_spec(fields: tuple[MetadataField, ...]) -> str:
    """Zestaw domyślny zapisuje się jako pusty napis (łatwe przyszłe zmiany)."""
    return "" if fields == DEFAULT_FIELDS else encode_fields(fields)
