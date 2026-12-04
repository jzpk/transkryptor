"""Projekt na wspólnym folderze: blokada, zmiany na dysku, kopie konfliktowe.

Zespoły trzymają projekty w folderach synchronizowanych (Nextcloud,
OneDrive, Dropbox, Syncthing) albo na dysku sieciowym (zgłoszenie #126).

- **Blokada** to plik ``<projekt>.transkr.lock`` obok projektu (JSON: kto,
  na którym komputerze, proces, od kiedy, ostatnie odświeżenie). Nazwa
  jest zwykła, nie ukryta: klienty synchronizacji pomijają często pliki
  ukryte i ``.~lock.*``, a blokada musi dotrzeć do innych osób. Otwarty
  projekt odświeża ją co ``REFRESH_S``; blokada bez odświeżenia dłużej niż
  ``STALE_S`` albo procesu, który już nie działa na tym komputerze, jest
  nieaktualna (awaria, uśpiony laptop) i można ją przejąć.
- **Stempel pliku** (czas modyfikacji i rozmiar) pozwala sprawdzić przed
  zapisem, czy projekt zmienił się na dysku od otwarcia lub zapisu.
- **Kopie konfliktowe** to pliki projektu tworzone przez klienty
  synchronizacji przy równoczesnej zmianie, np. ``wywiad (conflicted copy
  2026-12-04 101500).transkr`` (Nextcloud, ownCloud, Dropbox) albo
  ``wywiad.sync-conflict-20261204-101500-ABCDEF.transkr`` (Syncthing).
"""

from __future__ import annotations

import getpass
import json
import os
import socket
import sys
from dataclasses import asdict, dataclass, replace
from datetime import datetime, timedelta
from pathlib import Path

from transkryptor.document.project.model import PROJECT_SUFFIX
from transkryptor.fileio import write_atomic

LOCK_SUFFIX = ".lock"
# Odświeżanie blokady otwartego projektu i wiek, po którym jest nieaktualna.
REFRESH_S = 5 * 60
STALE_S = 30 * 60
# Fragment nazwy kopii konfliktowej (w każdym obsługiwanym kliencie).
CONFLICT_MARK = "conflict"


@dataclass(frozen=True)
class ProjectLock:
    """Właściciel blokady; czasy jako ISO 8601 w czasie lokalnym z offsetem."""

    user: str
    host: str
    pid: int
    opened_at: str
    updated_at: str

    @property
    def opened(self) -> datetime | None:
        return _parse_time(self.opened_at)

    @property
    def updated(self) -> datetime | None:
        return _parse_time(self.updated_at)


# Stempel pliku: (czas modyfikacji w ns, rozmiar) albo None - brak pliku.
FileStamp = tuple[int, int] | None


def lock_path(project: Path) -> Path:
    return project.with_name(project.name + LOCK_SUFFIX)


def _user() -> str:
    try:
        return getpass.getuser()
    except (KeyError, OSError):  # brak wpisu użytkownika (np. kontener)
        return ""


def _parse_time(value: str) -> datetime | None:
    try:
        return datetime.fromisoformat(value)
    except ValueError:
        return None


def own_lock(now: datetime) -> ProjectLock:
    """Blokada bieżącego procesu założona w chwili ``now``."""
    stamp = now.astimezone().isoformat(timespec="seconds")
    return ProjectLock(_user(), socket.gethostname(), os.getpid(), stamp, stamp)


def refreshed(lock: ProjectLock, now: datetime) -> ProjectLock:
    return replace(lock, updated_at=now.astimezone().isoformat(timespec="seconds"))


def read_lock(project: Path) -> ProjectLock | None:
    """Blokada projektu albo None (brak pliku albo nieczytelny)."""
    try:
        data = json.loads(lock_path(project).read_text(encoding="utf-8"))
        return ProjectLock(
            user=str(data["user"]),
            host=str(data["host"]),
            pid=int(data["pid"]),
            opened_at=str(data["opened_at"]),
            updated_at=str(data["updated_at"]),
        )
    except (OSError, ValueError, KeyError, TypeError):
        return None


def write_lock(project: Path, lock: ProjectLock) -> None:
    """Zapisuje blokadę; ``OSError`` (np. folder tylko do odczytu) przechodzi dalej."""
    payload = json.dumps(asdict(lock), ensure_ascii=False, indent=1)
    write_atomic(lock_path(project), payload.encode("utf-8"))


def is_own(lock: ProjectLock) -> bool:
    """Czy blokadę założył ten proces."""
    return lock.host == socket.gethostname() and lock.pid == os.getpid()


def process_alive(pid: int) -> bool:
    """Czy proces o ``pid`` działa na tym komputerze (w razie wątpliwości - tak)."""
    if pid <= 0:
        return False
    if sys.platform == "win32":
        return _windows_process_alive(pid)
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except OSError:  # np. brak uprawnień - proces istnieje
        return True
    return True


def _windows_process_alive(pid: int) -> bool:
    # ``os.kill`` w Windows kończy proces, więc pytamy o uchwyt.
    import ctypes

    query_limited_information = 0x1000
    still_active = 259
    kernel32 = ctypes.windll.kernel32  # type: ignore[attr-defined]  # tylko Windows
    handle = kernel32.OpenProcess(query_limited_information, False, pid)
    if not handle:
        return False
    try:
        code = ctypes.c_ulong()
        if not kernel32.GetExitCodeProcess(handle, ctypes.byref(code)):
            return True
        return bool(code.value == still_active)
    finally:
        kernel32.CloseHandle(handle)


def is_stale(lock: ProjectLock, now: datetime) -> bool:
    """Blokada porzucona: proces nie działa na tym komputerze albo dawno
    nieodświeżana (czas w przyszłości też - zegary komputerów się różnią,
    ale nie o godziny)."""
    if lock.host == socket.gethostname() and not process_alive(lock.pid):
        return True
    updated = lock.updated
    if updated is None:
        return True
    if updated.tzinfo is None:
        updated = updated.astimezone()
    age = now.astimezone() - updated
    return age > timedelta(seconds=STALE_S) or age < -timedelta(seconds=STALE_S)


def foreign_lock(project: Path, now: datetime) -> ProjectLock | None:
    """Aktualna blokada innej osoby albo innego okna programu; inaczej None."""
    lock = read_lock(project)
    if lock is None or is_own(lock) or is_stale(lock, now):
        return None
    return lock


def release_lock(project: Path) -> None:
    """Usuwa blokadę, jeśli należy do tego procesu (cudzej nie rusza)."""
    lock = read_lock(project)
    if lock is not None and is_own(lock):
        lock_path(project).unlink(missing_ok=True)


def file_stamp(path: Path) -> FileStamp:
    try:
        stat = path.stat()
    except OSError:
        return None
    return stat.st_mtime_ns, stat.st_size


def conflict_copies(project: Path) -> list[Path]:
    """Kopie konfliktowe projektu w jego folderze, od najnowszej."""
    stem = project.name.removesuffix(PROJECT_SUFFIX)
    try:
        siblings = list(project.parent.iterdir())
    except OSError:
        return []
    copies = [
        path
        for path in siblings
        if path != project
        and path.name.endswith(PROJECT_SUFFIX)
        and path.name.startswith(stem)
        and CONFLICT_MARK in path.name[len(stem) :].lower()
        and path.is_file()
    ]
    return sorted(copies, key=lambda path: file_stamp(path) or (0, 0), reverse=True)
