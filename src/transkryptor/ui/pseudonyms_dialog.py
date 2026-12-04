"""Okno „Nazwy własne do anonimizacji” przed eksportem anonimizowanym (#125).

Tabela pokazuje propozycje nazw własnych z tekstu (``document/pseudonyms.py``):
formy, liczbę wystąpień, rodzaj (osoba, miejsce, inna nazwa) i pseudonim,
który dostanie w pliku. Zaznaczone nazwy zostaną zamienione. Pod tabelą
można dopisać słowo, którego program nie zaproponował. Nad tabelą zostaje
ostrzeżenie z #96: pozostała treść trafia do pliku bez zmian, a niektóre
pola metryczki zostają.
"""

from __future__ import annotations

from collections.abc import Sequence

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QAbstractItemView,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from transkryptor.document.pseudonyms import (
    CATEGORIES,
    OTHER,
    NameEntry,
    NameSuggestion,
    count_occurrences,
    pseudonym_labels,
    words,
)
from transkryptor.i18n import tr
from transkryptor.ui.theme import set_props

NAME, COUNT, CATEGORY, PSEUDONYM = range(4)
_FORMS = Qt.ItemDataRole.UserRole


class PseudonymsDialog(QDialog):
    """Wybór nazw własnych do zamiany na pseudonimy."""

    def __init__(
        self,
        text: str,
        suggestions: Sequence[NameSuggestion],
        kept_fields: Sequence[str] = (),
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("pseudonyms_dialog")
        self.setWindowTitle(tr("pseudonyms.title"))
        self._text = text
        self._build_table()
        self._build_layout(kept_fields)
        for suggestion in suggestions:
            self._add_row(suggestion.entry, suggestion.count)
        self.table.itemChanged.connect(lambda _item: self._refresh_labels())
        self._refresh_labels()
        self.resize(640, 520)

    def _build_table(self) -> None:
        self.table = QTableWidget(0, 4)
        self.table.setObjectName("pseudonyms_table")
        self.table.setHorizontalHeaderLabels(
            [
                tr("pseudonyms.column.name"),
                tr("pseudonyms.column.count"),
                tr("pseudonyms.column.category"),
                tr("pseudonyms.column.pseudonym"),
            ]
        )
        self.table.verticalHeader().setVisible(False)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(NAME, QHeaderView.ResizeMode.Stretch)
        for column in (COUNT, CATEGORY, PSEUDONYM):
            header.setSectionResizeMode(column, QHeaderView.ResizeMode.ResizeToContents)

    def _build_layout(self, kept_fields: Sequence[str]) -> None:
        intro = QLabel(tr("pseudonyms.intro"))
        intro.setWordWrap(True)
        warning = tr("export.anonymized_check.text")
        if kept_fields:
            warning += " " + tr(
                "export.anonymized_check.kept", fields=", ".join(kept_fields)
            )
        self.warning_label = QLabel(warning)
        self.warning_label.setWordWrap(True)
        set_props(self.warning_label, role="muted")
        self.empty_label = QLabel(tr("pseudonyms.empty"))
        set_props(self.empty_label, role="muted")
        self.add_edit = QLineEdit()
        self.add_edit.setObjectName("pseudonyms_add_edit")
        self.add_edit.setPlaceholderText(tr("pseudonyms.add.placeholder"))
        self.add_edit.returnPressed.connect(self.add_from_edit)
        add_button = QPushButton(tr("pseudonyms.add"))
        add_button.clicked.connect(self.add_from_edit)
        add_row = QHBoxLayout()
        add_row.addWidget(self.add_edit, 1)
        add_row.addWidget(add_button)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Cancel)
        self.export_button = buttons.addButton(
            tr("pseudonyms.export"), QDialogButtonBox.ButtonRole.AcceptRole
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout = QVBoxLayout(self)
        layout.addWidget(intro)
        layout.addWidget(self.table, 1)
        layout.addWidget(self.empty_label)
        layout.addLayout(add_row)
        layout.addWidget(self.warning_label)
        layout.addWidget(buttons)

    def _add_row(self, entry: NameEntry, count: int) -> None:
        row = self.table.rowCount()
        self.table.blockSignals(True)
        self.table.insertRow(row)
        name = QTableWidgetItem(", ".join(entry.forms))
        name.setData(_FORMS, entry.forms)
        name.setFlags(
            Qt.ItemFlag.ItemIsEnabled
            | Qt.ItemFlag.ItemIsSelectable
            | Qt.ItemFlag.ItemIsUserCheckable
        )
        name.setCheckState(
            Qt.CheckState.Checked if entry.enabled else Qt.CheckState.Unchecked
        )
        self.table.setItem(row, NAME, name)
        for column, text in ((COUNT, str(count)), (PSEUDONYM, "")):
            item = QTableWidgetItem(text)
            item.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable)
            self.table.setItem(row, column, item)
        combo = QComboBox()
        for category in CATEGORIES:
            combo.addItem(tr(f"pseudonyms.category.{category}"), category)
        category = entry.category if entry.category in CATEGORIES else OTHER
        combo.setCurrentIndex(CATEGORIES.index(category))
        combo.currentIndexChanged.connect(lambda _index: self._refresh_labels())
        self.table.setCellWidget(row, CATEGORY, combo)
        self.table.blockSignals(False)

    def add_from_edit(self) -> None:
        """Dopisuje słowo z pola (formy po przecinku) jako nazwę do zamiany."""
        forms = tuple(
            dict.fromkeys(
                word
                for part in self.add_edit.text().split(",")
                for *_, word in words(part)
            )
        )
        if not forms:
            return
        known = {form for entry in self.entries() for form in entry.forms}
        forms = tuple(form for form in forms if form not in known)
        if forms:
            self._add_row(NameEntry(forms), count_occurrences(self._text, forms))
        self.add_edit.clear()
        self._refresh_labels()

    def entries(self) -> list[NameEntry]:
        """Nazwy z tabeli z bieżącym rodzajem i zaznaczeniem."""
        result = []
        for row in range(self.table.rowCount()):
            name = self._item(row, NAME)
            combo = self.table.cellWidget(row, CATEGORY)
            category = combo.currentData() if isinstance(combo, QComboBox) else OTHER
            result.append(
                NameEntry(
                    tuple(name.data(_FORMS)),
                    str(category),
                    name.checkState() == Qt.CheckState.Checked,
                )
            )
        return result

    def _item(self, row: int, column: int) -> QTableWidgetItem:
        """Komórka wiersza (``_add_row`` tworzy wszystkie; brak - pusta)."""
        item = self.table.item(row, column)
        if item is None:
            item = QTableWidgetItem()
            self.table.setItem(row, column, item)
        return item

    def _refresh_labels(self) -> None:
        entries = self.entries()
        labels = pseudonym_labels(self._text, entries)
        self.table.blockSignals(True)
        for row, entry in enumerate(entries):
            label = labels.get(entry.forms[0], "") if entry.enabled else ""
            self._item(row, PSEUDONYM).setText(label)
        self.table.blockSignals(False)
        self.empty_label.setVisible(not entries)
