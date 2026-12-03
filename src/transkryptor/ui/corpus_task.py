"""Praca okna „Korpus” w wątku w tle: skan folderu, wyszukiwanie, formy.

:class:`CorpusTask` to sam wątek, :class:`CorpusWork` - jego uruchamianie
z blokadą interfejsu okna.
"""

from __future__ import annotations

import threading
from collections.abc import Callable
from typing import cast

from PySide6.QtCore import QObject, QThread, QTimer, Signal
from PySide6.QtWidgets import QApplication, QWidget

from transkryptor.errors import AppError
from transkryptor.i18n import tr
from transkryptor.ui.busy_overlay import BusyOverlay, InputBlocker
from transkryptor.ui.messages import show_error

# ``progress(done, total)`` z wątku w tle; False - przerwij pracę.
Progress = Callable[[int, int], bool]
# Nakładka pojawia się dopiero po tym czasie - krótka praca nie miga.
BUSY_DELAY_MS = 150


class CorpusTask(QThread):
    """Praca w wątku w tle z postępem i przerwaniem.

    ``work`` dostaje funkcję postępu - zwraca ona False po :meth:`cancel`.
    Wynik albo wyjątek odbiera wątek UI po sygnale ``finished``.
    """

    progressed = Signal(int, int)

    def __init__(self, work: Callable[[Progress], object], parent: QObject) -> None:
        super().__init__(parent)
        self._work = work
        self._cancel = threading.Event()
        self.result: object = None
        self.error: BaseException | None = None

    @property
    def cancelled(self) -> bool:
        return self._cancel.is_set()

    def cancel(self) -> None:
        self._cancel.set()

    def run(self) -> None:
        try:
            self.result = self._work(self._progress)
        except Exception as error:  # noqa: BLE001 - przekazywany do wątku UI
            self.error = error

    def _progress(self, done: int, total: int) -> bool:
        self.progressed.emit(done, total)
        return not self._cancel.is_set()


class CorpusWork(QObject):
    """Jedna praca w tle naraz, z interfejsem okna zablokowanym do jej końca.

    Blokada to nakładka ze spinnerem nad oknem, przyciemnienie okna-rodzica
    (``cover``) i odrzucanie wejścia poza „Przerwij”. ``before_start`` (np.
    pauza odsłuchu) wywołuje się przed każdą pracą, a ``set_status`` dostaje
    komunikat o przerwaniu albo pusty tekst po udanej pracy.
    """

    def __init__(
        self,
        window: QWidget,
        before_start: Callable[[], None],
        set_status: Callable[[str], None],
    ) -> None:
        super().__init__(window)
        self._window = window
        self._before_start = before_start
        self._set_status = set_status
        self._task: CorpusTask | None = None
        self._title = ""
        self._done: Callable[[object], None] = lambda _result: None
        self._progress: tuple[int, int] | None = None
        self.overlay = BusyOverlay(window)
        self.overlay.cancel_requested.connect(self.cancel)
        parent = window.parentWidget()
        self.cover = BusyOverlay(parent, with_card=False) if parent else None
        self._blocker = InputBlocker((self.overlay.cancel_button,), window)
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(BUSY_DELAY_MS)
        self._timer.timeout.connect(self._show_busy)

    @property
    def busy(self) -> bool:
        """Trwa praca w tle (interfejs jest zablokowany)."""
        return self._task is not None

    def run[T](
        self,
        title: str,
        work: Callable[[Progress], T],
        done: Callable[[T], None],
    ) -> bool:
        """Uruchamia ``work`` w wątku, blokując interfejs do jego końca.

        Wejście (mysz, klawiatura, skróty) jest odrzucane od razu, a nakładkę
        widać po ``BUSY_DELAY_MS`` - krótka praca nie miga. Wynik trafia do
        ``done`` w wątku UI; przerwana praca nie zmienia niczego. False -
        trwa już inna praca.
        """
        if self._task is not None:
            return False
        self._before_start()
        task = CorpusTask(work, self)
        # Sloty obiektów wątku UI - wywołania z wątku w tle idą przez kolejkę.
        task.progressed.connect(self._on_progress)
        task.finished.connect(self._finish)
        self._task = task
        self._progress = None
        self._done = cast(Callable[[object], None], done)
        self._title = title
        self._blocker.start()
        self._timer.start()
        task.start()
        return True

    def _show_busy(self) -> None:
        if self._task is None:
            return
        self.overlay.start(self._title)
        if self._progress is not None:
            self.overlay.set_progress(*self._progress)
        if self.cover is not None:
            self.cover.start("")

    def _on_progress(self, done: int, total: int) -> None:
        self._progress = (done, total)
        self.overlay.set_progress(done, total)

    def _finish(self) -> None:
        task, done = self._task, self._done
        if task is None:
            return
        self._task = None
        self._timer.stop()
        self.overlay.stop()
        if self.cover is not None:
            self.cover.stop()
        self._blocker.stop()
        task.deleteLater()
        if task.cancelled:
            self._set_status(tr("corpus.busy.cancelled"))
            return
        if task.error is not None:
            if isinstance(task.error, AppError):
                show_error(self._window, tr("corpus.title"), task.error)
                return
            raise task.error
        self._set_status("")
        done(task.result)

    def cancel(self) -> None:
        if self._task is not None:
            self._task.cancel()

    def wait(self, timeout_ms: int = 30_000) -> None:
        """Czeka na koniec pracy w tle i obsługuje jej wynik (testy, zamknięcie)."""
        task = self._task
        if task is not None and task.wait(timeout_ms):
            QApplication.sendPostedEvents()
            QApplication.processEvents()

    def shutdown(self) -> None:
        """Przerywa pracę w tle i czeka na wątek (przy zamykaniu programu)."""
        task = self._task
        if task is not None:
            task.cancel()
            task.wait()
            self._blocker.stop()
