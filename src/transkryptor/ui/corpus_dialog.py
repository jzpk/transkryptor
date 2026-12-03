"""Okno „Korpus”: praca na wszystkich projektach folderu.

Cztery zakładki, każda w osobnym module:

- **Wyszukiwanie** (``ui/corpus_search_tab.py``) - konkordancja we wszystkich
  projektach folderu;
- **Słownik form** (``ui/corpus_forms_tab.py``) - formy bieżącego projektu
  albo całego folderu z formami podobnymi i wystąpieniami;
- **Metryczki** (``ui/corpus_catalog_tab.py``) - katalog nagrań do CSV, XLSX
  albo TEI XML;
- **Wnioski** (``ui/corpus_insights_tab.py``) - wnioski z poprawek szkiców ASR.

Okno skanuje folder, uruchamia pracę w tle (``CorpusWork``), odtwarza
fragment zaznaczonego trafienia i przechodzi do jego miejsca w projekcie.

Okno nie jest modalne. Ma własny odtwarzacz (odsłuch fragmentów innych
projektów nie zmienia nagrania okna głównego - to na czas odsłuchu pauzuje).
Bieżący projekt jest czytany ze stanu edytora (z niezapisanymi zmianami),
pozostałe - z plików. Otwieranie projektów i zaznaczanie tekstu robi
``ui/corpus_controller.py`` przez :class:`CorpusHost`.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from PySide6.QtGui import QCloseEvent, QHideEvent
from PySide6.QtWidgets import (
    QDialog,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from transkryptor.audio.player import AudioPlayer
from transkryptor.corpus.concordance import Concordance, Hit, concordance
from transkryptor.corpus.projects import CorpusProject, ScanResult, scan_folder
from transkryptor.document.metadata import MetadataField
from transkryptor.document.search import SearchError
from transkryptor.errors import AppError
from transkryptor.i18n import tr
from transkryptor.ui.corpus_catalog_tab import CorpusCatalogTab
from transkryptor.ui.corpus_forms_tab import CorpusFormsTab, FormsResult
from transkryptor.ui.corpus_insights_tab import CorpusInsightsHost, CorpusInsightsTab
from transkryptor.ui.corpus_search_tab import CorpusSearchTab
from transkryptor.ui.corpus_task import CorpusWork, Progress
from transkryptor.ui.file_dialogs import ask_save_path
from transkryptor.ui.layout import muted_label
from transkryptor.ui.messages import show_error
from transkryptor.ui.time_format import format_ms

# Margines odsłuchu przed i po fragmencie (czasy słów są ciasne).
CLIP_MARGIN_MS = 400
SEARCH_TAB, FORMS_TAB, CATALOG_TAB = range(3)


@dataclass(frozen=True)
class _Refresh:
    scan: ScanResult
    # Wyniki wyszukiwania, komunikat błędu zapytania albo None (puste pole).
    hits: Concordance | str | None
    forms: FormsResult


@dataclass(frozen=True)
class CorpusHost:
    """Połączenie okna korpusu z oknem głównym."""

    # Bieżący dokument jako projekt korpusu (stan edytora).
    current_project: Callable[[], CorpusProject]
    fields: Callable[[], tuple[MetadataField, ...]]
    go_to: Callable[[CorpusProject, int, int], object]
    pause_main: Callable[[], None]
    insights: CorpusInsightsHost | None = None


class CorpusDialog(QDialog):
    def __init__(self, host: CorpusHost, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle(tr("corpus.title"))
        self.setModal(False)
        self.resize(1080, 680)
        self._host = host
        self.folder: Path | None = None
        self.scan: ScanResult | None = None
        self.player = AudioPlayer(self)
        self._playing: Hit | None = None
        self._build_layout()
        # Blokada na czas pracy w tle: nakładka ze spinnerem nad tym oknem,
        # przyciemnienie okna głównego i odrzucanie wejścia poza „Przerwij”.
        self.work = CorpusWork(self, self.player.pause, self.set_status)
        self.overlay = self.work.overlay
        self._connect_signals()
        self._update_buttons()

    # --- budowa okna --------------------------------------------------------

    def _build_layout(self) -> None:
        self.folder_label = muted_label(tr("corpus.folder.none"))
        self.choose_button = QPushButton(tr("corpus.folder.choose"))
        self.refresh_button = QPushButton(tr("corpus.folder.refresh"))
        self.refresh_button.setToolTip(tr("corpus.folder.refresh.tooltip"))
        self.summary_label = muted_label()
        top = QHBoxLayout()
        top.addWidget(QLabel(tr("corpus.folder")))
        top.addWidget(self.folder_label, stretch=1)
        top.addWidget(self.summary_label)
        top.addWidget(self.choose_button)
        top.addWidget(self.refresh_button)

        self.search_tab = CorpusSearchTab(self)
        self.forms_tab = CorpusFormsTab(self)
        self.catalog_tab = CorpusCatalogTab(self)
        self.insights = CorpusInsightsTab(self._host.insights, self, self.run)
        self.tabs = QTabWidget()
        self.tabs.addTab(self.search_tab, tr("corpus.tab.search"))
        self.tabs.addTab(self.forms_tab, tr("corpus.tab.forms"))
        self.tabs.addTab(self.catalog_tab, tr("corpus.tab.catalog"))
        self.tabs.addTab(self.insights, tr("corpus.tab.insights"))

        self.play_button = QPushButton(tr("corpus.play"))
        self.play_button.setToolTip(tr("corpus.play.tooltip"))
        self.go_button = QPushButton(tr("corpus.go_to"))
        self.go_button.setToolTip(tr("corpus.go_to.tooltip"))
        self.status_label = muted_label()
        self.close_button = QPushButton(tr("corpus.close"))
        bottom = QHBoxLayout()
        bottom.addWidget(self.play_button)
        bottom.addWidget(self.go_button)
        bottom.addWidget(self.status_label, stretch=1)
        bottom.addWidget(self.close_button)

        layout = QVBoxLayout(self)
        layout.addLayout(top)
        layout.addWidget(self.tabs, stretch=1)
        layout.addLayout(bottom)

    def _connect_signals(self) -> None:
        self.choose_button.clicked.connect(self.choose_folder)
        self.refresh_button.clicked.connect(self.refresh)
        self.tabs.currentChanged.connect(self._on_tab_changed)
        for tab in (self.search_tab, self.forms_tab):
            tab.selection_changed.connect(self._update_buttons)
            tab.hit_activated.connect(self.go_to_selected)
        self.play_button.clicked.connect(self.toggle_play)
        self.go_button.clicked.connect(self.go_to_selected)
        self.close_button.clicked.connect(self.close)
        self.player.playback_state_changed.connect(self._on_playback_state)

    # --- zaplecze zakładek (CorpusContext) ----------------------------------

    @property
    def projects(self) -> tuple[CorpusProject, ...]:
        return self.scan.projects if self.scan is not None else ()

    @property
    def scanned(self) -> bool:
        return self.scan is not None

    def current_project(self) -> CorpusProject:
        return self._host.current_project()

    def fields(self) -> tuple[MetadataField, ...]:
        return self._host.fields()

    def run[T](
        self, title: str, work: Callable[[Progress], T], done: Callable[[T], None]
    ) -> bool:
        """Praca w tle pod blokadą okna (:meth:`CorpusWork.run`)."""
        return self.work.run(title, work, done)

    def set_status(self, text: str) -> None:
        self.status_label.setText(text)

    def ask_path(self, default_name: str, suffix: str) -> Path | None:
        folder = self.folder if self.folder is not None else Path.home()
        return ask_save_path(
            self,
            tr("corpus.export.dialog"),
            str(folder / f"{default_name}{suffix}"),
            tr(f"corpus.export.filter{suffix}", pattern=f"*{suffix}"),
            suffix,
        )

    def export_error(self, error: AppError) -> None:
        show_error(self, tr("corpus.export.error"), error)

    @property
    def busy(self) -> bool:
        """Trwa praca w tle (interfejs jest zablokowany)."""
        return self.work.busy

    def wait(self, timeout_ms: int = 30_000) -> None:
        """Czeka na koniec pracy w tle i obsługuje jej wynik (testy, zamknięcie)."""
        self.work.wait(timeout_ms)

    # --- folder i skan ------------------------------------------------------

    def choose_folder(self) -> None:
        start = str(self.folder) if self.folder is not None else ""
        chosen = QFileDialog.getExistingDirectory(
            self, tr("corpus.folder.dialog"), start
        )
        if chosen:
            self.set_folder(Path(chosen))

    def set_folder(self, folder: Path | None, scan: bool = True) -> None:
        self.folder = folder
        self.folder_label.setText(
            str(folder) if folder is not None else tr("corpus.folder.none")
        )
        self.folder_label.setToolTip(str(folder) if folder is not None else "")
        if scan:
            self.refresh()

    def refresh(self) -> bool:
        """Czyta projekty folderu na nowo i odświeża wszystkie zakładki.

        Skan, wyszukiwanie i słownik form liczą się w tle pod nakładką.
        False - trwa już inna praca albo nie wybrano folderu.
        """
        folder = self.folder
        if folder is None:
            self.scan = None
            self.summary_label.setText("")
            self.search_tab.hits_table.set_hits([], None)
            self.forms_tab.refresh()
            self.catalog_tab.refresh()
            return False
        current = self._host.current_project()
        overrides = {} if current.path is None else {current.path: current.state}
        search = self.search_tab.request()
        informant = self.search_tab.informant_only
        forms = self.forms_tab.request(current)
        count_forms = self.forms_tab.count

        def work(progress: Progress) -> _Refresh:
            scan = scan_folder(folder, overrides, progress)
            hits: Concordance | str | None = None
            if isinstance(search, str) or search is None:
                hits = search
            else:
                try:
                    hits = concordance(
                        scan.projects, search, informant, progress=progress
                    )
                except SearchError as error:
                    hits = str(error)
            projects = scan.projects if forms is None else (forms,)
            return _Refresh(scan, hits, count_forms(projects, progress))

        return self.run(tr("corpus.busy.scan"), work, self._apply_refresh)

    def _apply_refresh(self, result: _Refresh) -> None:
        self.scan = result.scan
        self.insights.invalidate()
        self._show_summary(result.scan)
        self.search_tab.show_hits(result.hits)
        self.forms_tab.apply(result.forms)
        self.catalog_tab.refresh()

    def _show_summary(self, scan: ScanResult) -> None:
        text = tr("corpus.folder.summary", count=len(scan.projects))
        if scan.errors:
            text = tr(
                "corpus.folder.summary_errors", text=text, errors=len(scan.errors)
            )
            self.summary_label.setToolTip(
                "\n".join(f"{e.path.name}: {e.message}" for e in scan.errors)
            )
        else:
            self.summary_label.setToolTip("")
        self.summary_label.setText(text)

    # --- odsłuch i przejście ------------------------------------------------

    def current_hit(self) -> Hit | None:
        index = self.tabs.currentIndex()
        if index == SEARCH_TAB:
            return self.search_tab.current_hit()
        if index == FORMS_TAB:
            return self.forms_tab.current_hit()
        return None

    def toggle_play(self) -> None:
        hit = self.current_hit()
        if self.player.is_playing and (hit is None or hit is self._playing):
            self.player.pause()
            return
        if hit is not None:
            self.play_hit(hit)

    def play_hit(self, hit: Hit) -> bool:
        """Odtwarza fragment trafienia w pętli (do pauzy); False - nie da się."""
        if hit.time_ms is None:
            self.status_label.setText(tr("corpus.play.no_time"))
            return False
        audio = hit.project.audio_path()
        if audio is None:
            self.status_label.setText(tr("corpus.play.no_audio"))
            return False
        if self.player.source_path != audio:
            try:
                self.player.load(audio)
            except AppError as error:
                show_error(self, tr("main.playback_error"), error)
                return False
        self._host.pause_main()
        start, end = hit.time_ms
        self._playing = hit
        self.player.play_loop_once(max(0, start - CLIP_MARGIN_MS), end + CLIP_MARGIN_MS)
        self.status_label.setText(
            tr(
                "corpus.play.playing",
                name=hit.project.name,
                start=format_ms(start),
                end=format_ms(end),
            )
        )
        return True

    def go_to_selected(self) -> None:
        hit = self.current_hit()
        if hit is None:
            return
        self.player.pause()
        self._host.go_to(hit.project, hit.start, hit.end)

    def _on_playback_state(self, playing: bool) -> None:
        self.play_button.setText(tr("corpus.stop") if playing else tr("corpus.play"))

    def _on_tab_changed(self, index: int) -> None:
        if index == FORMS_TAB and self.forms_tab.current_scope:
            self.forms_tab.refresh()
        self._update_buttons()

    def _update_buttons(self) -> None:
        has_hit = self.current_hit() is not None
        self.play_button.setEnabled(has_hit or self.player.is_playing)
        self.go_button.setEnabled(has_hit)
        self.catalog_tab.update_buttons()
        self.refresh_button.setEnabled(self.folder is not None)

    def hideEvent(self, event: QHideEvent) -> None:
        self.player.pause()
        super().hideEvent(event)

    def closeEvent(self, event: QCloseEvent) -> None:
        if self.busy:
            event.ignore()
            return
        self.player.pause()
        super().closeEvent(event)

    def shutdown(self) -> None:
        """Przerywa pracę w tle i zwalnia nagranie (przy zamykaniu programu)."""
        self.work.shutdown()
        self.player.stop_and_unload()
