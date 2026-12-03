"""Limity rozmiaru modułów i funkcji z ``CLAUDE.md`` (moduł ~500 linii).

Moduły i funkcje, które już przekraczają limit, są na listach wyjątków
z obecnym rozmiarem jako górną granicą: mogą się tylko zmniejszać. Przy
podziale modułu obniż albo usuń jego wpis - test przypomina o tym, gdy
moduł zmieścił się w limicie.
"""

from __future__ import annotations

import ast
from pathlib import Path

PACKAGE = Path(__file__).resolve().parents[1] / "src" / "transkryptor"
MODULE_LIMIT = 500
FUNCTION_LIMIT = 100

# Moduł → największa dozwolona liczba linii (do stopniowego skracania).
# Pusta: wszystkie moduły mieszczą się w limicie - nowych wpisów nie dodawaj,
# podziel moduł.
MODULE_EXCEPTIONS: dict[str, int] = {}

# Funkcja (moduł::nazwa) → największa dozwolona liczba linii.
# Pusta: wszystkie funkcje mieszczą się w limicie - podziel funkcję na etapy.
FUNCTION_EXCEPTIONS: dict[str, int] = {}


def _modules() -> list[tuple[str, str]]:
    return [
        (path.relative_to(PACKAGE).as_posix(), path.read_text(encoding="utf-8"))
        for path in sorted(PACKAGE.rglob("*.py"))
    ]


def test_modules_stay_within_the_size_limit() -> None:
    too_long = []
    for name, text in _modules():
        lines = len(text.splitlines())
        limit = MODULE_EXCEPTIONS.get(name, MODULE_LIMIT)
        if lines > limit:
            too_long.append(f"{name}: {lines} > {limit}")
    assert not too_long, "Podziel moduł zamiast go wydłużać:\n" + "\n".join(too_long)


def test_functions_stay_within_the_size_limit() -> None:
    too_long = []
    for name, text in _modules():
        for node in ast.walk(ast.parse(text)):
            if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef):
                key = f"{name}::{node.name}"
                length = (node.end_lineno or node.lineno) - node.lineno + 1
                limit = FUNCTION_EXCEPTIONS.get(key, FUNCTION_LIMIT)
                if length > limit:
                    too_long.append(f"{key}: {length} > {limit}")
    assert not too_long, "Podziel funkcję na etapy:\n" + "\n".join(too_long)


def test_exceptions_are_lowered_after_a_split() -> None:
    sizes = {name: len(text.splitlines()) for name, text in _modules()}
    stale = [
        f"{name}: {sizes.get(name, 0)} (wpis {limit})"
        for name, limit in MODULE_EXCEPTIONS.items()
        if sizes.get(name, 0) < limit
    ]
    assert not stale, "Obniż albo usuń wpis w MODULE_EXCEPTIONS:\n" + "\n".join(stale)
