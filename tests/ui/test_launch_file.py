"""Plik podany przy uruchomieniu programu (zgłoszenie #117)."""

from pathlib import Path

import pytest

from transkryptor.document.project import ProjectState, save_project
from transkryptor.ui.launch_file import open_launch_file
from transkryptor.ui.main_window import MainWindow


@pytest.fixture
def window(add_window) -> MainWindow:
    return add_window(MainWindow())


def test_opens_a_project(window, tmp_path: Path) -> None:
    path = tmp_path / "wywiad.transkr"
    save_project(ProjectState(text="Ala ma kota"), path)
    assert open_launch_file(window, path)
    assert window.editor.plain_text() == "Ala ma kota"


def test_missing_and_unknown_files_are_reported(window, tmp_path: Path) -> None:
    assert not open_launch_file(window, tmp_path / "brak.transkr")
    assert "brak.transkr" in window.statusBar().currentMessage()
    other = tmp_path / "notatki.txt"
    other.write_text("x", encoding="utf-8")
    assert not open_launch_file(window, other)
    assert "notatki.txt" in window.statusBar().currentMessage()
