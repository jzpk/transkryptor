"""Wyszukiwanie w tekście transkrypcji i składnia zamiennika z indeksem górnym.

Czyste funkcje bez Qt (propozycja 20): kompilacja zapytania z opcjami,
lista trafień oraz parsowanie zamiennika, w którym ``^x`` oznacza znak ``x``
w indeksie górnym (np. ``be^ndzie``), a ``\\^`` - dosłowny ``^``.

W trybie wyrażeń regularnych zamiennik może odwoływać się do grup wzorca:
``\\1``-``\\9`` wstawia tekst grupy, a ``\\\\`` - dosłowny ukośnik
(:meth:`ParsedReplacement.expand`). Poza tym trybem zamiennik jest dosłowny.

Wyszukiwanie działa w wątku UI, a krótki wzorzec z katastrofalnym nawrotem
(np. ``(a|aa)+$``) potrafi liczyć się w nieskończoność (SEC-03). Dlatego
wzorce kompiluje pakiet ``regex`` (składnia zgodna z ``re``), a
:func:`find_all` ma łączny limit czasu ``SEARCH_TIMEOUT_S`` - po nim
zgłasza ``SearchError`` z prośbą o prostszy wzorzec. Limity długości wzorca
i liczby trafień ograniczają koszt reszty interfejsu.
"""

from __future__ import annotations

import time
from collections.abc import Callable
from dataclasses import dataclass

import regex

from transkryptor.i18n import tr

MAX_PATTERN_LENGTH = 200
MAX_MATCHES = 10_000
SEARCH_TIMEOUT_S = 0.3


class SearchError(ValueError):
    """Błędne zapytanie lub zamiennik - komunikat dla użytkownika."""


@dataclass(frozen=True)
class SearchOptions:
    case_sensitive: bool = False
    whole_words: bool = False
    regex: bool = False


@dataclass(frozen=True)
class ParsedReplacement:
    """Tekst zamiennika i zakresy indeksu górnego względem jego początku.

    ``groups`` - odwołania do grup wzorca: ``(pozycja w text, numer grupy)``,
    rosnąco po pozycji; tekst grupy trafia tam przy :meth:`expand`.
    """

    text: str
    superscript_ranges: tuple[tuple[int, int], ...] = ()
    groups: tuple[tuple[int, int], ...] = ()

    def expand(self, group_text: Callable[[int], str]) -> ParsedReplacement:
        """Zamiennik z tekstem grup w miejscu odwołań (indeks górny przesunięty)."""
        if not self.groups:
            return self
        inserted = [(position, group_text(number)) for position, number in self.groups]

        def moved(index: int) -> int:
            return index + sum(len(text) for at, text in inserted if at <= index)

        pieces: list[str] = []
        last = 0
        for position, text in inserted:
            pieces += [self.text[last:position], text]
            last = position
        pieces.append(self.text[last:])
        ranges = tuple((moved(a), moved(b - 1) + 1) for a, b in self.superscript_ranges)
        return ParsedReplacement("".join(pieces), ranges)

    def max_group(self) -> int:
        return max((number for _position, number in self.groups), default=0)


def compile_query(query: str, options: SearchOptions) -> regex.Pattern[str]:
    """Kompiluje zapytanie; rzuca ``SearchError`` z czytelnym komunikatem."""
    if len(query) > MAX_PATTERN_LENGTH:
        raise SearchError(tr("search.error.too_long", limit=MAX_PATTERN_LENGTH))
    pattern = query if options.regex else regex.escape(query)
    if options.whole_words:
        pattern = rf"(?<!\w)(?:{pattern})(?!\w)"
    flags = 0 if options.case_sensitive else regex.IGNORECASE
    try:
        return regex.compile(pattern, flags)
    except regex.error as error:
        raise SearchError(
            tr("search.error.regex", reason=_regex_reason(error))
        ) from error


# Początki komunikatów pakietu ``regex`` (po angielsku) → klucze tłumaczeń.
_REGEX_REASONS = (
    ("missing )", "search.error.regex.paren_missing"),
    ("unbalanced parenthesis", "search.error.regex.paren_extra"),
    ("nothing to repeat", "search.error.regex.repeat"),
    ("multiple repeat", "search.error.regex.repeat"),
    ("unterminated character set", "search.error.regex.set"),
    ("bad escape", "search.error.regex.escape"),
)


def _regex_reason(error: regex.error) -> str:
    """Przyczyna błędu wzorca w języku interfejsu (nie po angielsku)."""
    # ``msg`` i ``pos`` istnieją w regex.error, choć nie w stubach.
    message = str(getattr(error, "msg", "") or error)
    for prefix, key in _REGEX_REASONS:
        if message.startswith(prefix):
            return tr(key)
    position = getattr(error, "pos", None)
    return tr("search.error.regex.other", position=(position or 0) + 1)


def find_all(
    text: str, pattern: regex.Pattern[str], timeout_s: float = SEARCH_TIMEOUT_S
) -> list[tuple[int, int]]:
    """Niepuste trafienia jako zakresy ``(start, end)``, najwyżej ``MAX_MATCHES``.

    Całe wyszukiwanie mieści się w ``timeout_s``; po przekroczeniu -
    ``SearchError`` („wzorzec zbyt kosztowny”). ``timeout`` pakietu
    ``regex`` dotyczy jednego dopasowania, więc kolejne wyszukiwania
    dostają resztę wspólnego terminu.
    """
    deadline = time.monotonic() + timeout_s
    matches: list[tuple[int, int]] = []
    position = 0
    while position <= len(text) and len(matches) < MAX_MATCHES:
        remaining = deadline - time.monotonic()
        try:
            if remaining <= 0:
                raise TimeoutError
            match = pattern.search(text, position, timeout=remaining)
        except TimeoutError as error:
            raise SearchError(
                tr("search.error.too_slow", limit=f"{timeout_s:g}")
            ) from error
        if match is None:
            break
        start, end = match.span()
        if start == end:
            position = end + 1  # puste dopasowania pomijamy
            continue
        matches.append((start, end))
        position = end
    return matches


def parse_replacement(template: str, groups: bool = False) -> ParsedReplacement:
    """Rozbiera zamiennik: ``^x`` → ``x`` w indeksie górnym, ``\\^`` → ``^``.

    Sąsiednie znaki w indeksie górnym (``^n^d``) tworzą jeden zakres. Z
    ``groups`` (tryb wyrażeń regularnych) ``\\1``-``\\9`` to odwołania do
    grup, a ``\\\\`` - dosłowny ukośnik.
    """
    chars: list[str] = []
    ranges: list[tuple[int, int]] = []
    references: list[tuple[int, int]] = []
    i = 0
    while i < len(template):
        char = template[i]
        following = template[i + 1 : i + 2]
        if char == "\\" and following == "^":
            chars.append("^")
            i += 2
            continue
        if groups and char == "\\" and following == "\\":
            chars.append("\\")
            i += 2
            continue
        if groups and char == "\\" and following in "123456789" and following:
            references.append((len(chars), int(following)))
            i += 2
            continue
        if char == "^":
            if i + 1 >= len(template):
                raise SearchError(tr("search.error.caret"))
            position = len(chars)
            chars.append(template[i + 1])
            if ranges and ranges[-1][1] == position:
                ranges[-1] = (ranges[-1][0], position + 1)
            else:
                ranges.append((position, position + 1))
            i += 2
            continue
        chars.append(char)
        i += 1
    return ParsedReplacement("".join(chars), tuple(ranges), tuple(references))


def restrict_to(
    matches: list[tuple[int, int]], spans: list[tuple[int, int]]
) -> list[tuple[int, int]]:
    """Trafienia mieszczące się w całości w jednym z zakresów (posortowanych).

    Filtr „tylko informator”: zakresy to akapity mówców o roli informatora.
    """
    result: list[tuple[int, int]] = []
    index = 0
    for start, end in matches:
        while index < len(spans) and spans[index][1] < end:
            index += 1
        if index == len(spans):
            break
        span_start, span_end = spans[index]
        if span_start <= start and end <= span_end:
            result.append((start, end))
    return result


def expand_matches(
    text: str,
    pattern: regex.Pattern[str],
    spans: list[tuple[int, int]],
    replacement: ParsedReplacement,
) -> list[ParsedReplacement]:
    """Zamiennik dla każdego trafienia, z tekstem grup tego trafienia.

    Odwołanie do grupy, której wzorzec nie ma - ``SearchError``; grupa bez
    dopasowania wstawia pusty tekst.
    """
    if not replacement.groups:
        return [replacement] * len(spans)
    if replacement.max_group() > pattern.groups:
        raise SearchError(tr("search.error.group", group=replacement.max_group()))
    result: list[ParsedReplacement] = []
    for start, _end in spans:
        try:
            match = pattern.match(text, start, timeout=SEARCH_TIMEOUT_S)
        except TimeoutError as error:
            raise SearchError(
                tr("search.error.too_slow", limit=f"{SEARCH_TIMEOUT_S:g}")
            ) from error
        result.append(replacement.expand(_group_text(match)))
    return result


def _group_text(match: regex.Match[str] | None) -> Callable[[int], str]:
    """Tekst grupy trafienia; grupa bez dopasowania (albo brak trafienia) - pusty."""

    def text(number: int) -> str:
        return (match.group(number) or "") if match is not None else ""

    return text
