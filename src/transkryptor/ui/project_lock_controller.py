"""Bezpieczna praca na wspólnym folderze (zgłoszenie #126).

Kontroler zakłada blokadę otwartego projektu (``document/project/sharing.py``)
i odświeża ją, dopóki projekt jest otwarty. Sesja pyta go:

- przed otwarciem (``confirm_open``) - czy projekt ma otwarty ktoś inny;
  można go wtedy otworzyć tylko do odczytu (zapis idzie do kopii obok),
- przed zapisem (``confirm_write``) - czy plik zmienił się na dysku od
  otwarcia lub ostatniego zapisu; można wtedy zapisać kopię obok.

Po otwarciu projektu kontroler szuka kopii konfliktowych z klientów
synchronizacji i proponuje porównanie z najnowszą („Porównaj z…”).
W trybie tylko do odczytu kontroler sprawdza co ``REFRESH_S``, czy ta
osoba zamknęła projekt (sygnał ``lock_freed``), żeby zaproponować
wczytanie najnowszej wersji. Błąd zapisu blokady (np. folder tylko do odczytu) nie przerywa pracy.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from datetime import datetime
from pathlib import Path
from typing import TYPE_CHECKING

from PySide6.QtCore import QObject, QTimer, Signal
from PySide6.QtWidgets import QMessageBox, QWidget

from transkryptor.document.project import PROJECT_SUFFIX
from transkryptor.document.project.sharing import (
    REFRESH_S,
    FileStamp,
    ProjectLock,
    conflict_copies,
    file_stamp,
    foreign_lock,
    is_own,
    own_lock,
    read_lock,
    refreshed,
    release_lock,
    write_lock,
)
from transkryptor.i18n import tr

if TYPE_CHECKING:
    from transkryptor.ui.session import SessionController

logger = logging.getLogger(__name__)


def lock_owner_text(lock: ProjectLock, now: datetime) -> str:
    """„Anna (komputer LAB-3) od 10:15” - dzień tylko, gdy nie dziś."""
    opened = lock.opened
    if opened is None:
        since = "?"
    else:
        local = opened.astimezone()
        same_day = local.date() == now.astimezone().date()
        since = local.strftime("%H:%M" if same_day else "%Y-%m-%d %H:%M")
    return tr(
        "project_lock.owner",
        user=lock.user or tr("project_lock.unknown_user"),
        host=lock.host,
        since=since,
    )


def copy_path(project: Path, now: datetime) -> Path:
    """Wolna nazwa kopii obok projektu: ``nazwa (kopia 2026-12-04 1015).transkr``."""
    stem = project.name.removesuffix(PROJECT_SUFFIX)
    base = f"{stem} ({tr('project_lock.copy_name')} {now:%Y-%m-%d %H%M})"
    candidate = project.with_name(base + PROJECT_SUFFIX)
    number = 2
    while candidate.exists():
        candidate = project.with_name(f"{base} {number}{PROJECT_SUFFIX}")
        number += 1
    return candidate


class ProjectLockController(QObject):
    """Blokada otwartego projektu, kontrola zapisu i kopie konfliktowe."""

    # Zmiana trybu tylko do odczytu (edytor, baner, tytuł okna).
    read_only_changed = Signal(bool)
    # Projekt otwarty tylko do odczytu nie ma już cudzej blokady.
    lock_freed = Signal()

    def __init__(
        self,
        parent: QWidget,
        enabled: Callable[[], bool],
        compare_with: Callable[[Path], object],
        clock: Callable[[], datetime] = datetime.now,
    ) -> None:
        """``enabled`` - ustawienie ``project.lock_files``; ``compare_with``
        otwiera porównanie z plikiem („Porównaj z…”)."""
        super().__init__(parent)
        self._parent = parent
        self._enabled = enabled
        self._compare_with = compare_with
        self._clock = clock
        self._project: Path | None = None
        self._stamp: FileStamp = None
        self._lock: ProjectLock | None = None
        self._read_only = False
        self._pending_read_only: Path | None = None
        # Ponowne otwarcie bieżącego projektu (np. „Wczytaj ponownie”).
        self._reopening: Path | None = None
        self.owner: ProjectLock | None = None
        self.timer = QTimer(self)
        self.timer.setInterval(REFRESH_S * 1000)
        self.timer.timeout.connect(self.refresh)

    @property
    def project(self) -> Path | None:
        """Projekt, którego zmiany na dysku śledzi kontroler."""
        return self._project

    @property
    def read_only(self) -> bool:
        """Bieżący projekt otwarty tylko do odczytu (ma go otwarty ktoś inny)."""
        return self._read_only

    # --- pytania sesji ---------------------------------------------------------

    def confirm_open(self, path: Path) -> bool:
        """Przed otwarciem: ostrzeżenie, gdy projekt ma otwarty ktoś inny."""
        self._reopening = path if path == self._project else None
        if not self._enabled():
            return True
        lock = foreign_lock(path, self._clock())
        if lock is None:
            return True
        box = QMessageBox(self._parent)
        box.setIcon(QMessageBox.Icon.Warning)
        box.setWindowTitle(tr("project_lock.open.title"))
        box.setText(
            tr(
                "project_lock.open.text",
                name=path.name,
                owner=lock_owner_text(lock, self._clock()),
            )
        )
        read_only = box.addButton(
            tr("project_lock.open.read_only"), QMessageBox.ButtonRole.AcceptRole
        )
        anyway = box.addButton(
            tr("project_lock.open.anyway"), QMessageBox.ButtonRole.DestructiveRole
        )
        box.addButton(QMessageBox.StandardButton.Cancel)
        box.setDefaultButton(read_only)
        box.exec()
        clicked = box.clickedButton()
        if clicked is read_only:
            self._pending_read_only = path
            return True
        return clicked is anyway

    def confirm_write(self, path: Path) -> Path | None:
        """Przed zapisem: plik docelowy (``path`` albo kopia) albo None - anuluj."""
        if path != self._project:
            if not self._enabled():
                return path
            lock = foreign_lock(path, self._clock())
            if lock is None:
                return path
            return path if self._ask_overwrite_locked(path, lock) else None
        if self._read_only:
            return self._ask_read_only_copy(path)
        if self._stamp is None or file_stamp(path) in (None, self._stamp):
            return path
        return self._ask_changed(path)

    def _ask_read_only_copy(self, path: Path) -> Path | None:
        owner = self.owner or foreign_lock(path, self._clock())
        text = tr("project_lock.read_only.save_text", name=path.name)
        if owner is not None:
            text += "\n\n" + tr(
                "project_lock.changed.locked",
                owner=lock_owner_text(owner, self._clock()),
            )
        if self._ask(
            tr("project_lock.read_only.save_title"),
            text,
            tr("project_lock.save_copy"),
        ):
            return copy_path(path, self._clock())
        return None

    def _ask_overwrite_locked(self, path: Path, lock: ProjectLock) -> bool:
        return self._ask(
            tr("project_lock.open.title"),
            tr(
                "project_lock.save_locked.text",
                name=path.name,
                owner=lock_owner_text(lock, self._clock()),
            ),
            tr("project_lock.overwrite"),
        )

    def _ask_changed(self, path: Path) -> Path | None:
        box = QMessageBox(self._parent)
        box.setIcon(QMessageBox.Icon.Warning)
        box.setWindowTitle(tr("project_lock.changed.title"))
        text = tr("project_lock.changed.text", name=path.name)
        lock = foreign_lock(path, self._clock())
        if lock is not None:
            text += "\n\n" + tr(
                "project_lock.changed.locked",
                owner=lock_owner_text(lock, self._clock()),
            )
        box.setText(text)
        copy = box.addButton(
            tr("project_lock.save_copy"), QMessageBox.ButtonRole.AcceptRole
        )
        overwrite = box.addButton(
            tr("project_lock.overwrite"), QMessageBox.ButtonRole.DestructiveRole
        )
        box.addButton(QMessageBox.StandardButton.Cancel)
        box.setDefaultButton(copy)
        box.exec()
        clicked = box.clickedButton()
        if clicked is copy:
            return copy_path(path, self._clock())
        if clicked is overwrite:
            return path
        return None

    def _ask(self, title: str, text: str, proceed_label: str) -> bool:
        box = QMessageBox(self._parent)
        box.setIcon(QMessageBox.Icon.Warning)
        box.setWindowTitle(title)
        box.setText(text)
        proceed = box.addButton(proceed_label, QMessageBox.ButtonRole.AcceptRole)
        cancel = box.addButton(QMessageBox.StandardButton.Cancel)
        box.setDefaultButton(cancel)
        box.exec()
        return box.clickedButton() is proceed

    # --- zdarzenia sesji -------------------------------------------------------

    def bind(self, session: SessionController) -> None:
        """Pytania przed otwarciem i zapisem oraz śledzenie projektu sesji."""
        session.before_open = self.confirm_open
        session.before_write = self.confirm_write
        session.events.saved.connect(lambda: self.saved(session.project_path))
        session.events.state_changed.connect(lambda: self.track(session.project_path))
        session.events.reset.connect(lambda: self.track(None))

    def track(self, path: Path | None) -> None:
        """Bieżący projekt sesji (po otwarciu, zapisie, nowym dokumencie)."""
        reopening = path is not None and path == self._reopening
        self._reopening = None
        if path == self._project and not reopening:
            return
        self.release()
        self._project = path
        self._stamp = file_stamp(path) if path is not None else None
        read_only = path is not None and path == self._pending_read_only
        self._pending_read_only = None
        if path is None:
            self._set_read_only(False)
            return
        foreign = foreign_lock(path, self._clock()) if self._enabled() else None
        self.owner = foreign if read_only else None
        self._set_read_only(read_only)
        if read_only:
            self.timer.start()
        else:
            self._take_lock(path, foreign)
        self._offer_conflict_copies(path)

    def _take_lock(self, path: Path, foreign: ProjectLock | None) -> None:
        # Aktualnej cudzej blokady („Otwórz mimo to”) nie przejmujemy - ta
        # osoba nadal pracuje, a kolejne dostaną ostrzeżenie z jej nazwą.
        if self._enabled() and foreign is None:
            self._lock = own_lock(self._clock())
            self._write(path, self._lock)
            self.timer.start()

    def edit_anyway(self) -> None:
        """Wyłącza tryb tylko do odczytu („Edytuj mimo to”)."""
        path = self._project
        if not self._read_only or path is None:
            return
        self.timer.stop()
        self.owner = None
        self._set_read_only(False)
        self._take_lock(path, foreign_lock(path, self._clock()))

    def _set_read_only(self, read_only: bool) -> None:
        if read_only != self._read_only:
            self._read_only = read_only
            self.read_only_changed.emit(read_only)

    def saved(self, path: Path | None) -> None:
        """Zapis projektu: nowy stempel pliku (zmiany są już nasze)."""
        if path is None:
            return
        if path != self._project:
            self.track(path)
        self._stamp = file_stamp(path)
        self.refresh()

    def refresh(self) -> None:
        """Odświeża własną blokadę (cudzej, przejętej w międzyczasie, nie rusza).

        W trybie tylko do odczytu sprawdza, czy cudza blokada zniknęła.
        """
        path, lock = self._project, self._lock
        if path is not None and self._read_only:
            if foreign_lock(path, self._clock()) is None:
                self.timer.stop()
                self.lock_freed.emit()
            return
        if path is None or lock is None:
            return
        current = read_lock(path)
        if current is not None and not is_own(current):
            return
        self._lock = refreshed(lock, self._clock())
        self._write(path, self._lock)

    def release(self) -> None:
        """Zwalnia blokadę bieżącego projektu (zamknięcie, inny projekt)."""
        self.timer.stop()
        if self._project is not None and self._lock is not None:
            try:
                release_lock(self._project)
            except OSError as error:
                logger.warning("Could not remove the project lock: %s", error)
        self._lock = None

    def _write(self, path: Path, lock: ProjectLock) -> None:
        try:
            write_lock(path, lock)
        except OSError as error:
            logger.warning("Could not write the project lock: %s", error)

    def _offer_conflict_copies(self, path: Path) -> None:
        copies = conflict_copies(path)
        if not copies:
            return
        box = QMessageBox(self._parent)
        box.setIcon(QMessageBox.Icon.Information)
        box.setWindowTitle(tr("project_lock.conflicts.title"))
        box.setText(
            tr(
                "project_lock.conflicts.text",
                name=path.name,
                copies="\n".join(copy.name for copy in copies),
            )
        )
        compare = box.addButton(
            tr("project_lock.conflicts.compare"), QMessageBox.ButtonRole.AcceptRole
        )
        box.addButton(QMessageBox.StandardButton.Close)
        box.exec()
        if box.clickedButton() is compare:
            self._compare_with(copies[0])
