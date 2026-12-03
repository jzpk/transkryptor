"""Zakładka „Wyszukiwanie” okna korpusu: konkordancja we wszystkich projektach.

Słowo, forma albo wyrażenie regularne (``corpus/concordance.py``) z kontekstem,
mówcą i czasem; odsłuch i przejście do miejsca robi ``CorpusDialog``.
"""

from __future__ import annotations

import regex
from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QHBoxLayout,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from transkryptor.corpus.concordance import Concordance, Hit, concordance
from transkryptor.document.search import SearchError, SearchOptions, compile_query
from transkryptor.i18n import tr
from transkryptor.ui.corpus_context import CorpusContext
from transkryptor.ui.corpus_table import HitTable
from transkryptor.ui.corpus_task import Progress
from transkryptor.ui.layout import muted_label

# Wzorzec wyszukiwania, komunikat błędu zapytania albo None (puste pole).
SearchRequest = regex.Pattern[str] | str | None


class CorpusSearchTab(QWidget):
    """Pole wyszukiwania z opcjami i tabela trafień."""

    # Zmiana zaznaczonego trafienia.
    selection_changed = Signal()
    # Dwuklik albo Enter na trafieniu - przejście do miejsca w projekcie.
    hit_activated = Signal()

    def __init__(self, context: CorpusContext, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._context = context
        # Opcja „tylko informator” z chwili ostatniego zapytania.
        self.informant_only = False
        self._build_layout()
        self._connect_signals()

    def _build_layout(self) -> None:
        self.query_edit = QLineEdit()
        self.query_edit.setPlaceholderText(tr("corpus.search.placeholder"))
        self.query_edit.setClearButtonEnabled(True)
        self.case_check = QCheckBox(tr("corpus.case_sensitive"))
        self.words_check = QCheckBox(tr("search.whole_words"))
        self.words_check.setChecked(True)
        self.regex_check = QCheckBox(tr("corpus.regex"))
        self.informant_check = QCheckBox(tr("corpus.informant_only"))
        self.informant_check.setToolTip(tr("corpus.informant_only.tooltip"))
        self.search_button = QPushButton(tr("corpus.search.run"))
        row = QHBoxLayout()
        row.addWidget(self.query_edit, stretch=1)
        row.addWidget(self.search_button)
        options = QHBoxLayout()
        for check in (
            self.case_check,
            self.words_check,
            self.regex_check,
            self.informant_check,
        ):
            options.addWidget(check)
        options.addStretch(1)
        self.hits_table = HitTable()
        self.hits_label = muted_label(tr("corpus.search.hint"))
        layout = QVBoxLayout(self)
        layout.addLayout(row)
        layout.addLayout(options)
        layout.addWidget(self.hits_label)
        layout.addWidget(self.hits_table, stretch=1)

    def _connect_signals(self) -> None:
        self.query_edit.returnPressed.connect(self.run_search)
        self.search_button.clicked.connect(self.run_search)
        self.hits_table.itemSelectionChanged.connect(self.selection_changed)
        self.hits_table.itemActivated.connect(lambda _item: self.hit_activated.emit())

    def request(self) -> SearchRequest:
        """Wzorzec z pola wyszukiwania, komunikat błędu albo None (puste pole)."""
        query = self.query_edit.text()
        if not query.strip():
            return None
        options = SearchOptions(
            case_sensitive=self.case_check.isChecked(),
            whole_words=self.words_check.isChecked(),
            regex=self.regex_check.isChecked(),
        )
        self.informant_only = self.informant_check.isChecked()
        try:
            return compile_query(query, options)
        except SearchError as error:
            return str(error)

    def run_search(self) -> bool:
        search = self.request()
        if search is None or isinstance(search, str):
            self.show_hits(search)
            return False
        if not self._context.scanned:
            self.hits_label.setText(tr("corpus.folder.needed"))
            return False
        projects = self._context.projects
        informant = self.informant_only

        def work(progress: Progress) -> Concordance | str:
            try:
                return concordance(projects, search, informant, progress=progress)
            except SearchError as error:
                return str(error)

        return self._context.run(tr("corpus.busy.search"), work, self.show_hits)

    def show_hits(self, result: Concordance | str | None) -> None:
        """Wyniki wyszukiwania, komunikat błędu (tekst) albo podpowiedź (None)."""
        folder = self._context.folder
        if not isinstance(result, Concordance):
            self.hits_table.set_hits([], folder)
            self.hits_label.setText(
                tr("corpus.search.hint") if result is None else result
            )
            self.selection_changed.emit()
            return
        self.hits_table.set_hits(result.hits, folder)
        text = tr(
            "corpus.search.result",
            hits=len(result.hits),
            projects=result.project_count,
        )
        if result.truncated:
            text = tr("corpus.search.truncated", text=text)
        self.hits_label.setText(text)
        self.selection_changed.emit()

    def current_hit(self) -> Hit | None:
        return self.hits_table.current_hit()
