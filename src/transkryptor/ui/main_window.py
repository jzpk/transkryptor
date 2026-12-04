"""Główne okno ręcznej transkrypcji - korzeń kompozycji.

Okno tworzy widżety (metryczka, edytor, odtwarzacz, ostrzeżenia, panel ASR)
i składa z nich części opisane w osobnych modułach:

- ``ui/window_controllers.py`` - grupy kontrolerów (praca na tekście
  i nagraniu, dokument i notacja, polecenia i szkic ASR);
- ``ui/session.py`` - dokument, projekt, nagranie i ochrona pracy;
- ``ui/window_layout.py`` - karta edytora z kolumną porównania, doki,
  pasek stanu i tytuł okna;
- ``ui/window_tools.py`` - pasek narzędzi i narzędzia organizacji pracy;
- ``ui/window_shortcuts.py`` - akcje ze skrótami z ustawień;
- ``ui/window_preferences.py`` - okno „Ustawienia…”, motyw i zapamiętywane
  wybory okna.

Okno stosuje ustawienia bez restartu (ACC-17) i uruchamia nieblokującą
walidację ``notation.validate`` z debounce - reguły pozostają w module
``notation``, UI je prezentuje.
"""

from __future__ import annotations

from pathlib import Path

from PySide6.QtGui import QCloseEvent
from PySide6.QtWidgets import QApplication, QMainWindow, QMessageBox

from transkryptor.asr.manager import ModelManager
from transkryptor.asr.models import model_by_key
from transkryptor.audio.player import AudioPlayer
from transkryptor.document.model import Document
from transkryptor.document.readiness import ReadinessReport, build_report
from transkryptor.document.speakers import informant_spans
from transkryptor.i18n import tr
from transkryptor.notation.suggestions import rule_infos
from transkryptor.settings import Settings
from transkryptor.ui import accessibility
from transkryptor.ui.asr_panel import AsrPanel
from transkryptor.ui.audio_filters import AudioFilterController
from transkryptor.ui.editor import TranscriptionEditor
from transkryptor.ui.layout import author_field, date_field, label
from transkryptor.ui.markers import marker_text
from transkryptor.ui.messages import show_error
from transkryptor.ui.metadata_form import MetadataForm, MetadataWidgets
from transkryptor.ui.notice_queue import NoticeQueue
from transkryptor.ui.player_bar import PlayerBar
from transkryptor.ui.profile_controller import ProfileController
from transkryptor.ui.project_lock_controller import ProjectLockController
from transkryptor.ui.project_state import ProjectAnnotations
from transkryptor.ui.read_only_banner import connect_read_only
from transkryptor.ui.review import ask_draft_placement, draft_placement_box
from transkryptor.ui.rules_store import RulesStore
from transkryptor.ui.search_bar import SearchBar
from transkryptor.ui.session import SessionController
from transkryptor.ui.session_views import SessionViews
from transkryptor.ui.settings_store import SettingsStore
from transkryptor.ui.shortcuts import BASE_TOOLTIP, effective_shortcuts
from transkryptor.ui.tutorial_controller import TutorialController
from transkryptor.ui.ui_lock import lock_window
from transkryptor.ui.update_controller import UpdateController
from transkryptor.ui.warnings_panel import WarningsPanel
from transkryptor.ui.window_controllers import (
    CommandControllers,
    DocumentControllers,
    EditingControllers,
)
from transkryptor.ui.window_layout import EditorArea, WindowDocks, WindowStatus
from transkryptor.ui.window_preferences import WindowPreferences
from transkryptor.ui.window_shortcuts import (
    apply_window_shortcuts,
    collect_shortcut_actions,
    create_review_actions,
)
from transkryptor.ui.window_tools import WorkTools, create_toolbar

STATUS_MESSAGE_MS = 5000


class MainWindow(QMainWindow):
    """Widok główny ręcznej transkrypcji."""

    def __init__(
        self, parent=None, settings_store: SettingsStore | None = None
    ) -> None:
        super().__init__(parent)
        self.player = AudioPlayer(self)
        if settings_store is None:
            settings_store = SettingsStore(parent=self)
            settings_store.load()
        self.settings_store = settings_store
        self._ui_locked = False

        self._build_widgets()
        self.preferences = WindowPreferences(self)
        self._build_editing_controllers()
        self._build_session()
        self._build_document_controllers()
        self._build_window()
        self.read_only_banner = connect_read_only(self)
        self._connect_signals()
        self._apply_settings(settings_store.current)
        self.speakers.refresh()
        self.update_title()
        self.notation.update_warning_count()
        # Czytniki ekranu: nazwy przycisków z samą ikoną z ich podpowiedzi.
        accessibility.describe(self)

    def _build_widgets(self) -> None:
        """Widżety okna: metryczka, edytory, odtwarzacz, ostrzeżenia, panel ASR."""
        self.author_edit = author_field()
        self.date_edit = date_field()
        self.metadata_form = MetadataForm(self.settings_store.current.metadata.fields)

        self.editor = TranscriptionEditor()
        # Prawa kolumna porównania wersji (tylko do odczytu, faza 14).
        self.compare_view = TranscriptionEditor()
        self.compare_view.setObjectName("compare_view")
        self.compare_view.setReadOnly(True)
        self.compare_view.setPlaceholderText("")
        self.search_bar = SearchBar()
        self.player_bar = PlayerBar(self.player, self.settings_store.current.player)
        self.audio_filters = AudioFilterController(self.player, self)
        self.warnings_panel = WarningsPanel()
        self.warnings_panel.set_warnings([])
        self.warning_count_label = label("", "badge")

        asr_settings = self.settings_store.current.asr
        self.asr_panel = AsrPanel(
            ModelManager(
                model_by_key(asr_settings.model_key),
                Path(asr_settings.models_root) if asr_settings.models_root else None,
            ),
            audio_path_provider=lambda: self.player.source_path,
            clip_provider=lambda: self.player_bar.loop_points(),
        )

        self.rules_store = RulesStore(parent=self)
        self.rules_store.load()
        self.asr_panel.set_rules(rule_infos(self.rules_store.rules))
        # Profile notacji: przy pierwszym starcie obecne ustawienia stają się
        # profilem „Domyślny”.
        self.profiles = ProfileController(
            self, self.settings_store, self.rules_store, self.show_status
        )

    def _build_editing_controllers(self) -> None:
        """Kotwice czasowe, przegląd szkicu, fala, komentarze i weryfikacja."""
        editing = EditingControllers(self)
        self.sync = editing.sync
        self.review = editing.review
        self.waveform = editing.waveform
        self.ignored_warnings = editing.ignored_warnings
        self.comments = editing.comments
        self.verification = editing.verification
        self.work_time = editing.work_time
        self.pseudonyms = editing.pseudonyms

    def _build_session(self) -> None:
        """Sesja: dokument, projekt i nagranie; zdarzenia sesji dla okna."""
        self.session = SessionController(
            self,
            SessionViews(
                editor=self.editor,
                player=self.player,
                player_bar=self.player_bar,
                asr=self.asr_panel,
                metadata=MetadataWidgets(
                    self.author_edit, self.date_edit, self.metadata_form
                ),
            ),
            ProjectAnnotations(
                review=self.review,
                ignored_warnings=self.ignored_warnings,
                sync=self.sync,
                comments=self.comments,
                verification=self.verification,
                work=self.work_time,
                pseudonyms=self.pseudonyms,
            ),
            self.settings_store,
        )
        self.session.events.reset.connect(self._on_session_reset)
        self.session.events.profile_requested.connect(self.profiles.use_project_profile)
        self.session.events.state_changed.connect(self._on_session_state_changed)
        self.project_lock = ProjectLockController(
            self,
            lambda: self.settings_store.current.project.lock_files,
            lambda path: self.compare.compare_with(path),
        )
        self.project_lock.bind(self.session)

    def _build_document_controllers(self) -> None:
        """Eksport, porównanie, korpus, wyszukiwanie, mówcy i notacja."""
        documents = DocumentControllers(self)
        self.exporter = documents.exporter
        self.compare = documents.compare
        self.corpus = documents.corpus
        self.search = documents.search
        self.phrases = documents.phrases
        self.parts_of_speech = documents.parts_of_speech
        self.speakers = documents.speakers
        self.notation = documents.notation
        self.readiness = documents.readiness
        self.learning = documents.learning
        self._validation_timer = self.notation.timer

    def _build_window(self) -> None:
        """Układ, paski narzędzi, akcje, skróty i kontrolery zależne od układu."""
        self.editor_area = self._central = EditorArea(self)
        self.setCentralWidget(self.editor_area)
        self.resize(1280, 800)
        self.word_count_label = self.editor_area.word_count_label
        self.compare_card = self.editor_area.compare_card
        self.warnings_card = self.editor_area.warnings_card
        self.unify_ellipses_action = self.editor_area.unify_ellipses_action
        self.docks = WindowDocks(self)
        self.asr_dock = self.docks.asr_dock
        self.compare_dock = self.docks.compare_dock
        self.comments_dock = self.docks.comments_dock
        # Bez połączeń sieciowych przy tworzeniu okna: sprawdzanie (także
        # okresowe) startuje punkt wejścia (``__main__.main``) przez
        # ``updates.adopt``.
        # Komunikaty (start, ostrzeżenia) po kolei; samouczek wstrzymuje kolejne.
        self.notices = NoticeQueue(self, busy=lambda: self.tutorials.is_running())
        self.updates = UpdateController(self, notices=self.notices)
        self._build_toolbar()
        self._build_work_tools()
        commands = CommandControllers(self)
        self.player_controller = commands.player_controller
        self.player_actions = self.player_controller.actions
        self.search_actions = self.search.create_actions(self)
        self.speaker_actions = self.speakers.create_actions(self)
        self.review_actions = create_review_actions(self)
        self.zoom = commands.zoom
        self.snippets = commands.snippets
        self.highlights_menu = commands.highlights_menu
        self.shortcut_actions = collect_shortcut_actions(self)
        self.tutorials = TutorialController(self, self.settings_store, self)
        self.status = WindowStatus(self)
        self.changelog_button = self.status.changelog_button
        self.report_button = self.status.report_button
        self.export_status_label = self.status.export_status_label
        commands.create_asr(self)
        self.loading_overlay = commands.loading_overlay
        self.asr = commands.asr
        self.recheck = commands.recheck

    def _build_toolbar(self) -> None:
        bar = self.main_toolbar = create_toolbar(self)
        self.toolbar = bar.toolbar
        self.superscript_action = bar.superscript_action
        self.marker_actions = bar.marker_actions
        self.asr_panel_action = bar.asr_panel_action
        self.settings_action = bar.settings_action
        self.new_action = bar.new_action
        self.export_action = bar.export_action
        self.export_anonymized_action = bar.export_anonymized_action
        self.export_as_action = bar.export_as_action
        self.readiness_action = bar.readiness_action
        self.close_action = bar.close_action
        self.open_action = bar.open_action
        self.save_action = bar.save_action
        self.save_as_action = bar.save_as_action
        self.import_docx_action = bar.open_menu.import_docx_action
        self.compare_action = bar.open_menu.compare_action
        self.corpus_action = bar.corpus_action

    def _build_work_tools(self) -> None:
        """Statystyki, zestawienia słów, mapa pokrycia, migawki i paczka."""
        tools = WorkTools(self)
        self.progress = tools.progress
        self.analysis = tools.analysis
        self.coverage = tools.coverage
        self.snapshots = tools.snapshots
        self.packs = tools.packs
        self.series = tools.series

    def _connect_signals(self) -> None:
        self.editor.document().contentsChanged.connect(self._on_editor_changed)
        for changed in (
            self.author_edit.textChanged,
            self.date_edit.dateChanged,
            self.metadata_form.changed,
        ):
            changed.connect(self._on_metadata_changed)
        # Dane nagrania w panelu ASR to widok pól metryczki (zgł. #57).
        self.metadata_form.values_changed.connect(
            lambda: self.asr_panel.set_metadata_values(self.metadata_form.values())
        )
        self.asr_panel.metadata_edited.connect(self.metadata_form.set_value)
        self._connect_player()
        self.settings_store.settings_changed.connect(self._apply_settings)
        self.rules_store.rules_changed.connect(
            lambda: self.asr_panel.set_rules(rule_infos(self.rules_store.rules))
        )
        self.rules_store.rules_changed.connect(self.learning.refresh)
        app = QApplication.instance()
        if isinstance(app, QApplication):
            app.styleHints().colorSchemeChanged.connect(
                self.preferences.on_color_scheme_changed
            )
        self.asr_panel.seek_requested.connect(self.player_controller.seek_to_segment)
        self.asr_panel.context_changed.connect(self.session.asr_context_changed)
        self.sync.timestamps_edited.connect(self.session.project_data_changed)
        self.speakers.speakers_changed.connect(self._on_speakers_changed)
        self.speakers.legend_changed.connect(self.asr_panel.set_speakers_legend)
        self.asr_panel.speakers_edit_requested.connect(self.speakers.edit_speakers)
        self.sync.anchors_changed.connect(self.waveform.refresh_markers)
        self.verification.edited.connect(self.session.project_data_changed)
        self.pseudonyms.changed.connect(self.session.project_data_changed)
        self.verification.ranges_changed.connect(
            lambda: self.waveform.set_verified(self.verification.ranges)
        )
        self.waveform.panel.spectrogram.expanded_changed.connect(
            self.preferences.on_spectrogram_expanded
        )
        self.warnings_card.expanded_changed.connect(
            self.preferences.on_warnings_expanded
        )

    def _connect_player(self) -> None:
        """Nagranie z paska odtwarzacza, dźwięk i filtry odsłuchu."""
        self.player_bar.import_requested.connect(self._on_import_audio)
        self.player_bar.sound_changed.connect(self.preferences.on_sound_changed)
        self.player_bar.media_available_changed.connect(
            lambda _available: self.audio_filters.refresh()
        )
        self.audio_filters.status_changed.connect(self.player_bar.set_sound_status)
        self.audio_filters.failed.connect(self.show_status)
        self.player.playback_error.connect(
            lambda error: show_error(self, tr("main.playback_error"), error)
        )

    @property
    def document(self) -> Document:
        return self.session.document

    # --- ustawienia ---------------------------------------------------------

    def _apply_settings(self, settings: Settings) -> None:
        """Stosuje ustawienia do komponentów bez restartu (ACC-17)."""
        self.preferences.apply_theme(settings.appearance.theme)
        self.player_bar.apply_settings(settings.player)
        self.audio_filters.set_filters(settings.player.audio_filters)
        self.waveform.panel.set_expanded(settings.player.waveform_visible)
        self.waveform.panel.spectrogram.set_expanded(
            settings.player.spectrogram_visible
        )
        self.waveform.spectrogram.apply_options(settings.player.spectrogram)
        self.editor.apply_settings(settings.editor)
        self.warnings_card.set_expanded(settings.editor.warnings_visible)
        self.compare_view.apply_settings(settings.editor)
        self.metadata_form.set_fields(settings.metadata.fields)
        self.session.autosave.configure(settings.project)
        self.asr_panel.set_segment_preroll_ms(settings.player.segment_preroll_ms)
        self.asr_panel.set_asr_settings(settings.asr)
        self.sync.uncertain.update()
        # ACC-25: tekst się nie zmienia - tylko kolejne wstawienia i walidacja.
        pause_marker = marker_text("pause", settings.notation.ellipsis).strip()
        self.marker_actions["pause"].setProperty(
            BASE_TOOLTIP, tr("toolbar.insert", marker=pause_marker)
        )
        apply_window_shortcuts(self, effective_shortcuts(settings.shortcuts.overrides))
        self.snippets.set_snippets(settings.snippets.snippets)
        self.snippets.set_autocomplete(settings.editor.autocomplete)
        self.progress.refresh_goal()
        self.notation.schedule_validation()

    def _readiness_report(self) -> ReadinessReport:
        """Raport gotowości z bieżącego tekstu (walidacja bez debounce)."""
        document = self.document
        self.notation.run_validation()
        return build_report(
            document.text,
            self.notation.warnings,
            self.sync.uncertain.ranges(),
            self.comments.entries(),
            document.paragraph_speakers,
            document.metadata,
            self.settings_store.current.metadata.fields,
        )

    # --- zdarzenia okna i sesji ---------------------------------------------

    def _on_editor_changed(self) -> None:
        """Każde naciśnięcie klawisza: tylko znacznik zmiany i debounce (PERF-02)."""
        self.session.mark_editor_changed()
        self.status.text_edited()
        self.notation.schedule_validation()

    def _on_metadata_changed(self) -> None:
        self.session.sync_metadata()
        self.update_title()

    def show_status(self, text: str) -> None:
        """Krótki komunikat na pasku stanu (znika po ``STATUS_MESSAGE_MS``)."""
        self.statusBar().showMessage(text, STATUS_MESSAGE_MS)
        accessibility.announce(self.statusBar(), text)

    def new_document(self) -> None:
        self.session.new_document()

    def _on_session_reset(self) -> None:
        self.notation.clear()
        self.review.finish()
        self.speakers.refresh()
        self.update_title()

    def _on_session_state_changed(self) -> None:
        """Projekt otwarty, zapisany, odzyskany albo zaimportowany."""
        self.speakers.refresh()
        self.update_title()
        self.notation.schedule_validation()

    def _on_speakers_changed(self) -> None:
        self.update_title()
        self.notation.schedule_validation()

    def informant_spans(self) -> list[tuple[int, int]]:
        """Zakresy wypowiedzi informatora w tekście dokumentu."""
        document = self.document
        return informant_spans(
            document.text, document.paragraph_speakers, document.speakers
        )

    def _on_import_audio(self, path: str) -> None:
        self.session.import_audio(path)

    def _ask_draft_placement(self) -> str | None:
        return ask_draft_placement(self)

    def draft_placement_box(self) -> tuple[QMessageBox, object, object]:
        """Dialog wyboru miejsca szkicu: (okno, „Zastąp całość”, „Dopisz”)."""
        return draft_placement_box(self)

    def maybe_discard_changes(self) -> bool:
        return self.session.maybe_discard_changes()

    def closeEvent(self, event: QCloseEvent) -> None:
        """ACC-10: ostrzeżenie przed utratą pracy przy zamknięciu."""
        # Praca korpusu i serii nagrań ma przycisk „Przerwij” - okno czeka na nią.
        if self.corpus.busy or self.series.busy:
            event.ignore()
            return
        if self.session.can_close():
            self.waveform.shutdown()
            self.audio_filters.shutdown()
            self.corpus.shutdown()
            self.series.shutdown()
            self.project_lock.release()
            event.accept()
        else:
            event.ignore()

    def _set_ui_locked(self, locked: bool) -> None:
        """Blokada poleceń okna na czas transkrypcji (``ui/ui_lock.py``)."""
        self._ui_locked = locked
        lock_window(self, locked)

    def update_title(self) -> None:
        """Tytuł okna, licznik słów i stan eksportu (``WindowStatus``)."""
        self.status.update_title()

    def run_validation_now(self) -> None:
        """Pomocnicze dla testów: natychmiastowa walidacja bez debounce."""
        self.notation.run_validation()
