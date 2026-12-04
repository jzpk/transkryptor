"""Kontrolery okna głównego złożone w grupy (``MainWindow`` je tylko układa).

- ``EditingControllers`` - praca na tekście i nagraniu: kotwice czasowe,
  przegląd szkicu, fala, komentarze, weryfikacja, czas pracy i nazwy
  własne do anonimizacji;
- ``DocumentControllers`` - eksport, porównanie, korpus, wyszukiwanie,
  podświetlenia, mówcy, notacja, gotowość do eksportu i uczenie reguł;
- ``CommandControllers`` - polecenia odtwarzacza, pauza przy pisaniu,
  powiększenie, wstawki, szkic ASR i ponowne sprawdzenie.

Grupy dostają okno i czytają z niego już utworzone części, a zależności
tworzone później wiążą przez ``lambda``.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from transkryptor.document.model import Document
from transkryptor.document.progress import covered_ms
from transkryptor.ui.asr_controller import AsrController
from transkryptor.ui.comments_controller import CommentsController
from transkryptor.ui.compare_controller import CompareController
from transkryptor.ui.corpus_controller import CorpusController
from transkryptor.ui.export_controller import ExportController, ExportSources
from transkryptor.ui.fonts import text_font_family
from transkryptor.ui.highlights_menu import HighlightsMenu
from transkryptor.ui.learning_controller import RuleLearningController
from transkryptor.ui.loading_overlay import LoadingOverlay
from transkryptor.ui.notation_controller import IgnoredWarnings, NotationController
from transkryptor.ui.phrase_highlights import PhraseHighlighter, bind_search_bar
from transkryptor.ui.player_controller import PlayerController
from transkryptor.ui.pos_highlights import PosHighlighter
from transkryptor.ui.pseudonyms_controller import PseudonymsController
from transkryptor.ui.readiness_dialog import ReadinessController
from transkryptor.ui.recheck_controller import RecheckController
from transkryptor.ui.review import ReviewController
from transkryptor.ui.search_controller import SearchController
from transkryptor.ui.shortcuts import INSERT_TIMESTAMP, PLAY_FROM_CURSOR
from transkryptor.ui.snippets import SnippetController
from transkryptor.ui.speaker_controller import SpeakerController
from transkryptor.ui.sync_controller import SyncController
from transkryptor.ui.typing_pause import TypingPause
from transkryptor.ui.verification import VerificationController
from transkryptor.ui.waveform import WaveformController
from transkryptor.ui.work_time import WorkTimeTracker
from transkryptor.ui.zoom_controller import ZoomController

if TYPE_CHECKING:
    from transkryptor.ui.main_window import MainWindow


class EditingControllers:
    """Kontrolery pracy na tekście i nagraniu (przed sesją - ona ich używa)."""

    def __init__(self, window: MainWindow) -> None:
        store, editor = window.settings_store, window.editor
        self.sync: SyncController = SyncController(
            editor,
            window.player,
            window.player_bar,
            lambda: store.current.player,
            window.show_status,
            window,
            asr_settings=lambda: store.current.asr,
        )
        self.review: ReviewController = ReviewController(
            editor,
            window.asr_panel,
            window,
            # Późne wiązanie: testy podmieniają ``_ask_draft_placement``.
            ask_placement=lambda: window._ask_draft_placement(),
            ellipsis_style=lambda: store.current.notation.ellipsis,
            rules=lambda: window.rules_store.rules,
            sync=self.sync,
        )
        self.waveform: WaveformController = WaveformController(
            window.player,
            window.player_bar,
            self.sync.manual_times_ms,
            window.preferences.on_waveform_expanded,
            window,
        )
        self.ignored_warnings: IgnoredWarnings = IgnoredWarnings(editor)
        self.comments: CommentsController = CommentsController(
            editor,
            self.sync,
            window.preferences.comment_author,
            window.preferences.remember_comment_author,
            # Późne wiązanie: sesja powstaje po tej grupie.
            lambda: window.session.comments_changed(),
            window,
            show_status=window.show_status,
        )
        self.verification: VerificationController = VerificationController(
            editor,
            window.player,
            window.player_bar,
            self.sync,
            window.show_status,
            window,
        )
        self.pseudonyms: PseudonymsController = PseudonymsController(window)
        # Czas pracy liczony przy aktywności w oknie (zapisywany w projekcie).
        self.work_time: WorkTimeTracker = WorkTimeTracker(
            window.player, lambda: covered_ms(window.document.text, self.sync.entries())
        )
        self.work_time.watch(editor.cursorPositionChanged, editor.textChanged)


class DocumentControllers:
    """Eksport, porównanie, korpus, wyszukiwanie, mówcy i notacja (po sesji)."""

    def __init__(self, window: MainWindow) -> None:
        store, editor, session = window.settings_store, window.editor, window.session

        def document() -> Document:
            return window.document

        self.compare: CompareController = CompareController(
            editor,
            window.compare_view,
            # Późne wiązanie: doki powstają przy układaniu okna.
            lambda name: window.docks.show_compare(name),
            window.sync,
            document,
            lambda missing: self.speakers.apply_speakers(
                [*window.document.speakers, *missing]
            ),
            lambda: session.audio_sha256,
            window.show_status,
            window,
        )
        session.before_replace = self.compare.finish
        self.corpus: CorpusController = CorpusController(
            session,
            editor,
            window.player,
            lambda: store.current.metadata.fields,
            store.recent_projects,
            window.show_status,
            window,
        )
        self.search: SearchController = SearchController(
            editor, window.search_bar, window, window.informant_spans
        )
        self.phrases: PhraseHighlighter = PhraseHighlighter(
            editor, self.search.open_find, window.show_status, window
        )
        bind_search_bar(window.search_bar, self.phrases)
        self.parts_of_speech: PosHighlighter = PosHighlighter(
            editor, window.show_status, window
        )
        self.speakers: SpeakerController = SpeakerController(
            editor, document, window.metadata_form, window.show_status, window
        )
        self.notation: NotationController = NotationController(
            editor,
            window.warnings_panel,
            window.warning_count_label,
            document,
            lambda: store.current.notation.ellipsis,
            window.show_status,
            window,
            enabled_rules=lambda: store.current.validator.enabled,
            ignored=window.ignored_warnings,
        )
        self.readiness: ReadinessController = ReadinessController(
            window,
            window._readiness_report,
            self.notation.go_to_range,
            window.metadata_form.focus_field,
            lambda: store.current.export.readiness_check,
            window.preferences.set_readiness_check,
        )
        self.learning: RuleLearningController = RuleLearningController(
            editor,
            window.sync,
            document,
            window.rules_store,
            window.preferences.edit_new_rule,
            window,
        )
        self.exporter: ExportController = self._create_exporter(window)

    def _create_exporter(self, window: MainWindow) -> ExportController:
        store = window.settings_store
        return ExportController(
            window,
            lambda: window.document,
            window.date_edit.date,
            ExportSources(
                fields=lambda: store.current.metadata.fields,
                anchors=window.sync.entries,
                comments=window.comments.entries,
                audio_path=lambda: window.player.source_path,
                font_family=lambda: text_font_family(store.current.editor.font_family),
                pos_selected=lambda: self.parts_of_speech.selected,
                pos_tagger=lambda: self.parts_of_speech.tagger(),
                ask_path=window.session.save_location.ask,
                pseudonyms=window.pseudonyms.review,
            ),
            # Późne wiązanie: pasek stanu powstaje przy układaniu okna.
            lambda: window.update_title(),
            settings=lambda: store.current.export,
            save_settings=window.preferences.save_export,
            confirm=self.readiness.confirm_export,
        )


class CommandControllers:
    """Polecenia odtwarzacza, pauza przy pisaniu, powiększenie, wstawki,
    szkic ASR i ponowne sprawdzenie."""

    def __init__(self, window: MainWindow) -> None:
        store = window.settings_store
        self.player_controller: PlayerController = PlayerController(
            window,
            window.player,
            window.player_bar,
            {
                PLAY_FROM_CURSOR: window.sync.play_from_cursor,
                INSERT_TIMESTAMP: window.sync.insert_timestamp,
            },
        )
        self.typing_pause: TypingPause = TypingPause(
            window.editor,
            window.player,
            window.player_bar.toggle_play,
            lambda: store.current.player,
        )
        window.player.playback_state_changed.connect(
            self.typing_pause.on_playback_changed
        )
        self.zoom: ZoomController = ZoomController(
            window, (window.editor, window.compare_view), store, window.show_status
        )
        self.snippets: SnippetController = SnippetController(
            window,
            window.editor,
            window.main_toolbar.snippets_menu,
            window.preferences.open_snippets,
        )
        self.highlights_menu: HighlightsMenu = HighlightsMenu(
            window.main_toolbar.highlights_menu,
            (window.phrases, window.parts_of_speech),
        )

    def create_asr(self, window: MainWindow) -> None:
        """Szkic ASR i ponowne sprawdzenie (po nakładce ładowania i samouczkach)."""
        self.loading_overlay: LoadingOverlay = LoadingOverlay(window)
        self.asr: AsrController = AsrController(
            window.asr_panel,
            window.review,
            window.speakers,
            window.compare,
            lambda: window.document,
            window.settings_store,
            window.waveform,
            self.loading_overlay,
            window.session.autosave,
            window._set_ui_locked,
            window,
        )
        self.recheck: RecheckController = RecheckController(
            window.editor,
            window.review,
            window.asr_panel,
            lambda: window.document,
            window.session.flush_editor,
            lambda: window.settings_store.current.asr,
            window.learning.refresh,
            window.show_status,
        )
