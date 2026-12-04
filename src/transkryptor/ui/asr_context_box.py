"""Kontekst nagrania i słownik projektu dla szkicu ASR (REQ-21).

Pola trafiają do Whispera razem ze słownikiem globalnym z ustawień
(``TranscriptionSection.decoding_options``) i zapisują się w projekcie.
Kontekst może podpowiadać metryczka - wpis użytkownika ma pierwszeństwo.
Pod słownikiem projektu jest lista automatyczna (``AutoVocabularyBox``,
#122): dopełnia słowniki ręczne do limitu znaków, które mają pierwszeństwo.
"""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtCore import QObject, Signal
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QLayout,
    QLineEdit,
    QPlainTextEdit,
    QWidget,
)

from transkryptor.asr.engine import PROMPT_MAX_CHARS, build_hotwords, hotword_list
from transkryptor.i18n import tr
from transkryptor.settings import AsrSettings, split_vocabulary
from transkryptor.ui.asr_auto_vocabulary import AutoVocabularyBox
from transkryptor.ui.theme import set_props


class ContextBox(QObject):
    """Pole kontekstu z licznikiem znaków i słownik projektu z podpowiedzią."""

    # Zmiana wpisana przez użytkownika albo podpowiedź z metryczki.
    changed = Signal()

    def __init__(
        self,
        questionnaire: Callable[[], tuple[str, ...]],
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self.global_vocabulary: tuple[str, ...] = ()
        self._default = ""
        self._updating = False
        self._build_widgets()
        self.auto = AutoVocabularyBox(questionnaire, self._fitting, self)
        self.auto.add_requested.connect(self._add_word)
        self.auto.changed.connect(self.changed)
        self.context_edit.textChanged.connect(self._on_edited)
        self.vocabulary_edit.textChanged.connect(self._on_edited)
        self._update_counter()
        self._update_vocabulary_hint()

    def _build_widgets(self) -> None:
        self.context_edit = QLineEdit()
        self.context_edit.setMaxLength(PROMPT_MAX_CHARS)
        self.context_edit.setPlaceholderText(tr("asr.context.placeholder"))
        self.context_edit.setToolTip(tr("asr.context.tooltip"))
        self.context_counter = QLabel()
        set_props(self.context_counter, role="muted")
        self.vocabulary_edit = QPlainTextEdit()
        self.vocabulary_edit.setPlaceholderText(tr("asr.vocabulary.placeholder"))
        self.vocabulary_edit.setToolTip(tr("asr.vocabulary.tooltip"))
        self.vocabulary_edit.setTabChangesFocus(True)
        self.vocabulary_edit.setFixedHeight(64)
        self.vocabulary_hint = QLabel()
        self.vocabulary_hint.setWordWrap(True)
        set_props(self.vocabulary_hint, role="muted")

    def rows(self) -> list[QWidget | QLayout]:
        """Wiersze do „Więcej opcji”: nagłówek z licznikiem, pola i podpowiedź."""
        header = QHBoxLayout()
        header.addWidget(QLabel(tr("asr.context")), stretch=1)
        header.addWidget(self.context_counter)
        return [
            header,
            self.context_edit,
            QLabel(tr("asr.vocabulary")),
            self.vocabulary_edit,
            self.auto.label,
            self.vocabulary_hint,
        ]

    def values(self) -> tuple[str, tuple[str, ...]]:
        """Kontekst nagrania i słownik projektu (do zapisu w projekcie)."""
        return (
            self.context_edit.text().strip(),
            split_vocabulary(self.vocabulary_edit.toPlainText()),
        )

    def hotwords(self) -> str | None:
        """Słownik dla Whispera: globalny, projektu, potem lista automatyczna."""
        return build_hotwords(
            self.global_vocabulary, self.values()[1], self.auto.words()
        )

    def _fitting(self, auto: tuple[str, ...]) -> tuple[str, ...]:
        """Hasła listy automatycznej, które zmieszczą się po słownikach ręcznych."""
        manual = (*self.global_vocabulary, *self.values()[1])
        taken = {word.casefold() for word in hotword_list(manual, auto)}
        own = {" ".join(word.split()).casefold() for word in manual}
        return tuple(
            word
            for word in auto
            if word.casefold() in taken and word.casefold() not in own
        )

    def _add_word(self, word: str) -> None:
        """Hasło listy automatycznej przeniesione do słownika projektu."""
        words = (*self.values()[1], word)
        self.vocabulary_edit.setPlainText("\n".join(words))

    def set_values(self, prompt: str, vocabulary: tuple[str, ...]) -> None:
        """Odtwarza kontekst i słownik projektu bez emitowania zmian."""
        self._updating = True
        try:
            self.context_edit.setText(prompt[:PROMPT_MAX_CHARS])
            self.vocabulary_edit.setPlainText("\n".join(vocabulary))
        finally:
            self._updating = False
        self._default = ""
        self._update_counter()

    def set_default(self, text: str) -> None:
        """Podpowiedź kontekstu z metryczki.

        Zastępuje pole tylko, gdy jest puste albo zawiera poprzednią
        podpowiedź - tekst wpisany przez użytkownika zostaje.
        """
        text = text[:PROMPT_MAX_CHARS]
        current = self.context_edit.text()
        if current and current != self._default:
            return
        self._default = text
        if current != text:
            self._updating = True
            try:
                self.context_edit.setText(text)
            finally:
                self._updating = False
            self._update_counter()
            self.changed.emit()

    def apply_settings(self, settings: AsrSettings) -> None:
        """Słownik globalny (liczba haseł w podpowiedzi) i lista automatyczna."""
        self.global_vocabulary = settings.vocabulary_words
        self._update_vocabulary_hint()
        self.auto.set_enabled(settings.auto_vocabulary)
        self.auto.refresh()

    def _on_edited(self) -> None:
        self._update_counter()
        self.auto.refresh()
        if not self._updating:
            self.changed.emit()

    def _update_counter(self) -> None:
        self.context_counter.setText(
            f"{len(self.context_edit.text())}/{PROMPT_MAX_CHARS}"
        )

    def _update_vocabulary_hint(self) -> None:
        count = len(self.global_vocabulary)
        self.vocabulary_hint.setText(
            tr("asr.vocabulary.global", count=count, limit=PROMPT_MAX_CHARS)
        )
