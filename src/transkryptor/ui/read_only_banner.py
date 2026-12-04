"""Baner trybu tylko do odczytu w pasku stanu (zgłoszenie #126).

Projekt otwarty tylko do odczytu („Otwórz tylko do odczytu” przy cudzej
blokadzie) pokazuje, kto ma go otwartego, i przycisk „Edytuj mimo to”.
Gdy ta osoba zamknie projekt, baner proponuje wczytanie najnowszej wersji
z dysku. Edytor jest wtedy tylko do odczytu, a zapis idzie do kopii obok
(``ui/project_lock_controller.py``).
"""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QWidget

from transkryptor.i18n import tr
from transkryptor.ui.project_lock_controller import lock_owner_text
from transkryptor.ui.theme import set_props

if TYPE_CHECKING:
    from transkryptor.ui.main_window import MainWindow


class ReadOnlyBanner(QWidget):
    """Napis trybu tylko do odczytu z przyciskami edycji i ponownego wczytania."""

    def __init__(self) -> None:
        super().__init__()
        self.setObjectName("read_only_banner")
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self.label = QLabel()
        self.label.setTextFormat(Qt.TextFormat.PlainText)
        set_props(self.label, role="status", tone="warning")
        self.edit_button = QPushButton(tr("project_lock.read_only.edit"))
        self.edit_button.setToolTip(tr("project_lock.read_only.edit.tooltip"))
        self.reload_button = QPushButton(tr("project_lock.read_only.reload"))
        set_props(self.reload_button, variant="primary")
        for widget in (self.label, self.edit_button, self.reload_button):
            layout.addWidget(widget)
        self.setVisible(False)

    def show_locked(self, owner: str) -> None:
        self.label.setText(tr("project_lock.read_only.banner", owner=owner))
        self.reload_button.setVisible(False)
        self.setVisible(True)

    def show_freed(self, name: str) -> None:
        self.label.setText(tr("project_lock.read_only.freed", name=name))
        self.reload_button.setVisible(True)
        self.setVisible(True)


def connect_read_only(window: MainWindow) -> ReadOnlyBanner:
    """Tryb tylko do odczytu: edytor, baner, tytuł okna i porównanie."""
    lock = window.project_lock
    banner = ReadOnlyBanner()
    window.statusBar().addPermanentWidget(banner)
    compare = window.compare
    compare.keep_read_only = lambda: lock.read_only

    def on_changed(read_only: bool) -> None:
        window.editor.setReadOnly(read_only or compare.active)
        if read_only:
            owner = lock.owner
            banner.show_locked(
                lock_owner_text(owner, datetime.now())
                if owner is not None
                else tr("project_lock.unknown_user")
            )
        else:
            banner.setVisible(False)
        window.update_title()

    def on_freed() -> None:
        if lock.project is not None:
            banner.show_freed(lock.project.name)

    def reload() -> None:
        if lock.project is not None:
            window.session.open_project(lock.project)

    lock.read_only_changed.connect(on_changed)
    lock.lock_freed.connect(on_freed)
    banner.edit_button.clicked.connect(lock.edit_anyway)
    banner.reload_button.clicked.connect(reload)
    return banner
