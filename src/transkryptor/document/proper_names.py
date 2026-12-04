"""Rozpoznawanie nazw własnych Morfeuszem 2 (wielka litera w szkicu).

Szkic zapisany małymi literami (zgłoszenie #37) obniża pierwsze słowo zdania,
ale nazwy własne zostają wielką literą („w Maniewie”, „Poznań”). Słowo jest
traktowane jako możliwa nazwa własna, gdy wszystkie jego interpretacje mają
lemat od wielkiej litery, gdy któraś jest imieniem albo nazwą geograficzną
(„Poznań”, choć to też forma „poznanie”), albo gdy słowa nie ma w słowniku
(np. nazwa wsi, forma gwarowa) - wtedy bezpieczniej zostawić zapis modelu.
Samo nazwisko nie wystarcza: „Rok” i „Rolnik” to zwykle zwykłe słowa.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass

from transkryptor.document.parts_of_speech import AnalyserUnavailable

# Interpretacje słowa: (lemat, znacznik, kwalifikatory nazw).
Lemmas = Callable[[str], Iterable[tuple[str, str, Sequence[str]]]]
# Kwalifikatory Morfeusza rozstrzygające o nazwie własnej.
STRONG_NAMES = frozenset({"imię", "nazwa_geograficzna"})
# Kwalifikatory nazw (pseudonimy w eksporcie, #125).
FIRST_NAME = "imię"
SURNAME = "nazwisko"
PLACE_NAME = "nazwa_geograficzna"


@dataclass(frozen=True)
class NameInfo:
    """Możliwa nazwa własna według słownika (zgłoszenie #125).

    ``lemma`` - lemat bez oznaczenia homonimu (słowo spoza słownika - sama
    forma), ``person``/``place`` - rodzaj nazwy bez kontekstu (``_choose``),
    ``strong`` - nazwa także na początku zdania (``may_be_proper``).
    ``person_lemma``/``place_lemma`` - lemat interpretacji osobowej
    i geograficznej (kontekst: „pan Nowak”, „w Krakowie”), ``given`` - słowo
    może być imieniem (nazwisko obok imienia to osoba).
    """

    lemma: str
    person: bool = False
    place: bool = False
    strong: bool = False
    person_lemma: str | None = None
    place_lemma: str | None = None
    given: bool = False


class ProperNames:
    """Czy słowo pisane wielką literą może być nazwą własną."""

    def __init__(self, analyse: Lemmas) -> None:
        self._analyse = analyse
        self._cache: dict[str, bool] = {}

    def may_be_proper(self, word: str) -> bool:
        if word not in self._cache:
            self._cache[word] = self._check(word)
        return self._cache[word]

    def is_known(self, word: str) -> bool:
        """Czy słownik zna formę (interpretacja inna niż ``ign``, #122)."""
        return any(not tag.startswith("ign") for _, tag, _ in self._analyse(word))

    def name_info(self, word: str) -> NameInfo | None:
        """Lemat i rodzaj możliwej nazwy własnej; None - zwykłe słowo.

        Oprócz ``may_be_proper`` nazwą jest też słowo z interpretacją
        nazwiska („Kowalczyk”, „Kowalską”) - ale nie ``strong``.
        """
        kinds: dict[str, set[str]] = {}
        for lemma, tag, names in self._analyse(word):
            if not tag.startswith("ign"):
                kinds.setdefault(lemma.split(":", 1)[0], set()).update(names)
        strong = self.may_be_proper(word)
        person = _lemma_with(kinds, FIRST_NAME) or _lemma_with(kinds, SURNAME)
        place = _lemma_with(kinds, PLACE_NAME)
        if person is None and place is None:
            if not strong:
                return None
            proper = [lemma for lemma in kinds if lemma[:1].isupper()]
            return NameInfo(proper[0] if proper else word, strong=True)
        lemma, is_place = _choose(word, kinds, person, place)
        return NameInfo(
            lemma,
            person=not is_place,
            place=is_place,
            strong=strong,
            person_lemma=person,
            place_lemma=place,
            given=_lemma_with(kinds, FIRST_NAME) is not None,
        )

    def _check(self, word: str) -> bool:
        known = [
            (lemma, names)
            for lemma, tag, names in self._analyse(word)
            if not tag.startswith("ign")
        ]
        if not known:
            return True
        if all(lemma[:1].isupper() for lemma, _ in known):
            return True
        return any(STRONG_NAMES & set(names) for _, names in known)


def _lemma_with(kinds: dict[str, set[str]], kind: str) -> str | None:
    return next((lemma for lemma, names in kinds.items() if kind in names), None)


def _choose(
    word: str, kinds: dict[str, set[str]], person: str | None, place: str | None
) -> tuple[str, bool]:
    """Lemat i czy to miejsce, bez kontekstu.

    Forma podstawowa wygrywa („Nowak” to nazwisko, nie „Nowaki”; „Kraków”
    to miasto, nie „Krak”). Lemat, który jest i nazwiskiem, i nazwą
    geograficzną („Warszawie”, „Toruniu”), to miejsce. Poza tym osoba przed
    miejscem: pomyłka w tę stronę zaznacza nazwę za dużo, w drugą - zostawia
    nazwisko w eksporcie („Kamińskiego” to też forma „Kamińsk”).
    """
    both = {PLACE_NAME, SURNAME}
    for lemma in (place, person):
        if lemma is not None and kinds[lemma] >= both:
            return lemma, True
    if place == word:
        return word, True
    if person is not None:
        return person, False
    return place or word, True


def morfeusz_proper_names() -> ProperNames:
    """Nazwy własne według Morfeusza 2; ``AnalyserUnavailable``, gdy go nie ma."""
    try:
        import morfeusz2
    except ImportError as error:
        raise AnalyserUnavailable(str(error)) from error
    morfeusz = morfeusz2.Morfeusz()

    def analyse(word: str) -> list[tuple[str, str, Sequence[str]]]:
        return [
            (found[1], found[2], found[3]) for _, _, found in morfeusz.analyse(word)
        ]

    return ProperNames(analyse)
