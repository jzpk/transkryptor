"""Liczenie słów transkrypcji - jedna definicja dla całego programu.

Licznik w nagłówku edytora, „Statystyki projektu”, katalog korpusu, historia
wersji i „Wnioski z poprawek szkicu” liczą słowa tą samą funkcją. Słowo to
ciąg liter i cyfr (z łącznikiem albo apostrofem w środku, np. „pół-żartem”).
Nie są słowami: znaczniki czasu (``[00:05]``), znaczniki notacji bez liter
(``(?)``, ``[...]``, ``[…?]``) ani wpisana ręcznie etykieta mówcy na początku
akapitu (``B:``, ``I2:``).
"""

from __future__ import annotations

import regex

from transkryptor.document.speakers import KEY_MAX_LENGTH

_WORD_RE = regex.compile(r"[\p{L}\p{M}\p{N}]+(?:['’-][\p{L}\p{M}\p{N}]+)*")
_TIMESTAMP_RE = regex.compile(r"\[\d{1,2}(?::\d{2}){1,2}(?:[.,]\d+)?\]")
_SPEAKER_LABEL_RE = regex.compile(
    rf"^[^\S\n]*\p{{Lu}}[\p{{Lu}}\p{{N}}]{{0,{KEY_MAX_LENGTH - 1}}}:(?=\s|$)",
    regex.MULTILINE,
)


def count_words(text: str) -> int:
    """Liczba słów tekstu bez znaczników czasu, notacji i etykiet mówców."""
    text = _TIMESTAMP_RE.sub(" ", text)
    text = _SPEAKER_LABEL_RE.sub(" ", text)
    return sum(1 for _match in _WORD_RE.finditer(text))
