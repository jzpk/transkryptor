"""Zakładka „Metryczki” okna korpusu.

Katalog nagrań folderu (``corpus/catalog.py``) do CSV, XLSX albo TEI XML
(``corpus/tei.py``), także w wersji anonimizowanej.
"""

from __future__ import annotations

from PySide6.QtWidgets import (
    QCheckBox,
    QHBoxLayout,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from transkryptor.corpus.catalog import CSV_SUFFIX, XLSX_SUFFIX, Table, catalog_table
from transkryptor.corpus.tei import TEI_SUFFIX, save_tei
from transkryptor.errors import AppError
from transkryptor.i18n import tr
from transkryptor.ui.corpus_context import CorpusContext, save_corpus_table
from transkryptor.ui.corpus_table import count_item, table_widget
from transkryptor.ui.layout import muted_label


class CorpusCatalogTab(QWidget):
    """Tabela metryczek projektów folderu z eksportem."""

    def __init__(self, context: CorpusContext, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._context = context
        self._catalog: Table | None = None
        self._build_layout()
        self._connect_signals()

    def _build_layout(self) -> None:
        self.anonymize_check = QCheckBox(tr("corpus.catalog.anonymize"))
        self.anonymize_check.setToolTip(tr("corpus.catalog.anonymize.tooltip"))
        self.export_csv_button = QPushButton(tr("corpus.export.csv"))
        self.export_xlsx_button = QPushButton(tr("corpus.export.xlsx"))
        self.export_tei_button = QPushButton(tr("corpus.export.tei"))
        self.export_tei_button.setToolTip(tr("corpus.export.tei.tooltip"))
        row = QHBoxLayout()
        row.addWidget(self.anonymize_check)
        row.addStretch(1)
        row.addWidget(self.export_csv_button)
        row.addWidget(self.export_xlsx_button)
        row.addWidget(self.export_tei_button)
        self.catalog_table = table_widget([])
        self.catalog_label = muted_label(tr("corpus.catalog.hint"))
        layout = QVBoxLayout(self)
        layout.addLayout(row)
        layout.addWidget(self.catalog_label)
        layout.addWidget(self.catalog_table, stretch=1)

    def _connect_signals(self) -> None:
        self.anonymize_check.toggled.connect(self.refresh)
        self.export_csv_button.clicked.connect(lambda: self.export(CSV_SUFFIX))
        self.export_xlsx_button.clicked.connect(lambda: self.export(XLSX_SUFFIX))
        self.export_tei_button.clicked.connect(self.export_tei)

    def refresh(self) -> None:
        table = self.catalog_table
        if not self._context.scanned:
            self._catalog = None
            table.clear()
            table.setColumnCount(0)
            table.setRowCount(0)
            self.update_buttons()
            return
        catalog = catalog_table(
            self._context.projects,
            self._context.fields(),
            anonymize=self.anonymize_check.isChecked(),
            folder=self._context.folder,
        )
        self._catalog = catalog
        table.setSortingEnabled(False)
        table.clear()
        table.setColumnCount(len(catalog.header))
        table.setHorizontalHeaderLabels(list(catalog.header))
        table.setRowCount(len(catalog.rows))
        for row, values in enumerate(catalog.rows):
            for column, value in enumerate(values):
                table.setItem(
                    row,
                    column,
                    count_item(value if isinstance(value, int) else str(value)),
                )
        table.resizeColumnsToContents()
        table.setSortingEnabled(True)
        self.update_buttons()

    def update_buttons(self) -> None:
        has_projects = bool(self._context.projects)
        for button in (
            self.export_csv_button,
            self.export_xlsx_button,
            self.export_tei_button,
        ):
            button.setEnabled(has_projects)

    def _folder_name(self) -> str:
        folder = self._context.folder
        return folder.name if folder is not None else ""

    def export(self, suffix: str) -> None:
        if self._catalog is None or not self._catalog.rows:
            self._context.set_status(tr("corpus.catalog.empty"))
            return
        name = tr("corpus.catalog.default_name", name=self._folder_name())
        save_corpus_table(self._context, self._catalog, name, suffix)

    def export_tei(self) -> None:
        projects = self._context.projects
        if not projects:
            self._context.set_status(tr("corpus.catalog.empty"))
            return
        name = self._folder_name()
        path = self._context.ask_path(
            tr("corpus.tei.default_name", name=name), TEI_SUFFIX
        )
        if path is None:
            return
        try:
            save_tei(
                projects,
                path,
                self._context.fields(),
                anonymize=self.anonymize_check.isChecked(),
                title=name,
                folder=self._context.folder,
            )
        except AppError as error:
            self._context.export_error(error)
            return
        self._context.set_status(tr("corpus.export.done", name=path.name))
