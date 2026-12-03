"""Pasek narzędzi okna i narzędzia organizacji pracy.

:func:`create_toolbar` składa pasek narzędzi z poleceniami okna, a
``WorkTools`` - statystyki, zestawienia słów, mapę pokrycia, migawki,
paczkę i serię nagrań wraz z ich pozycjami w menu paska.
"""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

from transkryptor.document.progress import covered_ranges
from transkryptor.i18n import tr
from transkryptor.ui.analysis_tools import AnalysisTools
from transkryptor.ui.coverage_controller import CoverageController
from transkryptor.ui.pack_controller import PackController
from transkryptor.ui.series_controller import SeriesController
from transkryptor.ui.snapshot_controller import SnapshotController
from transkryptor.ui.stats_dialog import ProgressController
from transkryptor.ui.toolbar import MainToolbar, ToolbarHandlers

if TYPE_CHECKING:
    from transkryptor.ui.main_window import MainWindow


def create_toolbar(window: MainWindow) -> MainToolbar:
    """Pasek narzędzi z poleceniami projektu, eksportu i notacji."""
    session, exporter, store = window.session, window.exporter, window.settings_store
    return MainToolbar(
        window,
        window.docks.asr_dock.toggleViewAction(),
        comments_toggle=window.docks.comments_dock.toggleViewAction(),
        handlers=ToolbarHandlers(
            superscript=window.editor.toggle_superscript,
            marker=window.notation.insert_marker,
            settings=window.preferences.open_settings,
            new_document=window.new_document,
            export=lambda: exporter.export(),
            close=window.close,
            open_project=session.open_project_dialog,
            open_recent=lambda path: session.open_project(path),
            clear_recent=store.clear_recent_projects,
            recent_projects=store.recent_projects,
            save_project=session.save_project,
            save_project_as=session.save_project_as,
            import_docx=session.import_docx_dialog,
            compare=window.compare.compare_dialog,
            corpus=window.corpus.open_dialog,
            export_anonymized=lambda: exporter.export(anonymize=True),
            export_as=exporter.export_as,
            readiness=window.readiness.show,
        ),
    )


class WorkTools:
    """Statystyki, zestawienia słów, mapa pokrycia, migawki, paczka i seria."""

    def __init__(self, window: MainWindow) -> None:
        session, store = window.session, window.settings_store

        def audio() -> Path | None:
            return window.player.source_path

        self.progress: ProgressController = ProgressController(
            window,
            session.capture_state,
            lambda: len(window.notation.warnings),
            lambda: store.current.project.daily_goal_min,
            lambda: Path(session.project_name or tr("stats.default_name")).stem,
            silence=window.waveform.silence,
        )
        self.analysis: AnalysisTools = AnalysisTools(window)
        # Mapa pokrycia na fali - ta sama definicja pokrycia co statystyki.
        self.coverage: CoverageController = CoverageController(
            window.waveform,
            window.player,
            lambda: covered_ranges(window.document.text, window.sync.entries()),
            window.sync.cursor_to_time,
            window.show_status,
            window,
        )
        for changed in (
            window.sync.anchors_changed,
            window.editor.document().contentsChanged,
            session.events.state_changed,
            session.events.reset,
        ):
            changed.connect(self.coverage.schedule)
        self.snapshots: SnapshotController = SnapshotController(
            window,
            session,
            window.compare.compare_with_state,
            audio,
            window.show_status,
        )
        self.snapshots.watch(
            window.review.draft_about_to_insert, window.notation.bulk_change_started
        )
        self.packs: PackController = PackController(
            window, session, store, window.rules_store, audio, window.show_status
        )
        self.packs.accept_drops_on(window.editor.viewport())
        self.series: SeriesController = SeriesController(
            window,
            session,
            audio,
            window.corpus.open_dialog,
            window.show_status,
            lambda: window.asr,
            lambda: store.current,
            window.exporter,
        )
        window.player_bar.media_available_changed.connect(
            self.series.on_media_available
        )
        self._add_menu_actions(window.main_toolbar)

    def _add_menu_actions(self, toolbar: MainToolbar) -> None:
        toolbar.open_menu.add_actions(
            [self.packs.open_action, *self.series.open_actions]
        )
        toolbar.add_save_actions(self.snapshots.actions)
        toolbar.add_export_actions(
            [
                self.progress.stats_action,
                *self.analysis.actions,
                self.packs.export_action,
            ]
        )
