"""Plik podany przy uruchomieniu: z wiersza poleceń albo „Otwórz za pomocą”.

Menedżer plików przekazuje ścieżkę jako argument (``Exec=transkryptor %F``
w pliku ``.desktop``). Projekt ``.transkr`` i paczka ``.tkpack`` otwierają
się jak z menu „Otwórz”, a nagranie jest wczytywane jak przez „Wczytaj
nagranie”. Plik otwiera się dopiero po komunikatach startowych o
odzyskaniu pracy (``__main__.open_main_window``), więc pytanie o
niezapisane zmiany dotyczy już odzyskanej pracy.
"""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

from transkryptor.audio.formats import is_audio
from transkryptor.document.pack import PACK_SUFFIX
from transkryptor.document.project import PROJECT_SUFFIX
from transkryptor.i18n import tr

if TYPE_CHECKING:
    from transkryptor.ui.main_window import MainWindow


def open_launch_file(window: MainWindow, path: Path) -> bool:
    """Otwiera plik według rozszerzenia; False - brak pliku albo nieznany typ."""
    if not path.is_file():
        window.show_status(tr("launch.not_found", name=path.name))
        return False
    suffix = path.suffix.lower()
    if suffix == PROJECT_SUFFIX:
        return window.session.open_project(path)
    if suffix == PACK_SUFFIX:
        return window.packs.open_pack(path)
    if is_audio(path):
        window.session.import_audio(str(path))
        return True
    window.show_status(tr("launch.unsupported", name=path.name))
    return False
