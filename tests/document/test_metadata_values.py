"""Rok urodzenia i data nagrania w metryczce (zgłoszenie #107)."""

from datetime import date

import pytest

from transkryptor.document.metadata import (
    BIRTH_YEAR,
    DEFAULT_FIELDS,
    RECORDING_DATE,
    SIGNATURE,
)
from transkryptor.document.metadata_values import value_problem
from transkryptor.document.readiness import METADATA, build_report

TODAY = date(2026, 12, 1)


@pytest.mark.parametrize(
    ("key", "value", "valid"),
    [
        (BIRTH_YEAR, "", True),
        (BIRTH_YEAR, "1934", True),
        (BIRTH_YEAR, "ok. 1930", True),
        (BIRTH_YEAR, "abc", False),
        (BIRTH_YEAR, "34", False),
        (BIRTH_YEAR, "2035", False),
        (RECORDING_DATE, "12.05.2024", True),
        (RECORDING_DATE, "2024-05-12", True),
        (RECORDING_DATE, "lato 1985", True),
        (RECORDING_DATE, "05.1985", True),
        (RECORDING_DATE, "32.13.2020", False),
        (RECORDING_DATE, "29.02.2023", False),
        (RECORDING_DATE, "01.01.2030", False),
        (RECORDING_DATE, "wczoraj", False),
        (SIGNATURE, "abc", True),
    ],
)
def test_value_problem(key: str, value: str, valid: bool) -> None:
    assert (value_problem(key, value, TODAY) is None) is valid


def test_readiness_reports_invalid_values() -> None:
    values = {field.key: "x 1950" for field in DEFAULT_FIELDS}
    values[BIRTH_YEAR] = "abc"
    values[RECORDING_DATE] = "32.13.2020"
    report = build_report("tekst", metadata=values, fields=DEFAULT_FIELDS)
    assert [issue.field for issue in report.of(METADATA)] == [
        BIRTH_YEAR,
        RECORDING_DATE,
    ]
