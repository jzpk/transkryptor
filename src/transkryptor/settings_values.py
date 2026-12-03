"""Opis pól ustawień i odczyt ich wartości; JSON słowników i wstawek.

``SettingField`` opisuje pole ustawień (lista ``_FIELDS`` w ``settings.py``),
a ``coerce`` sprawdza wartość odczytaną z ``QSettings`` - także tekst
z formatu INI. Bez zależności od Qt (warstwa ``settings``).
"""

from __future__ import annotations

import json
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass


@dataclass(frozen=True)
class Snippet:
    """Wstawka: tekst w składni ``^x`` (indeks górny) i opcjonalny skrót."""

    text: str
    shortcut: str = ""


def decode_bool_map(raw: str) -> dict[str, bool] | None:
    """Słownik ``{tekst: bool}`` z JSON; pusty napis → pusty słownik."""
    if not raw:
        return {}
    try:
        data = json.loads(raw)
    except ValueError:
        return None
    if not isinstance(data, dict) or not all(
        isinstance(key, str) and isinstance(value, bool) for key, value in data.items()
    ):
        return None
    return data


def encode_bool_map(values: Mapping[str, bool]) -> str:
    """Zapis słownika ``{tekst: bool}``; pusty słownik → pusty napis."""
    return json.dumps(dict(sorted(values.items()))) if values else ""


def decode_shortcut_map(raw: str) -> dict[str, list[str]] | None:
    if not raw:
        return {}
    try:
        data = json.loads(raw)
    except ValueError:
        return None
    if not isinstance(data, dict) or not all(
        isinstance(key, str)
        and isinstance(value, list)
        and all(isinstance(item, str) for item in value)
        for key, value in data.items()
    ):
        return None
    return data


def encode_shortcut_map(values: Mapping[str, list[str]]) -> str:
    return json.dumps(dict(sorted(values.items()))) if values else ""


def decode_snippets(raw: str) -> tuple[Snippet, ...] | None:
    if not raw:
        return ()
    try:
        data = json.loads(raw)
    except ValueError:
        return None
    if not isinstance(data, list):
        return None
    snippets: list[Snippet] = []
    for item in data:
        if not isinstance(item, dict):
            return None
        text = item.get("text")
        shortcut = item.get("shortcut", "")
        if not isinstance(text, str) or not text or not isinstance(shortcut, str):
            return None
        snippets.append(Snippet(text, shortcut))
    return tuple(snippets)


def encode_snippets(snippets: Iterable[Snippet]) -> str:
    items = [
        {"text": snippet.text, "shortcut": snippet.shortcut}
        for snippet in snippets
        if snippet.text
    ]
    return json.dumps(items, ensure_ascii=False) if items else ""


def coerce_bool(raw: object) -> bool | None:
    """Wartość logiczna (także ``"true"``/``"0"`` z INI) albo None."""
    if isinstance(raw, bool):
        return raw
    if isinstance(raw, str):
        lowered = raw.strip().lower()
        if lowered in ("true", "1"):
            return True
        if lowered in ("false", "0"):
            return False
    return None


def coerce_int(raw: object) -> int | None:
    """Liczba całkowita (także tekst z INI, ale nie bool) albo None."""
    if isinstance(raw, bool):
        return None
    if isinstance(raw, int):
        return raw
    if isinstance(raw, str):
        try:
            return int(raw.strip())
        except ValueError:
            return None
    return None


@dataclass(frozen=True)
class SettingField:
    """Opis pola: sekcja, nazwa atrybutu, typ i zakres dopuszczalnych wartości."""

    section: str
    name: str
    kind: type
    minimum: int | None = None
    maximum: int | None = None
    choices: tuple[str, ...] | None = None
    validate: Callable[[str], bool] | None = None
    # 0 oznacza wartość domyślną i jest dozwolone poza zakresem.
    allow_zero: bool = False

    @property
    def key(self) -> str:
        return f"{self.section}/{self.name}"


def coerce(spec: SettingField, raw: object) -> object | None:
    """Zwraca poprawną wartość pola albo None (→ wartość domyślna)."""
    if spec.kind is bool:
        return coerce_bool(raw)
    if spec.kind is str:
        if not isinstance(raw, str):
            return None
        if spec.choices is not None and raw not in spec.choices:
            return None
        if spec.validate is not None and not spec.validate(raw):
            return None
        return raw
    number = coerce_int(raw)
    if number is None:
        return None
    if spec.allow_zero and number == 0:
        return 0
    if spec.minimum is not None and number < spec.minimum:
        return None
    if spec.maximum is not None and number > spec.maximum:
        return None
    return number
