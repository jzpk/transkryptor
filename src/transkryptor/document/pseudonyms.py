"""Pseudonimy nazw własnych w eksporcie anonimizowanym (zgłoszenie #125).

Eksport anonimizowany pomija pola osobowe metryczki, ale imiona, nazwiska
i nazwy miejsc padają też w samej rozmowie. Ten moduł:

- proponuje nazwy własne z tekstu (``suggest_names``): słowa wielką literą
  poza początkiem zdania, na początku zdania - tylko imiona, nazwiska
  i nazwy geograficzne według Morfeusza, oraz słowa z osobowych pól
  metryczki, które występują w tekście. Odmienione formy tej samej nazwy
  (wspólny lemat) tworzą jedną pozycję. Rodzaj rozstrzyga kontekst:
  tytuł przed słowem („pan Nowak”) albo sąsiednie imię to osoba, przyimek
  miejsca („w Krakowie”) - miejsce; słowo spoza słownika z końcówką
  nazwiska („-ski”, „-wicz”, „-owa”) to osoba;
- nadaje zatwierdzonym nazwom spójne pseudonimy numerowane w kolejności
  pierwszego wystąpienia w tekście, osobno dla osób, miejsc i innych nazw
  (``[OSOBA1]``, ``[MIEJSCE1]``, ``[NAZWA1]``);
- zamienia całe słowa w kopii dokumentu (``pseudonymize``), przesuwając
  zakresy indeksu górnego, przypisania mówców i kotwice czasu.

Bez Morfeusza propozycje to słowa wielką literą poza początkiem zdania
i słowa z metryczki.
"""

from __future__ import annotations

from bisect import bisect_right
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, replace
from typing import Protocol

import regex

from transkryptor.document.anchors import Anchor
from transkryptor.document.model import Document
from transkryptor.i18n import tr

PERSON = "person"
PLACE = "place"
OTHER = "other"
CATEGORIES = (PERSON, PLACE, OTHER)

_WORD_RE = regex.compile(r"[\p{L}\p{M}]+(?:['’-][\p{L}\p{M}]+)*")
# Koniec zdania przed słowem: kropka, pytajnik, wykrzyknik, wielokropek.
_SENTENCE_END = frozenset(".?!…")
# Słowa przed nazwiskiem osoby („pan Nowak”, „pani doktor Kamińska”).
PERSON_TITLES = frozenset(
    {
        *("pan", "pana", "panu", "panem", "panie", "pani", "panią"),
        *("państwo", "państwa", "państwu", "państwem"),
        *("dr", "doktor", "doktora", "doktorem", "doktorowi"),
        *("prof", "profesor", "profesora", "profesorem", "profesorowi"),
        *("mgr", "inż", "ksiądz", "księdza", "księdzem", "księdzu"),
        *("siostra", "siostry", "siostrą", "siostrze"),
        *("ciocia", "cioci", "ciocią", "ciocię", "wujek", "wujka", "wujkiem"),
        *("sołtys", "sołtysa", "sołtysem", "sołtysowi"),
    }
)
# Skróty tytułów z kropką, po której nie zaczyna się zdanie („dr. Nowak”).
_TITLE_ABBREVIATIONS = frozenset({"dr", "prof", "mgr", "inż"})
# Przyimki przed nazwą miejsca („w Krakowie”, „pod Radomiem”). Bez „do”,
# „z”, „u” - równie często stoją przed osobą („do Kamińskiego”).
PLACE_PREPOSITIONS = frozenset({"w", "we", "pod", "nad", "spod", "znad"})
# Końcówki nazwisk spoza słownika („Brzęczyszczykiewicz”, „Bogdanowiczowa”).
_SURNAME_ENDING = regex.compile(
    r"(?:[sc]k|dzk)(?:i|a|iego|iej|iemu|im|ą|ich|imi)$"
    r"|wicz(?:a|em|owi|u|owa|owej|ową|ówna)?$"
    r"|(?:ow|ówn)(?:a|ej|ą)$"
)


@dataclass(frozen=True)
class NameEntry:
    """Nazwa własna do zamiany: jej formy w tekście, rodzaj i decyzja.

    ``enabled`` - nazwa zatwierdzona do zamiany; odrzucone też są
    zapamiętywane, żeby nie wracały jako nowe propozycje.
    """

    forms: tuple[str, ...]
    category: str = OTHER
    enabled: bool = True


@dataclass(frozen=True)
class NameSuggestion:
    """Propozycja z tekstu: nazwa, liczba wystąpień i czy była już oceniona."""

    entry: NameEntry
    count: int
    known: bool = False


class NameAnalyser(Protocol):
    """Rozpoznawanie nazw własnych (``ProperNames`` z Morfeuszem 2)."""

    def name_info(self, word: str) -> _NameInfo | None: ...


class _NameInfo(Protocol):
    @property
    def lemma(self) -> str: ...

    @property
    def person(self) -> bool: ...

    @property
    def place(self) -> bool: ...

    @property
    def strong(self) -> bool: ...

    @property
    def person_lemma(self) -> str | None: ...

    @property
    def place_lemma(self) -> str | None: ...

    @property
    def given(self) -> bool: ...


def words(text: str) -> list[tuple[int, int, str]]:
    """Słowa tekstu z pozycjami (bez cyfr: kody i liczby to nie nazwy)."""
    return [(m.start(), m.end(), m.group()) for m in _WORD_RE.finditer(text)]


def starts_sentence(text: str, position: int) -> bool:
    """Czy słowo zaczyna zdanie albo akapit (tylko spacje i znaczniki przed nim)."""
    index = position - 1
    while index >= 0 and text[index] in " \t([\"'„«»":
        index -= 1
    return index < 0 or text[index] == "\n" or text[index] in _SENTENCE_END


def is_name_like(word: str) -> bool:
    """Wielka litera na początku i choć jedna mała (bez skrótów i etykiet mówców)."""
    return word[:1].isupper() and any(char.islower() for char in word)


def metadata_words(values: Iterable[str]) -> set[str]:
    """Słowa wielką literą z wartości osobowych pól metryczki."""
    return {
        word for value in values for _, _, word in words(value) if is_name_like(word)
    }


def suggest_names(
    text: str,
    personal_values: Iterable[str] = (),
    analyser: NameAnalyser | None = None,
    known: Sequence[NameEntry] = (),
) -> list[NameSuggestion]:
    """Propozycje nazw własnych w kolejności pierwszego wystąpienia.

    Pozycje ``known`` (zapisane w projekcie) zachowują rodzaj i decyzję;
    nowe formy tej samej nazwy są do nich dopisywane. Nowe osoby są
    domyślnie zaznaczone, pozostałe nazwy - nie.
    """
    from_metadata = metadata_words(personal_values)
    groups: dict[str, list[str]] = {}
    categories: dict[str, str] = {}
    context = _Context(text, words(text), analyser)
    for index, (_start, _end, word) in enumerate(context.words):
        found = _classify(context, index, word in from_metadata)
        if found is None:
            continue
        key, category = found
        forms = groups.setdefault(key, [])
        if word not in forms:
            forms.append(word)
        categories.setdefault(key, category)
    suggestions = [
        _merge(tuple(forms), categories[key], known) for key, forms in groups.items()
    ]
    return [
        replace(s, count=count_occurrences(text, s.entry.forms))
        for s in _unique(suggestions)
    ]


class _Context:
    """Słowa tekstu z interpretacjami (pamiętanymi) i ich sąsiedztwo."""

    def __init__(
        self,
        text: str,
        found: list[tuple[int, int, str]],
        analyser: NameAnalyser | None,
    ) -> None:
        self.text = text
        self.words = found
        self.analyser = analyser
        self._infos: dict[str, _NameInfo | None] = {}

    def info(self, word: str) -> _NameInfo | None:
        if self.analyser is None:
            return None
        if word not in self._infos:
            self._infos[word] = self.analyser.name_info(word)
        return self._infos[word]

    def previous(self, index: int) -> str | None:
        """Poprzednie słowo (małymi literami), jeśli dzielą je tylko spacje
        albo kropka skrótu tytułu („dr. Nowak”)."""
        if index == 0:
            return None
        _, end, word = self.words[index - 1]
        gap = self.text[end : self.words[index][0]].strip()
        word = word.lower()
        if gap == "" or (gap == "." and word in _TITLE_ABBREVIATIONS):
            return word
        return None

    def next_to_given_name(self, index: int) -> bool:
        """Czy tuż obok (bez znaku między) stoi imię („Anna Gruszka”)."""
        for other in (index - 1, index + 1):
            if not 0 <= other < len(self.words):
                continue
            first, second = sorted((index, other))
            gap = self.text[self.words[first][1] : self.words[second][0]]
            word = self.words[other][2]
            if gap.strip() or not is_name_like(word):
                continue
            info = self.info(word)
            if info is not None and info.given:
                return True
        return False


def _classify(
    context: _Context, index: int, in_metadata: bool
) -> tuple[str, str] | None:
    """Klucz grupy (lemat) i rodzaj nazwy albo None - to nie nazwa własna."""
    start, _end, word = context.words[index]
    if not is_name_like(word):
        return None
    info = context.info(word)
    previous = context.previous(index)
    titled = previous in PERSON_TITLES
    sentence_start = starts_sentence(context.text, start) and not titled
    if not in_metadata:
        if context.analyser is not None and info is None:
            return None
        if sentence_start and not (
            info is not None and info.strong and (info.person or info.place)
        ):
            return None
    if previous in PLACE_PREPOSITIONS and info is not None:
        place = info.place_lemma
        if place is not None:
            return place, PLACE
    person_context = titled or context.next_to_given_name(index)
    if person_context and info is not None:
        person = info.person_lemma
        if person is not None:
            return person, PERSON
    if info is None:
        category = OTHER
    else:
        category = PERSON if info.person else PLACE if info.place else OTHER
    if category == OTHER and (
        in_metadata or person_context or _SURNAME_ENDING.search(word)
    ):
        category = PERSON
    return (info.lemma if info is not None else word), category


def _merge(
    forms: tuple[str, ...], category: str, known: Sequence[NameEntry]
) -> NameSuggestion:
    for entry in known:
        if set(entry.forms) & set(forms):
            merged = entry.forms + tuple(f for f in forms if f not in entry.forms)
            return NameSuggestion(replace(entry, forms=merged), 0, known=True)
    return NameSuggestion(NameEntry(forms, category, category == PERSON), 0)


def _unique(suggestions: list[NameSuggestion]) -> list[NameSuggestion]:
    """Jedna pozycja na zapisaną nazwę (kilka lematów może trafić w tę samą)."""
    result: list[NameSuggestion] = []
    for suggestion in suggestions:
        same = next(
            (
                index
                for index, other in enumerate(result)
                if set(other.entry.forms) & set(suggestion.entry.forms)
            ),
            None,
        )
        if same is None:
            result.append(suggestion)
            continue
        first = result[same].entry
        forms = first.forms + tuple(
            f for f in suggestion.entry.forms if f not in first.forms
        )
        result[same] = replace(result[same], entry=replace(first, forms=forms))
    return result


def count_occurrences(text: str, forms: Iterable[str]) -> int:
    return len(_matches(text, forms))


def _matches(text: str, forms: Iterable[str]) -> list[tuple[int, int, str]]:
    wanted = set(forms)
    return [found for found in words(text) if found[2] in wanted]


def tag(category: str) -> str:
    """Rdzeń pseudonimu rodzaju nazwy (``OSOBA``, ``MIEJSCE``, ``NAZWA``)."""
    return tr(f"pseudonyms.tag.{category}")


def pseudonym_labels(text: str, entries: Iterable[NameEntry]) -> dict[str, str]:
    """Forma → pseudonim zatwierdzonych nazw, numerowany według tekstu.

    Numeracja jest osobna dla każdego rodzaju, w kolejności pierwszego
    wystąpienia; nazwa nieobecna w tekście dostaje numer po obecnych.
    """
    enabled = [entry for entry in entries if entry.enabled and entry.forms]
    by_form = {
        form: index for index, entry in enumerate(enabled) for form in entry.forms
    }
    first_seen: dict[int, int] = {}
    for start, _end, word in words(text):
        index = by_form.get(word)
        if index is not None:
            first_seen.setdefault(index, start)
    order = sorted(
        range(len(enabled)),
        key=lambda i: (i not in first_seen, first_seen.get(i, 0), i),
    )
    numbers: dict[str, int] = {}
    labels: dict[str, str] = {}
    for index in order:
        entry = enabled[index]
        category = entry.category if entry.category in CATEGORIES else OTHER
        numbers[category] = numbers.get(category, 0) + 1
        label = f"[{tag(category)}{numbers[category]}]"
        for form in entry.forms:
            labels.setdefault(form, label)
    return labels


# Zamiana: (początek, koniec, nowy tekst) w pozycjach tekstu przed zmianą.
Edit = tuple[int, int, str]


def pseudonymize(
    document: Document, anchors: Iterable[Anchor], entries: Iterable[NameEntry]
) -> tuple[Document, tuple[Anchor, ...]]:
    """Kopia dokumentu z pseudonimami zamiast zatwierdzonych nazw i kotwice po zmianie.

    Dokument wejściowy się nie zmienia. Bez zatwierdzonych nazw wynik ma
    te same treść i kotwice.
    """
    anchors = tuple(anchors)
    labels = pseudonym_labels(document.text, entries)
    edits = [
        (start, end, labels[word])
        for start, end, word in _matches(document.text, labels)
    ]
    copy = Document(
        text=document.text,
        superscript_ranges=list(document.superscript_ranges),
        author=document.author,
        date=document.date,
        metadata=dict(document.metadata),
        speakers=list(document.speakers),
        paragraph_speakers=dict(document.paragraph_speakers),
    )
    if not edits:
        return copy, anchors
    for start, end, new in reversed(edits):
        copy.replace(start, end, new)
    shifts = _Shifts(edits)
    return copy, tuple(_shift_anchor(anchor, shifts) for anchor in anchors)


class _Shifts:
    """Przesunięcia pozycji po zamianach ``edits`` (posortowanych, rozłącznych)."""

    def __init__(self, edits: Sequence[Edit]) -> None:
        self._edits = edits
        self._ends = [end for _, end, _ in edits]
        self._shift = [0]
        for start, end, new in edits:
            self._shift.append(self._shift[-1] + len(new) - (end - start))

    def map(self, position: int, at_end: bool = False) -> int:
        """Pozycja po zamianach; wewnątrz zamienionego fragmentu - jego
        nowy początek, a z ``at_end`` - nowy koniec."""
        index = bisect_right(self._ends, position)
        shift = self._shift[index]
        if index < len(self._edits):
            start, _end, new = self._edits[index]
            if start < position:
                return start + shift + (len(new) if at_end else 0)
        return position + shift


def map_position(edits: Sequence[Edit], position: int, at_end: bool = False) -> int:
    """Pozycja ``position`` po zamianach ``edits`` (zob. ``_Shifts.map``)."""
    return _Shifts(edits).map(position, at_end)


def _shift_anchor(anchor: Anchor, shifts: _Shifts) -> Anchor:
    start = shifts.map(anchor.start)
    end = shifts.map(anchor.end, at_end=not anchor.is_point)
    return replace(anchor, start=start, end=max(start, end))
