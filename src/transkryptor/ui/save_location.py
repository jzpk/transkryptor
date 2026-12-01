"""Wspólny folder zapisu projektów, eksportów i paczek.

Bez niego okna zapisu startowały w różnych miejscach: projekt obok
nagrania, eksport w katalogu bieżącym procesu (zwykle katalogu programu),
a wybrany ręcznie folder nie był zapamiętywany. Teraz:

- folder wybrany przez użytkownika (w ustawieniach albo w oknie zapisu)
  jest nadrzędny: wszystkie okna zapisu startują w nim, także dla projektu
  otwartego z innego miejsca;
- dopóki użytkownik nie wybrał folderu, eksport i paczka zapisanego
  projektu startują obok niego, a bez pliku projektu - w folderze
  domyślnym ``Dokumenty/Transkryptor``. Okno zapisu tworzy go na czas
  wyboru pliku i usuwa, gdy po zamknięciu okna został pusty (anulowano albo
  zapisano gdzie indziej); okna otwierania startują wtedy w Dokumentach.
"""

from __future__ import annotations

import logging
import os
from collections.abc import Callable
from contextlib import suppress
from dataclasses import replace
from pathlib import Path

from PySide6.QtCore import QStandardPaths
from PySide6.QtWidgets import QWidget

from transkryptor.ui.file_dialogs import ask_save_path
from transkryptor.ui.settings_store import SettingsStore

logger = logging.getLogger(__name__)

DEFAULT_FOLDER_NAME = "Transkryptor"


def default_save_dir() -> Path:
    """Folder ``Transkryptor`` w Dokumentach (bez nich - w katalogu domowym).

    Testy podmieniają tę funkcję w ``tests/conftest.py`` - nie mogą tworzyć
    folderów w Dokumentach dewelopera.
    """
    documents = QStandardPaths.writableLocation(
        QStandardPaths.StandardLocation.DocumentsLocation
    )
    base = Path(documents) if documents else Path.home()
    return base / DEFAULT_FOLDER_NAME


class SaveLocation:
    """Folder, w którym startują okna zapisu i otwierania plików pracy."""

    def __init__(
        self,
        settings_store: SettingsStore,
        project_path: Callable[[], Path | None] = lambda: None,
    ) -> None:
        self._settings_store = settings_store
        self._project_path = project_path

    def chosen(self) -> Path | None:
        """Folder wybrany przez użytkownika; None - brak wyboru albo usunięty."""
        chosen = self._settings_store.current.project.save_dir.strip()
        if chosen and Path(chosen).is_dir():
            return Path(chosen)
        return None

    def start_dir(self) -> str:
        """Folder startowy okna: wybrany, obok zapisanego projektu albo domyślny.

        Nieistniejącego folderu domyślnego nie tworzy - okno otwierania
        startuje wtedy w folderze nadrzędnym (Dokumentach).
        """
        chosen = self.chosen()
        if chosen is not None:
            return str(chosen)
        project = self._project_path()
        if project is not None and project.parent.is_dir():
            return str(project.parent)
        folder = default_save_dir()
        for candidate in (folder, folder.parent):
            if candidate.is_dir():
                return str(candidate)
        return str(Path.home())

    def ask(
        self,
        parent: QWidget,
        title: str,
        name: str,
        file_filter: str,
        suffix: str,
    ) -> Path | None:
        """Okno zapisu pliku ``name`` w folderze startowym; zapamiętuje wybór."""
        created = self._create_default_folder()
        default = str(Path(self.start_dir()) / Path(name).name)
        path = None
        try:
            path = ask_save_path(parent, title, default, file_filter, suffix)
        finally:
            # Plik w nowym folderze dopiero powstanie - folder zostaje.
            if created is not None and (path is None or path.parent != created):
                _remove_if_empty(created)
        # Folderu bez prawa zapisu nie zapamiętuje - zapis i tak się nie uda,
        # a kolejne okno nie powinno znów w nim startować.
        if path is not None and os.access(path.parent, os.W_OK):
            self.remember(path)
        return path

    def _create_default_folder(self) -> Path | None:
        """Tworzy folder domyślny na czas okna zapisu; zwraca go, gdy powstał."""
        if self.chosen() is not None or self._project_path() is not None:
            return None
        folder = default_save_dir()
        if folder.is_dir():
            return None
        try:
            folder.mkdir(parents=True)
        except OSError:
            logger.warning("Save folder could not be created", exc_info=True)
            return None
        return folder

    def remember(self, path: Path) -> None:
        """Folder pliku ``path`` staje się folderem zapisu.

        Zapis w folderze domyślnym czyści wybór - pole w ustawieniach zostaje
        puste, a folder domyślny i dalej projekt wyznaczają miejsce.
        """
        folder = "" if path.parent == default_save_dir() else str(path.parent)
        current = self._settings_store.current
        if current.project.save_dir == folder:
            return
        self._settings_store.save(
            replace(current, project=replace(current.project, save_dir=folder))
        )


def _remove_if_empty(folder: Path) -> None:
    """Usuwa folder utworzony dla okna zapisu, gdy nic w nim nie zapisano."""
    with suppress(OSError):
        folder.rmdir()  # tylko pusty
