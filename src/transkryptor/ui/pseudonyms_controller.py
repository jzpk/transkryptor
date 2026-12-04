"""Nazwy własne projektu do eksportu anonimizowanego (zgłoszenie #125).

Kontroler trzyma ocenione nazwy (zapisywane w projekcie jako
``ProjectState.pseudonyms``) i przed eksportem anonimizowanym pokazuje
okno wyboru (``ui/pseudonyms_dialog.py``) z propozycjami z bieżącego
tekstu. Morfeusz 2 jest wczytywany przy pierwszym użyciu; bez niego
propozycje ograniczają się do słów wielką literą i pól metryczki.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Sequence

from PySide6.QtCore import QObject, Signal
from PySide6.QtWidgets import QDialog, QWidget

from transkryptor.document.parts_of_speech import AnalyserUnavailable
from transkryptor.document.proper_names import ProperNames, morfeusz_proper_names
from transkryptor.document.pseudonyms import NameEntry, suggest_names
from transkryptor.ui.pseudonyms_dialog import PseudonymsDialog


def run_dialog(dialog: PseudonymsDialog) -> bool:
    return dialog.exec() == QDialog.DialogCode.Accepted


class PseudonymsController(QObject):
    """Ocenione nazwy własne projektu i ich przegląd przed eksportem."""

    # Zmiana ocenionych nazw (dane projektu - projekt staje się niezapisany).
    changed = Signal()

    def __init__(
        self,
        parent: QWidget,
        names_factory: Callable[[], ProperNames] = morfeusz_proper_names,
        run: Callable[[PseudonymsDialog], bool] = run_dialog,
    ) -> None:
        """``run`` pokazuje okno i zwraca, czy użytkownik je zatwierdził."""
        super().__init__(parent)
        self._parent = parent
        self._names_factory = names_factory
        self._run = run
        self._names: ProperNames | None = None
        self._unavailable = False
        self._entries: tuple[NameEntry, ...] = ()

    def entries(self) -> tuple[NameEntry, ...]:
        return self._entries

    def restore(self, entries: Iterable[NameEntry]) -> None:
        self._entries = tuple(entries)

    def clear(self) -> None:
        self._entries = ()

    def review(
        self, text: str, personal_values: Sequence[str], kept_fields: Sequence[str]
    ) -> tuple[NameEntry, ...] | None:
        """Okno wyboru nazw; zatwierdzone nazwy albo None - eksport anulowany."""
        suggestions = suggest_names(
            text, personal_values, self._analyser(), self._entries
        )
        dialog = PseudonymsDialog(text, suggestions, kept_fields, self._parent)
        if not self._run(dialog):
            return None
        reviewed = dialog.entries()
        shown = {form for entry in reviewed for form in entry.forms}
        # Nazwy spoza bieżącego tekstu zostają (np. usunięte i przywrócone).
        kept = [e for e in self._entries if not shown & set(e.forms)]
        entries = (*reviewed, *kept)
        if entries != self._entries:
            self._entries = entries
            self.changed.emit()
        return entries

    def _analyser(self) -> ProperNames | None:
        if self._names is None and not self._unavailable:
            try:
                self._names = self._names_factory()
            except AnalyserUnavailable:
                self._unavailable = True
        return self._names
