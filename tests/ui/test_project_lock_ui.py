"""Blokada projektu na wspólnym folderze i kopie konfliktowe (zgłoszenie #126)."""

from __future__ import annotations

from dataclasses import replace
from datetime import datetime
from pathlib import Path

import pytest
from PySide6.QtWidgets import QMessageBox

from transkryptor.document.project import ProjectState, load_project, save_project
from transkryptor.document.project.sharing import (
    lock_path,
    own_lock,
    read_lock,
    write_lock,
)
from transkryptor.settings import ProjectSettings
from transkryptor.ui.main_window import MainWindow


@pytest.fixture
def window(add_window) -> MainWindow:
    return add_window(MainWindow())


def click(monkeypatch, label: str | None) -> list[tuple[str, str]]:
    """``QMessageBox.exec`` klika przycisk o tekście ``label`` (None - zamyka)."""
    shown: list[tuple[str, str]] = []

    def fake_exec(box: QMessageBox) -> int:
        shown.append((box.windowTitle(), box.text()))
        for button in box.buttons():
            if label is not None and button.text() == label:
                button.click()
        return 0

    monkeypatch.setattr(QMessageBox, "exec", fake_exec)
    return shown


def _project(tmp_path: Path, text: str = "tekst") -> Path:
    path = tmp_path / "wywiad.transkr"
    save_project(ProjectState(text=text), path)
    return path


def _lock_by_someone_else(path: Path) -> None:
    other = replace(own_lock(datetime.now()), user="anna", host="LAB-3", pid=4242)
    write_lock(path, other)


def test_open_and_new_document_manage_the_lock(window, tmp_path) -> None:
    path = _project(tmp_path)
    assert window.session.open_project(path, confirm=False)
    lock = read_lock(path)
    assert lock is not None and lock.pid == own_lock(datetime.now()).pid
    window.document.mark_saved()
    window.document.mark_exported()
    window.session.new_document(confirm=False)
    assert not lock_path(path).exists()


def test_project_locked_by_someone_else_asks_before_opening(
    window, tmp_path, monkeypatch
) -> None:
    path = _project(tmp_path)
    _lock_by_someone_else(path)
    shown = click(monkeypatch, None)
    assert not window.session.open_project(path, confirm=False)
    ((title, text),) = shown
    assert title == "Projekt jest otwarty"
    assert "anna (komputer LAB-3)" in text
    click(monkeypatch, "Otwórz mimo to")
    assert window.session.open_project(path, confirm=False)
    lock = read_lock(path)
    assert lock is not None and lock.host == "LAB-3"  # cudzej nie przejmuje


def test_disabled_setting_skips_lock_files(window, tmp_path, monkeypatch) -> None:
    window.settings_store.save(
        replace(
            window.settings_store.current, project=ProjectSettings(lock_files=False)
        )
    )
    path = _project(tmp_path)
    _lock_by_someone_else(path)
    shown = click(monkeypatch, None)
    assert window.session.open_project(path, confirm=False)
    assert not shown


def test_save_after_change_on_disk_offers_a_copy(window, tmp_path, monkeypatch) -> None:
    path = _project(tmp_path)
    assert window.session.open_project(path, confirm=False)
    window.editor.setPlainText("moja wersja")
    save_project(ProjectState(text="wersja kolegi z dłuższym tekstem"), path)
    shown = click(monkeypatch, "Zapisz kopię")
    assert window.session.save_project()
    assert shown[0][0] == "Plik projektu zmienił się na dysku"
    copy = window.session.project_path
    assert copy is not None and copy != path and "kopia" in copy.name
    assert load_project(path).text == "wersja kolegi z dłuższym tekstem"
    assert load_project(copy).text == "moja wersja"
    # Kolejny zapis kopii nie pyta ponownie.
    shown.clear()
    assert window.session.save_project()
    assert not shown


def test_save_after_change_on_disk_can_overwrite_or_cancel(
    window, tmp_path, monkeypatch
) -> None:
    path = _project(tmp_path)
    assert window.session.open_project(path, confirm=False)
    window.editor.setPlainText("moja wersja")
    save_project(ProjectState(text="wersja kolegi z dłuższym tekstem"), path)
    click(monkeypatch, None)
    assert not window.session.save_project()
    assert load_project(path).text == "wersja kolegi z dłuższym tekstem"
    click(monkeypatch, "Nadpisz")
    assert window.session.save_project()
    assert load_project(path).text == "moja wersja"


def test_own_saves_do_not_ask(window, tmp_path, monkeypatch) -> None:
    path = _project(tmp_path)
    assert window.session.open_project(path, confirm=False)
    shown = click(monkeypatch, None)
    for text in ("pierwsza", "druga zmiana"):
        window.editor.setPlainText(text)
        assert window.session.save_project()
    assert not shown


def test_conflict_copies_are_offered_for_comparison(
    window, tmp_path, monkeypatch
) -> None:
    path = _project(tmp_path)
    copy = tmp_path / "wywiad (conflicted copy 2026-12-04 101500).transkr"
    save_project(ProjectState(text="tekst z kopii"), copy)
    compared: list[Path] = []
    monkeypatch.setattr(window.compare, "compare_with", compared.append)
    shown = click(monkeypatch, "Porównaj z najnowszą")
    assert window.session.open_project(path, confirm=False)
    ((title, text),) = shown
    assert title == "Kopie konfliktowe projektu" and copy.name in text
    assert compared == [copy]


def _open_read_only(window, path: Path, monkeypatch) -> None:
    _lock_by_someone_else(path)
    click(monkeypatch, "Otwórz tylko do odczytu")
    assert window.session.open_project(path, confirm=False)


def test_locked_project_opens_read_only(window, tmp_path, monkeypatch) -> None:
    path = _project(tmp_path)
    _open_read_only(window, path, monkeypatch)
    assert window.project_lock.read_only
    assert window.editor.isReadOnly()
    assert "[tylko do odczytu]" in window.windowTitle()
    assert not window.read_only_banner.isHidden()
    assert "anna (komputer LAB-3)" in window.read_only_banner.label.text()
    lock = read_lock(path)
    assert lock is not None and lock.host == "LAB-3"


def test_read_only_save_goes_to_a_copy(window, tmp_path, monkeypatch) -> None:
    path = _project(tmp_path)
    _open_read_only(window, path, monkeypatch)
    window.editor.setPlainText("moja wersja")
    shown = click(monkeypatch, None)
    assert not window.session.save_project()
    assert shown[0][0] == "Projekt otwarty tylko do odczytu"
    click(monkeypatch, "Zapisz kopię")
    assert window.session.save_project()
    copy = window.session.project_path
    assert copy is not None and copy != path and "kopia" in copy.name
    assert load_project(path).text == "tekst"
    assert load_project(copy).text == "moja wersja"
    # Kopia jest już własnym projektem: edycja i własna blokada.
    assert not window.project_lock.read_only
    assert not window.editor.isReadOnly()
    assert window.read_only_banner.isHidden()
    copy_lock = read_lock(copy)
    assert copy_lock is not None and copy_lock.host != "LAB-3"


def test_edit_anyway_leaves_the_foreign_lock(window, tmp_path, monkeypatch) -> None:
    path = _project(tmp_path)
    _open_read_only(window, path, monkeypatch)
    window.read_only_banner.edit_button.click()
    assert not window.project_lock.read_only
    assert not window.editor.isReadOnly()
    assert "[tylko do odczytu]" not in window.windowTitle()
    lock = read_lock(path)
    assert lock is not None and lock.host == "LAB-3"


def test_freed_lock_offers_reload(window, tmp_path, monkeypatch) -> None:
    path = _project(tmp_path)
    _open_read_only(window, path, monkeypatch)
    window.project_lock.refresh()
    assert window.read_only_banner.reload_button.isHidden()
    lock_path(path).unlink()
    save_project(ProjectState(text="wersja kolegi"), path)
    window.project_lock.refresh()
    assert not window.read_only_banner.reload_button.isHidden()
    window.read_only_banner.reload_button.click()
    assert window.document.text == "wersja kolegi"
    assert not window.project_lock.read_only
    reopened = read_lock(path)
    assert reopened is not None and reopened.host != "LAB-3"


def test_compare_keeps_read_only(window, tmp_path, monkeypatch) -> None:
    path = _project(tmp_path)
    other = tmp_path / "inna.transkr"
    save_project(ProjectState(text="inny tekst"), other)
    _open_read_only(window, path, monkeypatch)
    assert window.compare.compare_with(other)
    window.compare.finish()
    assert window.editor.isReadOnly()
