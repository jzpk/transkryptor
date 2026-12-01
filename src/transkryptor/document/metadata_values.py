"""Sprawdzanie wartości pól metryczki: rok urodzenia i data nagrania (bez Qt).

Metryczka bywa wypełniana z kartotek, więc zapis jest swobodny: „ok. 1930”,
„lato 1985” czy „05.1985” są poprawne. Błędem jest tylko wartość, w której
nie ma sensownego roku (np. „abc”, „19”), albo pełna data, której nie ma
w kalendarzu („32.13.2020”) lub która jest z przyszłości. Problem trafia do
raportu gotowości (``document/readiness.py``) i do podpowiedzi pola.
"""

from __future__ import annotations

import re
from datetime import date

from transkryptor.document.metadata import BIRTH_YEAR, RECORDING_DATE
from transkryptor.i18n import tr

# Najstarsze sensowne lata: urodzenia informatora i nagrania.
EARLIEST_BIRTH_YEAR = 1800
EARLIEST_RECORDING_YEAR = 1877

_YEAR_RE = re.compile(r"(?<!\d)(\d{4})(?!\d)")
_DAY_FIRST_RE = re.compile(r"^(\d{1,2})[./-](\d{1,2})[./-](\d{4})$")
_YEAR_FIRST_RE = re.compile(r"^(\d{4})[./-](\d{1,2})[./-](\d{1,2})$")


def value_problem(key: str, value: str, today: date | None = None) -> str | None:
    """Opis problemu z wartością pola; None - poprawna, pusta albo bez reguły."""
    value = value.strip()
    if not value:
        return None
    today = today or date.today()
    if key == BIRTH_YEAR:
        if _has_year(value, EARLIEST_BIRTH_YEAR, today.year):
            return None
        return tr("metadata.problem.year", earliest=EARLIEST_BIRTH_YEAR)
    if key == RECORDING_DATE:
        return _date_problem(value, today)
    return None


def _has_year(value: str, earliest: int, latest: int) -> bool:
    return any(earliest <= int(y) <= latest for y in _YEAR_RE.findall(value))


def _date_problem(value: str, today: date) -> str | None:
    parts = _full_date(value)
    if parts is None:
        if _has_year(value, EARLIEST_RECORDING_YEAR, today.year):
            return None
        return tr("metadata.problem.date")
    year, month, day = parts
    try:
        recorded = date(year, month, day)
    except ValueError:
        return tr("metadata.problem.date")
    if recorded > today or year < EARLIEST_RECORDING_YEAR:
        return tr("metadata.problem.date")
    return None


def _full_date(value: str) -> tuple[int, int, int] | None:
    """(rok, miesiąc, dzień) z „DD.MM.RRRR” albo „RRRR-MM-DD”."""
    if match := _DAY_FIRST_RE.match(value):
        day, month, year = (int(part) for part in match.groups())
        return year, month, day
    if match := _YEAR_FIRST_RE.match(value):
        year, month, day = (int(part) for part in match.groups())
        return year, month, day
    return None
