"""Pytania kwestionariusza zadane w rozmowie, także innymi słowami (zgł. #134).

Eksport DOCX układa odpowiedzi pod pytaniami szablonu, więc musi odnaleźć
pytanie zadane inaczej niż w kwestionariuszu („Rok urodzenia” - „A w którym
roku się pani urodziła?”). :class:`~transkryptor.document.questionnaire.
QuestionMatcher` porównuje całe słowa i takich pytań nie rozpoznaje. Tutaj
liczą się wspólne początki słów znaczących (bez zaimków, przyimków
i zwrotów grzecznościowych): zdanie jest pytaniem, gdy ma prawie wszystkie
słowa znaczące pytania i niewiele innych.

Zadać pytanie może tylko badacz, a w akapicie bez mówcy - zdanie ze
znakiem zapytania. Każde pytanie ma najwyżej jedno miejsce w rozmowie;
powtórzone zostaje w odpowiedzi.
"""

from __future__ import annotations

import unicodedata
from collections.abc import Iterable, Iterator, Mapping, Sequence
from dataclasses import dataclass

import regex

from transkryptor.document.speakers import Speaker, paragraph_spans

_WORD_RE = regex.compile(r"\p{L}+")
_SENTENCE_RE = regex.compile(r"[^.?!…]+[.?!…]*")
_QUESTION_END_RE = regex.compile(r"\?[\"”)\]]*\s*$")

# Część słów znaczących pytania, które muszą paść w zdaniu, i największa
# długość zdania względem pytania (w słowach znaczących).
COVERAGE = 0.75
MAX_LENGTH_RATIO = 3
# Wspólny początek słów: co najmniej tyle liter i taka część krótszego.
MIN_PREFIX = 3
PREFIX_RATIO = 0.6
_IDENTICAL = 2.0  # wynik zdania identycznego (większy niż każdy inny)

# Słowa, które nie wskazują, o co jest pytanie (bez znaków diakrytycznych).
_STOPWORDS = frozenset(
    [
        "a",
        "aby",
        "albo",
        "ale",
        "ani",
        "bo",
        "by",
        "byl",
        "byla",
        "byli",
        "bylo",
        "byly",
        "byc",
        "co",
        "czy",
        "czyli",
        "czym",
        "dla",
        "do",
        "go",
        "i",
        "ich",
        "im",
        "ja",
        "jak",
        "jaka",
        "jaki",
        "jakie",
        "jakies",
        "jakis",
        "jakich",
        "jego",
        "jej",
        "jest",
        "jeszcze",
        "juz",
        "kiedy",
        "kto",
        "ktora",
        "ktore",
        "ktorego",
        "ktorej",
        "ktory",
        "ktorych",
        "ktorym",
        "lub",
        "ma",
        "mi",
        "mnie",
        "moze",
        "na",
        "nam",
        "nas",
        "nie",
        "no",
        "o",
        "od",
        "on",
        "ona",
        "one",
        "oni",
        "oraz",
        "pan",
        "pana",
        "pani",
        "pania",
        "panie",
        "panu",
        "panstwa",
        "panstwo",
        "po",
        "pod",
        "prosze",
        "przy",
        "sa",
        "sie",
        "sobie",
        "swoj",
        "swoja",
        "swoje",
        "ta",
        "tak",
        "taka",
        "taki",
        "takie",
        "tam",
        "te",
        "tego",
        "tej",
        "ten",
        "to",
        "tu",
        "tutaj",
        "tym",
        "u",
        "w",
        "we",
        "wiec",
        "z",
        "za",
        "ze",
    ]
)


@dataclass(frozen=True)
class AskedQuestion:
    """Pytanie ``question`` (od 0) zadane w ``text[start:end]``.

    ``same`` - zadane dokładnie tymi słowami, co w kwestionariuszu.
    """

    question: int
    start: int
    end: int
    same: bool


@dataclass(frozen=True)
class _Phrase:
    """Słowa zdania albo pytania; ``content`` - bez słów nieznaczących."""

    words: tuple[str, ...]
    content: tuple[str, ...]


@dataclass(frozen=True)
class _Place:
    """Miejsce rozmowy, w którym mogło paść pytanie, i jego zdania."""

    start: int
    end: int
    sentences: tuple[_Phrase, ...]
    marked: bool  # wypowiedź badacza albo zdanie ze znakiem zapytania


def _plain(word: str) -> str:
    folded = word.lower().replace("ł", "l")
    decomposed = unicodedata.normalize("NFKD", folded)
    return "".join(char for char in decomposed if not unicodedata.combining(char))


def _phrase(text: str) -> _Phrase:
    words = tuple(_plain(word) for word in _WORD_RE.findall(text))
    return _Phrase(words, tuple(word for word in words if word not in _STOPWORDS))


def _related(first: str, second: str) -> bool:
    """Formy tego samego słowa: wspólny początek („urodzenia”, „urodziła”)."""
    if first == second:
        return True
    shorter = min(len(first), len(second))
    common = 0
    while common < shorter and first[common] == second[common]:
        common += 1
    return common >= MIN_PREFIX and common >= PREFIX_RATIO * shorter


def _covered(words: Sequence[str], among: Sequence[str]) -> float:
    found = sum(any(_related(word, other) for other in among) for word in words)
    return found / len(words)


def _score(question: _Phrase, sentence: _Phrase) -> float:
    """Podobieństwo zdania do pytania; 0 - to nie jest to pytanie."""
    if question.words == sentence.words:
        return _IDENTICAL
    wanted, present = question.content, sentence.content
    if not wanted or not present or len(present) > MAX_LENGTH_RATIO * len(wanted):
        return 0.0
    coverage = _covered(wanted, present)
    if coverage < COVERAGE:
        return 0.0
    precision = _covered(present, wanted)
    # Pytanie z jednym słowem znaczącym pasowałoby do zbyt wielu zdań.
    if len(wanted) == 1 and precision < 1:
        return 0.0
    all_words = set(question.words) | set(sentence.words)
    shared = len(set(question.words) & set(sentence.words)) / len(all_words)
    return coverage + 0.3 * precision + 0.2 * shared


def _places(
    text: str, paragraph_speakers: Mapping[int, str], speakers: Iterable[Speaker]
) -> Iterator[_Place]:
    informants = {speaker.key for speaker in speakers if speaker.is_informant}
    for index, (start, end) in enumerate(paragraph_spans(text)):
        key = paragraph_speakers.get(index)
        if key in informants:
            continue
        sentences = [
            (start + match.start(), start + match.end(), _phrase(match.group()))
            for match in _SENTENCE_RE.finditer(text[start:end])
        ]
        sentences = [sentence for sentence in sentences if sentence[2].words]
        if key is not None and sentences:
            yield _Place(start, end, tuple(phrase for *_, phrase in sentences), True)
            continue
        for low, high, phrase in sentences:
            low += len(text[low:high]) - len(text[low:high].lstrip())
            marked = bool(_QUESTION_END_RE.search(text[low:high]))
            yield _Place(low, high, (phrase,), marked)


def find_asked_questions(
    text: str,
    paragraph_speakers: Mapping[int, str],
    speakers: Iterable[Speaker],
    questions: Sequence[str],
) -> tuple[AskedQuestion, ...]:
    """Miejsca pytań w rozmowie, w kolejności zadania.

    Najbardziej podobne pary pytanie - miejsce mają pierwszeństwo, więc
    pytanie zadane dosłownie nie odda miejsca podobnemu.
    """
    phrases = [_phrase(question) for question in questions]
    places = list(_places(text, paragraph_speakers, speakers))
    pairs = []
    for number, phrase in enumerate(phrases):
        if not phrase.words:
            continue
        for position, place in enumerate(places):
            score = max(_score(phrase, sentence) for sentence in place.sentences)
            if score >= _IDENTICAL or (score > 0 and place.marked):
                pairs.append((-score, number, position))
    located: dict[int, int] = {}  # miejsce → pytanie
    used: set[int] = set()
    for _, number, position in sorted(pairs):
        if number not in used and position not in located:
            located[position] = number
            used.add(number)
    return tuple(
        AskedQuestion(
            located[position],
            places[position].start,
            places[position].end,
            _same_words(
                text[places[position].start : places[position].end],
                questions[located[position]],
            ),
        )
        for position in sorted(located)
    )


def _same_words(first: str, second: str) -> bool:
    return [word.lower() for word in _WORD_RE.findall(first)] == [
        word.lower() for word in _WORD_RE.findall(second)
    ]
