"""Lista automatyczna słownika ASR w panelu: formy serii i nazwy z kwestionariusza.

Pod słownikiem projektu panel pokazuje hasła, które szkic doda sam
(``corpus/auto_vocabulary.py``, zgłoszenie #122). Każde hasło można jednym
kliknięciem przenieść do słownika projektu albo wykluczyć (wykluczenia
zapisują się w projekcie). Lista nie trafia do słownika projektu - liczy
się ją przy każdym szkicu z bieżącego stanu serii.

Pierwsze wczytanie projektów serii trwa, więc po zmianie nagrania liczy je
wątek w tle; pamięć podręczna (``SeriesFormsCache``) sprawia, że przy
szkicu wczytuje się już tylko projekty zmienione w międzyczasie.
"""

from __future__ import annotations

import contextlib
import html
import logging
import threading
from collections.abc import Callable
from pathlib import Path

from PySide6.QtCore import QObject, Signal
from PySide6.QtWidgets import QLabel

from transkryptor.audio.probe import duration_ms
from transkryptor.corpus.auto_vocabulary import (
    SeriesFormsCache,
    auto_vocabulary,
    series_candidates,
    series_projects,
)
from transkryptor.document.parts_of_speech import AnalyserUnavailable
from transkryptor.document.proper_names import ProperNames, morfeusz_proper_names
from transkryptor.i18n import tr
from transkryptor.ui.theme import set_props

logger = logging.getLogger(__name__)

# Hasła, które zmieszczą się w limicie obok słowników ręcznych.
Fitting = Callable[[tuple[str, ...]], tuple[str, ...]]


class AutoVocabularyBox(QObject):
    """Podgląd listy automatycznej z przenoszeniem i wykluczaniem haseł."""

    add_requested = Signal(str)  # hasło do przeniesienia do słownika projektu
    changed = Signal()  # zmiana wykluczeń (zapis w projekcie)
    _computed = Signal(object, object)  # (nagranie, kandydaci) z wątku w tle

    def __init__(
        self,
        questionnaire: Callable[[], tuple[str, ...]],
        fitting: Fitting,
        parent: QObject | None = None,
        names_factory: Callable[[], ProperNames] = morfeusz_proper_names,
    ) -> None:
        super().__init__(parent)
        self._questionnaire = questionnaire
        self._fitting = fitting
        self._names_factory = names_factory
        self._names: ProperNames | None = None
        self._names_loaded = False
        self._cache = SeriesFormsCache(duration_ms)
        # Jedno liczenie naraz: Morfeusz i pamięć podręczna nie są
        # współdzielone między wątkami bez blokady.
        self._lock = threading.Lock()
        self._recording: Path | None = None
        self._candidates: list[str] = []
        self._excluded: tuple[str, ...] = ()
        self._shown: tuple[str, ...] = ()
        self._enabled = True
        self._busy = False
        self.label = QLabel()
        self.label.setObjectName("asr_auto_vocabulary")
        self.label.setWordWrap(True)
        self.label.setToolTip(tr("asr.auto_vocabulary.tooltip"))
        set_props(self.label, role="muted")
        self.label.linkActivated.connect(self._on_link)
        self._computed.connect(self._on_computed)
        self.refresh()

    # --- stan ---------------------------------------------------------------

    def set_enabled(self, enabled: bool) -> None:
        """Ustawienie ``asr.auto_vocabulary``: wyłączona lista znika."""
        if enabled != self._enabled:
            self._enabled = enabled
            self.set_recording(self._recording)

    def set_recording(self, recording: Path | None) -> None:
        """Nowe nagranie: formy jego serii liczone w tle."""
        self._recording = recording
        self._candidates = []
        if recording is None or not self._enabled:
            self._busy = False
            self.refresh()
            return
        self._busy = True
        self.refresh()
        threading.Thread(
            target=self._compute_in_background, args=(recording,), daemon=True
        ).start()

    def excluded(self) -> tuple[str, ...]:
        """Hasła wykluczone przez użytkownika (zapisywane w projekcie)."""
        return self._excluded

    def set_excluded(self, words: tuple[str, ...]) -> None:
        """Wykluczenia z projektu - bez zgłaszania zmiany."""
        self._excluded = tuple(words)
        self.refresh()

    def words(self) -> tuple[str, ...]:
        """Lista automatyczna do szkicu, liczona z bieżącego stanu serii.

        Przy szkicu: pamięć podręczna wczytuje tylko projekty zmienione od
        ostatniego liczenia (np. poprzednie nagranie kolejki serii).
        """
        if not self._enabled:
            return ()
        if self._recording is not None:
            self._candidates = self._compute(self._recording)
            self._busy = False
        self.refresh()
        return self._auto()

    def _auto(self) -> tuple[str, ...]:
        return auto_vocabulary(self._candidates, self._questionnaire(), self._excluded)

    # --- liczenie -----------------------------------------------------------

    def _compute(self, recording: Path) -> list[str]:
        with self._lock:
            forms = self._cache.forms(series_projects(recording))
            if not forms:
                return []
            names = self._load_names()
            return series_candidates(
                forms,
                names.is_known if names is not None else None,
                names.may_be_proper if names is not None else None,
            )

    def _load_names(self) -> ProperNames | None:
        """Morfeusz dopiero wtedy, gdy są formy do oceny (start trwa)."""
        if not self._names_loaded:
            self._names_loaded = True
            try:
                self._names = self._names_factory()
            except AnalyserUnavailable:
                logger.info("Słownik serii bez Morfeusza: tylko nazwy własne.")
        return self._names

    def _compute_in_background(self, recording: Path) -> None:
        try:
            candidates = self._compute(recording)
        except Exception:  # wątek w tle nie może przerwać programu
            logger.exception("Nie udało się policzyć słownika serii.")
            candidates = []
        # RuntimeError: panel zamknięty w trakcie liczenia.
        with contextlib.suppress(RuntimeError):
            self._computed.emit(recording, candidates)

    def _on_computed(self, recording: Path, candidates: list[str]) -> None:
        if recording != self._recording or not self._enabled:
            return
        self._candidates = candidates
        self._busy = False
        self.refresh()

    # --- podgląd ------------------------------------------------------------

    def refresh(self) -> None:
        """Podgląd haseł, które zmieszczą się w limicie obok słowników ręcznych."""
        self.label.setVisible(self._enabled)
        if not self._enabled:
            return
        self._shown = self._fitting(self._auto())
        if self._busy:
            text = tr("asr.auto_vocabulary.busy")
        elif not self._shown:
            text = tr("asr.auto_vocabulary.none")
        else:
            items = ", ".join(
                f"{html.escape(word)} "
                f"<a href='add:{index}'>{tr('asr.auto_vocabulary.add')}</a> "
                f"<a href='skip:{index}'>{tr('asr.auto_vocabulary.skip')}</a>"
                for index, word in enumerate(self._shown)
            )
            text = f"{tr('asr.auto_vocabulary.label')} {items}"
        if self._excluded:
            text += (
                f" <a href='restore'>"
                f"{tr('asr.auto_vocabulary.restore', count=len(self._excluded))}</a>"
            )
        self.label.setText(text)

    def _on_link(self, link: str) -> None:
        action, _, index = link.partition(":")
        if action == "restore":
            self._excluded = ()
        else:
            word = self._shown[int(index)]
            if action == "add":
                self.add_requested.emit(word)
                return  # słownik projektu zgłasza zmianę i odświeża listę
            self._excluded = (*self._excluded, word)
        self.refresh()
        self.changed.emit()


__all__ = ["AutoVocabularyBox"]
