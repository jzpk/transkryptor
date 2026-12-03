"""Zakładka „Słownik form” okna korpusu.

Unikalne formy bieżącego projektu albo całego folderu z liczbą wystąpień,
formami podobnymi (``corpus/forms.py``) i listą wystąpień wybranej formy;
lista form trafia do CSV albo XLSX.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMenu,
    QSplitter,
    QTableWidget,
    QTableWidgetItem,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from transkryptor.corpus.catalog import CSV_SUFFIX, XLSX_SUFFIX, forms_table
from transkryptor.corpus.concordance import Hit, make_hit
from transkryptor.corpus.forms import FormEntry, form_index, similar_forms
from transkryptor.corpus.projects import CorpusProject
from transkryptor.i18n import tr
from transkryptor.ui.corpus_context import CorpusContext, save_corpus_table
from transkryptor.ui.corpus_table import HitTable, count_item, table_widget
from transkryptor.ui.corpus_task import Progress
from transkryptor.ui.layout import muted_label

SCOPE_CURRENT, SCOPE_FOLDER = "current", "folder"
SIMILAR_COLUMN = 3


@dataclass(frozen=True)
class FormsResult:
    entries: list[FormEntry]
    similar: dict[str, tuple[str, ...]]


class CorpusFormsTab(QWidget):
    """Lista form z filtrem i tabela wystąpień zaznaczonej formy."""

    # Zmiana zaznaczonego wystąpienia (albo formy).
    selection_changed = Signal()
    # Dwuklik albo Enter na wystąpieniu - przejście do miejsca w projekcie.
    hit_activated = Signal()

    def __init__(self, context: CorpusContext, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._context = context
        self._forms: list[FormEntry] = []
        self._similar: dict[str, tuple[str, ...]] = {}
        self._project: CorpusProject | None = None
        self._case = False
        self._informant = False
        self._build_layout()
        self._connect_signals()

    def _build_layout(self) -> None:
        self.scope_combo = QComboBox()
        self.scope_combo.addItem(tr("corpus.forms.scope.current"), SCOPE_CURRENT)
        self.scope_combo.addItem(tr("corpus.forms.scope.folder"), SCOPE_FOLDER)
        self.case_check = QCheckBox(tr("corpus.case_sensitive"))
        self.informant_check = QCheckBox(tr("corpus.informant_only"))
        self.informant_check.setToolTip(tr("corpus.informant_only.tooltip"))
        self.similar_check = QCheckBox(tr("corpus.forms.similar_only"))
        self.similar_check.setToolTip(tr("corpus.forms.similar_only.tooltip"))
        self.filter_edit = QLineEdit()
        self.filter_edit.setPlaceholderText(tr("corpus.forms.filter"))
        self.filter_edit.setClearButtonEnabled(True)
        options = QHBoxLayout()
        options.addWidget(QLabel(tr("corpus.forms.scope")))
        options.addWidget(self.scope_combo)
        options.addWidget(self.case_check)
        options.addWidget(self.informant_check)
        options.addWidget(self.similar_check)
        options.addWidget(self.filter_edit, stretch=1)
        options.addWidget(self._build_export_button())
        self.forms_table = self._build_forms_table()
        self.forms_label = muted_label()
        self.occurrences_table = HitTable()
        splitter = QSplitter(Qt.Orientation.Vertical)
        splitter.setChildrenCollapsible(False)
        splitter.addWidget(self.forms_table)
        splitter.addWidget(self.occurrences_table)
        splitter.setSizes([320, 200])
        layout = QVBoxLayout(self)
        layout.addLayout(options)
        layout.addWidget(self.forms_label)
        layout.addWidget(splitter, stretch=1)

    def _build_export_button(self) -> QToolButton:
        self.export_button = QToolButton()
        self.export_button.setText(tr("corpus.forms.export"))
        self.export_button.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        menu = QMenu(self.export_button)
        menu.addAction(tr("corpus.export.csv"), lambda: self.export(CSV_SUFFIX))
        menu.addAction(tr("corpus.export.xlsx"), lambda: self.export(XLSX_SUFFIX))
        self.export_button.setMenu(menu)
        return self.export_button

    @staticmethod
    def _build_forms_table() -> QTableWidget:
        table = table_widget(
            [
                tr("corpus.forms.form"),
                tr("corpus.forms.count"),
                tr("corpus.forms.projects"),
                tr("corpus.forms.similar"),
            ]
        )
        header = table.horizontalHeader()
        for column in range(SIMILAR_COLUMN):
            header.setSectionResizeMode(column, QHeaderView.ResizeMode.ResizeToContents)
        header.setStretchLastSection(True)
        return table

    def _connect_signals(self) -> None:
        self.scope_combo.currentIndexChanged.connect(self.refresh)
        self.case_check.toggled.connect(self.refresh)
        self.informant_check.toggled.connect(self.refresh)
        self.similar_check.toggled.connect(self._fill)
        self.filter_edit.textChanged.connect(self._fill)
        self.forms_table.itemSelectionChanged.connect(self._on_form_selected)
        self.forms_table.itemActivated.connect(self._on_form_activated)
        self.occurrences_table.itemSelectionChanged.connect(self.selection_changed)
        self.occurrences_table.itemActivated.connect(
            lambda _item: self.hit_activated.emit()
        )

    # --- liczenie form ------------------------------------------------------

    @property
    def current_scope(self) -> bool:
        """Słownik obejmuje tylko bieżący projekt (zmienia się przy edycji)."""
        return self.scope_combo.currentData() == SCOPE_CURRENT

    def request(self, current: CorpusProject) -> CorpusProject | None:
        """Projekt słownika dla zakresu „bieżący projekt” (None - cały folder)."""
        self._case = self.case_check.isChecked()
        self._informant = self.informant_check.isChecked()
        if self.current_scope:
            self._project = current
            return current
        return None

    def count(
        self, projects: Sequence[CorpusProject], progress: Progress
    ) -> FormsResult:
        """Liczy formy projektów (w wątku w tle) z opcjami z :meth:`request`."""
        entries = form_index(projects, self._case, self._informant, progress=progress)
        return FormsResult(entries, similar_forms(entry.form for entry in entries))

    def refresh(self) -> bool:
        forms = self.request(self._context.current_project())
        if forms is None and not self._context.scanned:
            self.apply(FormsResult([], {}))
            self.forms_label.setText(tr("corpus.folder.needed"))
            return False
        projects = self._context.projects if forms is None else (forms,)
        return self._context.run(
            tr("corpus.busy.forms"),
            lambda progress: self.count(projects, progress),
            self.apply,
        )

    def apply(self, forms: FormsResult) -> None:
        self._forms, self._similar = forms.entries, forms.similar
        self._fill()

    # --- lista form ---------------------------------------------------------

    def visible_forms(self) -> list[FormEntry]:
        """Formy po filtrze (fragment formy) i opcji „tylko z podobnymi”."""
        needle = self.filter_edit.text().strip().casefold()
        similar_only = self.similar_check.isChecked()
        return [
            entry
            for entry in self._forms
            if (not needle or needle in entry.form.casefold())
            and (not similar_only or entry.form in self._similar)
        ]

    def _fill(self) -> None:
        forms = self.visible_forms()
        table = self.forms_table
        table.setSortingEnabled(False)
        table.setUpdatesEnabled(False)
        table.clearContents()
        table.setRowCount(len(forms))
        for row, entry in enumerate(forms):
            form = count_item(entry.form)
            form.setData(Qt.ItemDataRole.UserRole, entry.form)
            table.setItem(row, 0, form)
            table.setItem(row, 1, count_item(entry.count))
            table.setItem(row, 2, count_item(entry.project_count))
            similar = ", ".join(self._similar.get(entry.form, ()))
            table.setItem(row, SIMILAR_COLUMN, count_item(similar))
        table.setUpdatesEnabled(True)
        table.setSortingEnabled(True)
        total = sum(entry.count for entry in self._forms)
        self.forms_label.setText(
            tr(
                "corpus.forms.summary",
                forms=len(self._forms),
                words=total,
                shown=len(forms),
            )
        )
        self.occurrences_table.set_hits([], self._context.folder)
        if forms:
            table.selectRow(0)
        self.selection_changed.emit()

    def selected_form(self) -> FormEntry | None:
        items = self.forms_table.selectedItems()
        if not items:
            return None
        form_item = self.forms_table.item(items[0].row(), 0)
        if form_item is None:
            return None
        form = form_item.data(Qt.ItemDataRole.UserRole)
        return next((entry for entry in self._forms if entry.form == form), None)

    def select_form(self, form: str) -> bool:
        """Zaznacza formę na liście (np. formę podobną); False - nie ma jej."""
        for row in range(self.forms_table.rowCount()):
            item = self.forms_table.item(row, 0)
            if item is not None and item.data(Qt.ItemDataRole.UserRole) == form:
                self.forms_table.selectRow(row)
                self.forms_table.scrollToItem(item)
                return True
        return False

    def _on_form_selected(self) -> None:
        entry = self.selected_form()
        hits = (
            []
            if entry is None
            else [
                make_hit(occurrence.project, occurrence.start, occurrence.end)
                for occurrence in entry.occurrences
            ]
        )
        self.occurrences_table.set_hits(hits, self._context.folder)
        self.selection_changed.emit()

    def _on_form_activated(self, item: QTableWidgetItem) -> None:
        """Dwuklik w kolumnie form podobnych przechodzi do pierwszej z nich."""
        if item.column() != SIMILAR_COLUMN:
            return
        entry = self.selected_form()
        similar = self._similar.get(entry.form, ()) if entry is not None else ()
        if similar and not self.select_form(similar[0]):
            self.filter_edit.clear()
            self.similar_check.setChecked(False)
            self.select_form(similar[0])

    def current_hit(self) -> Hit | None:
        return self.occurrences_table.current_hit()

    def export(self, suffix: str) -> None:
        if not self._forms:
            self._context.set_status(tr("corpus.forms.empty"))
            return
        folder = self._context.folder
        name = (
            self._project.name
            if self.current_scope and self._project is not None
            else (folder.name if folder is not None else "")
        )
        table = forms_table(self.visible_forms(), self._similar)
        save_corpus_table(
            self._context, table, tr("corpus.forms.default_name", name=name), suffix
        )
