"""Wspólne zaplecze zakładek okna „Korpus”: folder, praca w tle i zapis tabel."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Protocol

from transkryptor.corpus.catalog import Table, save_table
from transkryptor.corpus.projects import CorpusProject
from transkryptor.document.metadata import MetadataField
from transkryptor.errors import AppError
from transkryptor.i18n import tr
from transkryptor.ui.corpus_task import Progress


class CorpusContext(Protocol):
    """Okno korpusu widziane z zakładki (``CorpusDialog``)."""

    @property
    def folder(self) -> Path | None: ...

    @property
    def projects(self) -> tuple[CorpusProject, ...]: ...

    @property
    def scanned(self) -> bool:
        """Folder został przeczytany (są wyniki skanu, choćby puste)."""
        ...

    def current_project(self) -> CorpusProject: ...

    def fields(self) -> tuple[MetadataField, ...]: ...

    def run[T](
        self, title: str, work: Callable[[Progress], T], done: Callable[[T], None]
    ) -> bool: ...

    def set_status(self, text: str) -> None: ...

    def ask_path(self, default_name: str, suffix: str) -> Path | None:
        """Ścieżka zapisu eksportu (domyślnie w folderze korpusu)."""
        ...

    def export_error(self, error: AppError) -> None: ...


def save_corpus_table(
    context: CorpusContext, table: Table, default_name: str, suffix: str
) -> None:
    """Zapisuje tabelę wyników do pliku wskazanego przez użytkownika."""
    path = context.ask_path(default_name, suffix)
    if path is None:
        return
    try:
        save_table(table, path)
    except AppError as error:
        context.export_error(error)
        return
    context.set_status(tr("corpus.export.done", name=path.name))
