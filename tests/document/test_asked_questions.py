"""Testy pytań kwestionariusza zadanych innymi słowami (zgłoszenie #134)."""

from transkryptor.document.asked_questions import find_asked_questions
from transkryptor.document.speakers import DEFAULT_SPEAKERS


def asked(text, speakers, *questions):
    keys = {index: key for index, key in enumerate(speakers) if key != "-"}
    found = find_asked_questions(text, keys, DEFAULT_SPEAKERS, questions)
    return [(item.question, text[item.start : item.end], item.same) for item in found]


def test_question_asked_in_other_words() -> None:
    text = "A w którym roku się pani urodziła?\nW trzydziestym."
    assert asked(text, "BI", "Imię i nazwisko", "Rok urodzenia") == [
        (1, "A w którym roku się pani urodziła?", False)
    ]


def test_same_words_ignore_case_and_punctuation() -> None:
    assert asked("rok urodzenia", "B", "Rok urodzenia?") == [(0, "rok urodzenia", True)]


def test_informant_never_asks() -> None:
    assert asked("Rok urodzenia?", "I", "Rok urodzenia?") == []


def test_similar_question_about_something_else_is_not_matched() -> None:
    text = "Jak wyglądał pogrzeb dawniej?"
    assert asked(text, "B", "Jak wyglądało wesele dawniej?") == []


def test_verbatim_question_wins_over_a_similar_one() -> None:
    text = "Rok urodzenia męża?\nRok urodzenia?"
    assert asked(text, "BB", "Rok urodzenia?", "Rok urodzenia męża?") == [
        (1, "Rok urodzenia męża?", True),
        (0, "Rok urodzenia?", True),
    ]


def test_without_speakers_only_sentences_with_a_question_mark() -> None:
    text = "Dobrze. Gdzie pani mieszkała w dzieciństwie? Mieszkałam w dzieciństwie tu."
    assert asked(
        text, "-", "Miejsce zamieszkania", "Gdzie mieszkała w dzieciństwie"
    ) == [(1, "Gdzie pani mieszkała w dzieciństwie?", False)]
    assert (
        asked("Mieszkałam w dzieciństwie tu.", "-", "Gdzie mieszkała w dzieciństwie")
        == []
    )
