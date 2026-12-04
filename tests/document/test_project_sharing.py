"""Projekt na wspólnym folderze: blokada, stempel pliku i kopie konfliktowe (#126)."""

from __future__ import annotations

import os
import socket
from dataclasses import replace
from datetime import datetime, timedelta
from pathlib import Path

from transkryptor.document.project.sharing import (
    STALE_S,
    conflict_copies,
    file_stamp,
    foreign_lock,
    is_own,
    is_stale,
    lock_path,
    own_lock,
    process_alive,
    read_lock,
    refreshed,
    release_lock,
    write_lock,
)

NOW = datetime(2026, 12, 4, 10, 15).astimezone()


def _other(now: datetime = NOW, host: str = "LAB-3", pid: int = 4242):
    return replace(own_lock(now), user="anna", host=host, pid=pid)


def test_lock_round_trip_and_ownership(tmp_path: Path) -> None:
    project = tmp_path / "wywiad.transkr"
    lock = own_lock(NOW)
    write_lock(project, lock)
    assert lock_path(project).name == "wywiad.transkr.lock"
    assert read_lock(project) == lock
    assert is_own(lock)
    assert foreign_lock(project, NOW) is None  # własna blokada nie ostrzega
    release_lock(project)
    assert not lock_path(project).exists()


def test_foreign_lock_warns_until_stale(tmp_path: Path) -> None:
    project = tmp_path / "wywiad.transkr"
    other = _other()
    write_lock(project, other)
    assert foreign_lock(project, NOW + timedelta(minutes=10)) == other
    late = NOW + timedelta(seconds=STALE_S + 60)
    assert foreign_lock(project, late) is None
    refreshed_lock = refreshed(other, late)
    write_lock(project, refreshed_lock)
    assert foreign_lock(project, late) == refreshed_lock
    release_lock(project)  # cudzej blokady nie usuwa
    assert lock_path(project).exists()


def test_lock_of_a_dead_process_on_this_computer_is_stale() -> None:
    dead = _other(host=socket.gethostname(), pid=2**22 + 12345)
    assert not process_alive(dead.pid)
    assert is_stale(dead, NOW)
    alive = _other(host=socket.gethostname(), pid=os.getppid())
    assert not is_stale(alive, NOW)


def test_unreadable_lock_is_ignored(tmp_path: Path) -> None:
    project = tmp_path / "wywiad.transkr"
    lock_path(project).write_text("{zepsuty", encoding="utf-8")
    assert read_lock(project) is None
    assert foreign_lock(project, NOW) is None


def test_file_stamp_changes_with_content(tmp_path: Path) -> None:
    project = tmp_path / "wywiad.transkr"
    assert file_stamp(project) is None
    project.write_text("a", encoding="utf-8")
    first = file_stamp(project)
    project.write_text("ab", encoding="utf-8")
    assert file_stamp(project) != first


def test_conflict_copies_of_sync_clients(tmp_path: Path) -> None:
    project = tmp_path / "wywiad.transkr"
    names = [
        "wywiad (conflicted copy 2026-12-04 101500).transkr",  # Nextcloud
        "wywiad (Anna's conflicted copy 2026-12-04).transkr",  # Dropbox
        "wywiad_conflict-20261204-101500.transkr",  # ownCloud
        "wywiad.sync-conflict-20261204-101500-ABCDEFG.transkr",  # Syncthing
    ]
    for name in [project.name, *names, "wywiad 2.transkr", "inny (conflict).transkr"]:
        (tmp_path / name).write_text("{}", encoding="utf-8")
    (tmp_path / "wywiad (conflict).docx").write_text("", encoding="utf-8")
    assert sorted(path.name for path in conflict_copies(project)) == sorted(names)
    assert conflict_copies(tmp_path / "brak" / "x.transkr") == []
