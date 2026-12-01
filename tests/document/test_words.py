"""Jedna definicja słowa dla liczników (zgłoszenie #105)."""

import pytest

from transkryptor.document.words import count_words


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("", 0),
        ("Ala ma kota", 3),
        ("[00:00] Ala ma [00:05] kota [1:02:03]", 3),
        ("(?) downi to bylo inaczej … (!)(?)[…?][...]", 4),
        ("B: Gdzie stał?\nI: Przy rzece.\nI2: Tak.", 5),
        ("Tak: było, rok 1954, pół-żartem, ich’ów", 6),
        ("  B:", 0),
    ],
)
def test_count_words(text: str, expected: int) -> None:
    assert count_words(text) == expected
