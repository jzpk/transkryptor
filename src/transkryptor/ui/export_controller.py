"""Eksport transkrypcji (REQ-07, REQ-08, REQ-24), także z anonimizacją.

DOCX to format główny (przycisk na pasku, ``Ctrl+E``); pozostałe formaty
z rejestru ``export/registry.py`` są w oknie „Eksportuj jako…”. Przed
wyborem pliku ``confirm`` może zatrzymać eksport (raport gotowości do
oddania, ``ui/readiness_dialog.py``). Raport eksportu (np. fragmenty
z czasem interpolowanym) jest pokazywany po zapisie. Części mowy wybrane
w oknie dostają w pliku tło w swoim kolorze (zgłoszenie #54).
"""

from __future__ import annotations

import logging
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass, replace
from pathlib import Path

from PySide6.QtCore import QDate, QObject
from PySide6.QtWidgets import QMessageBox, QWidget

from transkryptor.document.anchors import Anchor
from transkryptor.document.comments import Comment
from transkryptor.document.metadata import (
    MetadataField,
    export_items,
    signature_file_stem,
)
from transkryptor.document.model import Document
from transkryptor.document.parts_of_speech import (
    PartOfSpeech,
    PartOfSpeechTagger,
    paper_color,
)
from transkryptor.document.pseudonyms import NameEntry, pseudonymize
from transkryptor.errors import AppError
from transkryptor.export.model import (
    ExportDocument,
    build_export_document,
    with_highlights,
)
from transkryptor.export.options import ExportOptions, ExportReport
from transkryptor.export.registry import (
    DOCX,
    OPTION_PARTS_OF_SPEECH,
    Exporter,
    exporter_by_key,
    run_export,
)
from transkryptor.export.timeline import no_times_error
from transkryptor.i18n import tr
from transkryptor.settings import ExportSettings
from transkryptor.ui.export_dialog import ExportDialog
from transkryptor.ui.file_dialogs import ask_save_path
from transkryptor.ui.messages import show_error

logger = logging.getLogger(__name__)

DOCX_SUFFIX = ".docx"


@dataclass(frozen=True)
class ExportSources:
    """Dane projektu i edytora, z których powstaje plik (wąskie funkcje).

    ``pos_selected`` - części mowy podświetlane w edytorze (domyślny wybór
    okna), ``pos_tagger`` - analizator części mowy albo None, gdy
    niedostępny. ``ask_path`` - okno wyboru pliku (w oknie programu
    ``SaveLocation.ask``: wspólny folder zapisu z projektem).
    ``pseudonyms`` - okno nazw własnych przed eksportem anonimizowanym
    (tekst, wartości osobowe, pola metryczki, które zostaną) zwracające
    zatwierdzone nazwy albo None (anulowano); bez niego - samo ostrzeżenie.
    """

    fields: Callable[[], tuple[MetadataField, ...]]
    anchors: Callable[[], Iterable[Anchor]] = tuple
    comments: Callable[[], Iterable[Comment]] = tuple
    audio_path: Callable[[], Path | None] = lambda: None
    font_family: Callable[[], str] = str
    pos_selected: Callable[[], tuple[PartOfSpeech, ...]] = tuple
    pos_tagger: Callable[[], PartOfSpeechTagger | None] = lambda: None
    ask_path: Callable[[QWidget, str, str, str, str], Path | None] = ask_save_path
    pseudonyms: (
        Callable[[str, Sequence[str], Sequence[str]], tuple[NameEntry, ...] | None]
        | None
    ) = None


def confirm_anonymized_export(parent: QWidget, kept: Sequence[str] = ()) -> bool:
    """#96: ostrzeżenie, że anonimizacja nie zmienia treści transkrypcji.

    ``kept`` - etykiety niepustych pól metryczki, które zostaną w pliku.
    """
    text = tr("export.anonymized_check.text")
    if kept:
        text += "\n\n" + tr("export.anonymized_check.kept", fields=", ".join(kept))
    answer = QMessageBox.question(
        parent,
        tr("export.anonymized_check.title"),
        text + "\n\n" + tr("export.anonymized_check.question"),
        QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.Cancel,
        QMessageBox.StandardButton.Cancel,
    )
    return answer == QMessageBox.StandardButton.Yes


class ExportController(QObject):
    """Wybór pliku i formatu, zapis i oznaczenie dokumentu jako wyeksportowanego.

    Oznaczenie dotyczy tylko pełnego eksportu DOCX (nie anonimizowanego) -
    DOCX pozostaje głównym formatem pracy.
    """

    def __init__(
        self,
        dialog_parent: QWidget,
        document: Callable[[], Document],
        date: Callable[[], QDate],
        sources: ExportSources,
        on_exported: Callable[[], None],
        settings: Callable[[], ExportSettings] = ExportSettings,
        save_settings: Callable[[ExportSettings], None] = lambda _settings: None,
        confirm: Callable[[], bool] = lambda: True,
    ) -> None:
        super().__init__(dialog_parent)
        self._parent = dialog_parent
        self._document = document
        self._date = date
        self._on_exported = on_exported
        self._sources = sources
        self._settings = settings
        self._save_settings = save_settings
        self._confirm = confirm
        self.last_report: ExportReport | None = None

    def export(self, anonymize: bool = False) -> None:
        """ACC-32: ``anonymize`` pomija pola metryczki oznaczone jako osobowe.

        Eksport anonimizowany nie oznacza dokumentu jako wyeksportowanego:
        pełna wersja (z danymi informatora) nadal nie powstała, więc
        ostrzeżenie ACC-10 zostaje.
        """
        settings = self._settings()
        self._export(
            exporter_by_key(DOCX),
            ExportOptions(
                superscript=settings.superscript_mode,
                untimed=settings.untimed_mode,
            ),
            anonymize,
        )

    def has_times(self) -> bool:
        return any(anchor.source != "word" for anchor in self._sources.anchors())

    def initial_choice(self) -> tuple[str, ExportOptions]:
        """Ostatni format i opcje okna eksportu (wybór na starcie)."""
        settings = self._settings()
        return settings.last_format, ExportOptions(
            superscript=settings.superscript_mode,
            untimed=settings.untimed_mode,
            parts_of_speech=self._sources.pos_selected(),
        )

    @property
    def pos_available(self) -> bool:
        return self._sources.pos_tagger() is not None

    def fields(self) -> tuple[MetadataField, ...]:
        return self._sources.fields()

    def create_dialog(self) -> ExportDialog:
        format_key, initial = self.initial_choice()
        return ExportDialog(
            format_key,
            initial,
            self.has_times(),
            self.pos_available,
            self._parent,
        )

    def export_as(self) -> None:
        """Okno „Eksportuj jako…”: format i opcje, potem plik."""
        dialog = self.create_dialog()
        if dialog.exec() != ExportDialog.DialogCode.Accepted:
            return
        self.export_with(dialog.exporter, dialog.options(), dialog.anonymize)

    def export_with(
        self, exporter: Exporter, options: ExportOptions, anonymize: bool
    ) -> bool:
        """Zapamiętuje wybór okna i eksportuje."""
        self.remember(exporter, options)
        return self._export(exporter, options, anonymize)

    def remember(self, exporter: Exporter, options: ExportOptions) -> None:
        """Format i opcje zostają wyborem na starcie następnego eksportu."""
        self._save_settings(
            replace(
                self._settings(),
                last_format=exporter.key,
                superscript_mode=options.superscript,
                untimed_mode=options.untimed,
            )
        )

    def file_options(self, options: ExportOptions) -> ExportOptions:
        """Opcje zapisu z szablonem DOCX i krojem pisma z ustawień."""
        return replace(
            options,
            template_path=self._settings().template_path,
            template_questions=self._settings().template_questions,
            font_family=self._sources.font_family(),
        )

    def _export(
        self, exporter: Exporter, options: ExportOptions, anonymize: bool
    ) -> bool:
        title = self._title(exporter, anonymize)
        if exporter.timed and not self.has_times():
            # Przed raportem gotowości i wyborem pliku - eksport i tak się nie uda.
            show_error(self._parent, title, no_times_error())
            return False
        if not self._confirm():
            return False
        document = self._document()
        names: tuple[NameEntry, ...] = ()
        if anonymize:
            reviewed = self._review_anonymized(document)
            if reviewed is None:
                return False
            names = reviewed
        path = self._sources.ask_path(
            self._parent,
            title,
            self._default_name(document, anonymize, exporter.suffix),
            exporter.file_filter,
            exporter.suffix,
        )
        if path is None:
            return False
        logger.info(
            "Exporting %s: %d characters, anonymized=%s",
            exporter.key,
            len(document.text),
            anonymize,
        )
        options = self.file_options(options)
        try:
            export_document = self.highlight(
                self._export_document(document, exporter, anonymize, names),
                exporter,
                options.parts_of_speech,
            )
            report = run_export(exporter, export_document, path, options)
        except AppError as error:
            show_error(self._parent, title, error)
            return False
        self.last_report = report
        if exporter.key == DOCX and not anonymize:
            document.mark_exported()
        self._on_exported()
        if report.warnings:
            QMessageBox.warning(
                self._parent,
                tr("export.report.title"),
                tr("export.report.text", name=path.name)
                + "\n\n"
                + "\n\n".join(report.warnings),
            )
        return True

    @staticmethod
    def _title(exporter: Exporter, anonymize: bool) -> str:
        """Tytuł okna zapisu i komunikatów eksportu do danego formatu."""
        return tr(
            "export.dialog.as_anonymized" if anonymize else "export.dialog.as",
            format=exporter.short_name,
        )

    def _export_document(
        self,
        document: Document,
        exporter: Exporter,
        anonymize: bool,
        names: tuple[NameEntry, ...],
    ) -> ExportDocument:
        """Model wyjścia; przy anonimizacji z pseudonimami nazw ``names``."""
        anchors = self._sources.anchors() if exporter.timed else ()
        if anonymize:
            document, anchors = pseudonymize(document, anchors, names)
        return build_export_document(
            document,
            self._sources.fields(),
            anonymize,
            anchors,
            self._sources.audio_path(),
            self._sources.comments() if exporter.key == DOCX else (),
        )

    def _review_anonymized(self, document: Document) -> tuple[NameEntry, ...] | None:
        """Nazwy własne do zamiany przed eksportem anonimizowanym (#125).

        Okno pokazuje też pola metryczki, które zostaną w pliku; None -
        użytkownik anulował eksport.
        """
        fields = self._sources.fields()
        kept = [
            field.display_label
            for field, _value in export_items(document.metadata, fields, anonymize=True)
        ]
        if self._sources.pseudonyms is None:
            return () if confirm_anonymized_export(self._parent, kept) else None
        personal = [
            document.metadata.get(field.key, "") for field in fields if field.personal
        ]
        return self._sources.pseudonyms(
            document.text, [*personal, document.author], kept
        )

    def highlight(
        self,
        document: ExportDocument,
        exporter: Exporter,
        parts: tuple[PartOfSpeech, ...],
    ) -> ExportDocument:
        """Dokument z tłem słów wybranych części mowy (gdy format je zna)."""
        if not parts or OPTION_PARTS_OF_SPEECH not in exporter.options:
            return document
        tagger = self._sources.pos_tagger()
        if tagger is None:
            return document
        return with_highlights(
            document,
            [
                (start, end, paper_color(part))
                for start, end, part in tagger.spans(document.text, parts)
            ],
        )

    def _default_name(self, document: Document, anonymize: bool, suffix: str) -> str:
        base = signature_file_stem(document.metadata) or tr(
            "export.default_name",
            date=self._date().toString("yyyy-MM-dd"),
        )
        anonymized = tr("export.anonymized_suffix") if anonymize else ""
        return f"{base}{anonymized}{suffix}"
