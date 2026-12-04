"""Pseudonimy nazw własnych w eksporcie anonimizowanym (zgłoszenie #125)."""

from __future__ import annotations

from collections.abc import Sequence

import pytest

from transkryptor.document.anchors import MANUAL, SEGMENT, WORD, Anchor
from transkryptor.document.model import Document
from transkryptor.document.proper_names import (
    NameInfo,
    ProperNames,
    morfeusz_proper_names,
)
from transkryptor.document.pseudonyms import (
    OTHER,
    PERSON,
    PLACE,
    NameEntry,
    map_position,
    pseudonym_labels,
    pseudonymize,
    starts_sentence,
    suggest_names,
)

# Interpretacje Morfeusza: forma → [(lemat, znacznik, kwalifikatory)].
_DICTIONARY: dict[str, list[tuple[str, str, Sequence[str]]]] = {
    "Kowalski": [("Kowalski", "subst:sg:nom:m1", ["nazwisko"])],
    "Kowalskiego": [("Kowalski", "subst:sg:gen:m1", ["nazwisko"])],
    "Jan": [("Jan", "subst:sg:nom:m1", ["imię"])],
    "Janem": [("Jan", "subst:sg:inst:m1", ["imię"])],
    "Poznań": [("Poznań", "subst:sg:nom:m3", ["nazwa_geograficzna"])],
    "Poznaniu": [("Poznań", "subst:sg:loc:m3", ["nazwa_geograficzna"])],
    "Bóg": [("bóg", "subst:sg:nom:m1", [])],
    "Kowal": [
        ("kowal", "subst:sg:nom:m1", ["nazwa_pospolita"]),
        ("Kowal:Sm1", "subst:sg:nom:m1", ["nazwisko"]),
    ],
    "Tak": [("tak", "qub", [])],
    "Był": [("być", "praet:sg:m1:imperf", [])],
}


def _names() -> ProperNames:
    return ProperNames(lambda word: _DICTIONARY.get(word, [(word, "ign", [])]))


def _forms(suggestions) -> list[tuple[str, ...]]:
    return [s.entry.forms for s in suggestions]


def test_name_info_reads_kind_and_lemma() -> None:
    names = _names()
    assert names.name_info("Kowalskiego") == NameInfo(
        "Kowalski", person=True, strong=True, person_lemma="Kowalski"
    )
    assert names.name_info("Poznaniu") == NameInfo(
        "Poznań", place=True, strong=True, place_lemma="Poznań"
    )
    assert names.name_info("Maniewo") == NameInfo("Maniewo", strong=True)
    assert names.name_info("Bóg") is None
    # Nazwisko, które jest też zwykłym słowem: nazwa, ale nie na początku zdania.
    assert names.name_info("Kowal") == NameInfo(
        "Kowal", person=True, person_lemma="Kowal"
    )


def _kinds(word: str, *interpretations: tuple[str, str]):
    return [(lemma, "subst", [kind]) for lemma, kind in interpretations]


_AMBIGUOUS = {
    # Nazwisko i miejscowość „Nowaki”: forma podstawowa wygrywa.
    "Nowak": _kinds(
        "Nowak",
        ("nowak", "nazwa_pospolita"),
        ("Nowak", "nazwisko"),
        ("Nowaki", "nazwa_geograficzna"),
    ),
    # Odmiana nazwiska i miejscowości „Kamińsk”: bez kontekstu - osoba.
    "Kamińskiego": _kinds(
        "Kamińskiego", ("Kamiński", "nazwisko"), ("Kamińsk", "nazwa_geograficzna")
    ),
    "Kraków": _kinds("Kraków", ("Kraków", "nazwa_geograficzna"), ("Krak", "imię")),
    "Krakowie": _kinds("Krakowie", ("Krak", "imię"), ("Kraków", "nazwa_geograficzna")),
    # Ten sam lemat jest nazwiskiem i nazwą geograficzną: miejsce.
    "Toruniu": [("Toruń", "subst", ["nazwisko", "nazwa_geograficzna"])],
    "Anna": _kinds("Anna", ("Anna", "imię")),
}


def _ambiguous_names() -> ProperNames:
    return ProperNames(lambda word: _AMBIGUOUS.get(word, [(word, "ign", [])]))


def test_name_info_prefers_base_form_then_person() -> None:
    names = _ambiguous_names()
    nowak = names.name_info("Nowak")
    assert nowak is not None and nowak.person and nowak.lemma == "Nowak"
    assert nowak.place_lemma == "Nowaki"
    kaminski = names.name_info("Kamińskiego")
    assert kaminski is not None and kaminski.person
    krakow = names.name_info("Kraków")
    assert krakow is not None and krakow.place and krakow.lemma == "Kraków"
    torun = names.name_info("Toruniu")
    assert torun is not None and torun.place and torun.lemma == "Toruń"
    anna = names.name_info("Anna")
    assert anna is not None and anna.given


def test_context_decides_between_person_and_place() -> None:
    text = (
        "Mieszkał w Krakowie, a Kraków lubił. Był u pana Bogdanowiczowej. "
        "Rozmawiał z Anna Gruchą i z panem Wiechą, dr. Wiśniakiem."
    )
    suggestions = suggest_names(text, analyser=_ambiguous_names())
    by_forms = {s.entry.forms: s.entry for s in suggestions}
    assert by_forms[("Krakowie", "Kraków")].category == PLACE
    for forms in (("Bogdanowiczowej",), ("Gruchą",), ("Wiechą",), ("Wiśniakiem",)):
        assert by_forms[forms].category == PERSON, forms
        assert by_forms[forms].enabled


def test_unknown_words_with_surname_endings_are_persons() -> None:
    text = "Był tam Brzęczyszczykiewicz i Bogdanowiczowa, i Maniewo."
    by_forms = {s.entry.forms: s.entry for s in suggest_names(text, analyser=_names())}
    assert by_forms[("Brzęczyszczykiewicz",)].category == PERSON
    assert by_forms[("Bogdanowiczowa",)].category == PERSON
    assert by_forms[("Maniewo",)].category == OTHER


def test_real_morfeusz_classifies_common_surnames_and_cities() -> None:
    pytest.importorskip("morfeusz2")
    text = (
        "Był Nowak, potem u Kamińskiego i Zielińskiego. Mieszkali w Krakowie "
        "i w Warszawie. Przyszedł pan Brzęczyszczykiewicz."
    )
    entries = {
        s.entry.forms[0]: s.entry
        for s in suggest_names(text, analyser=morfeusz_proper_names())
    }
    for name in ("Nowak", "Kamińskiego", "Zielińskiego", "Brzęczyszczykiewicz"):
        assert entries[name].category == PERSON and entries[name].enabled, name
    for name in ("Krakowie", "Warszawie"):
        assert entries[name].category == PLACE, name


def test_sentence_start() -> None:
    text = "Tak. Jan był.\nPoszli (do Jana)"
    assert starts_sentence(text, 0)
    assert starts_sentence(text, text.index("Jan"))
    assert starts_sentence(text, text.index("Poszli"))
    assert not starts_sentence(text, text.index("był"))
    assert not starts_sentence(text, text.index("Jana"))


def test_suggestions_group_forms_and_skip_common_words() -> None:
    text = (
        "Był tu Kowalski z Poznania. Tak, Bóg wie. U Kowalskiego w Poznaniu "
        "i w Maniewie. Jan przyszedł, a z Janem nikt. Kowal kuł, był tam Kowal."
    )
    suggestions = suggest_names(text, analyser=_names())
    by_forms = {s.entry.forms: s for s in suggestions}
    assert ("Kowalski", "Kowalskiego") in by_forms
    assert by_forms[("Kowalski", "Kowalskiego")].entry.category == PERSON
    assert by_forms[("Kowalski", "Kowalskiego")].entry.enabled
    assert by_forms[("Kowalski", "Kowalskiego")].count == 2
    assert by_forms[("Poznaniu",)].entry.category == PLACE
    assert not by_forms[("Poznaniu",)].entry.enabled  # tylko osoby domyślnie
    assert by_forms[("Maniewie",)].entry.category == OTHER
    # Imię na początku zdania - tak, zwykłe słowa wielką literą - nie.
    assert ("Jan", "Janem") in by_forms
    assert not any("Bóg" in forms or "Tak" in forms for forms in by_forms)
    assert by_forms[("Kowal",)].count == 2  # grupa z wystąpienia w zdaniu


def test_without_analyser_only_mid_sentence_capitals_and_metadata() -> None:
    text = "Dzień dobry. Rozmawiał z Kowalskim. Nowak mówił do niego."
    suggestions = suggest_names(text, ["Anna Nowak"])
    assert _forms(suggestions) == [("Kowalskim",), ("Nowak",)]
    nowak = suggestions[1].entry
    assert nowak.category == PERSON and nowak.enabled


def test_known_entries_keep_decision_and_collect_new_forms() -> None:
    known = (NameEntry(("Kowalski",), PERSON, enabled=False),)
    text = "Był u Kowalskiego, potem Kowalski poszedł."
    (suggestion,) = suggest_names(text, analyser=_names(), known=known)
    assert suggestion.known
    assert suggestion.entry == NameEntry(("Kowalski", "Kowalskiego"), PERSON, False)


def test_labels_are_numbered_by_first_occurrence_per_kind() -> None:
    text = "Był Nowak w Maniewie, potem Kowalski i znowu Nowak."
    entries = [
        NameEntry(("Kowalski",), PERSON),
        NameEntry(("Nowak",), PERSON),
        NameEntry(("Maniewie",), PLACE),
        NameEntry(("Zenek",), PERSON, enabled=False),
    ]
    assert pseudonym_labels(text, entries) == {
        "Nowak": "[OSOBA1]",
        "Kowalski": "[OSOBA2]",
        "Maniewie": "[MIEJSCE1]",
    }


def test_pseudonymize_replaces_whole_words_and_shifts_ranges() -> None:
    text = "Ala i Nowak.\nNowakowski to nie Nowak."
    document = Document(
        text=text,
        superscript_ranges=[(text.index("to"), text.index("to") + 2)],
        paragraph_speakers={0: "B", 1: "I"},
    )
    nowak = text.index("Nowak")
    anchors = (
        Anchor(nowak, nowak + 5, 1000, 1500, WORD),
        Anchor(0, len(text), 0, 9000, SEGMENT),
        Anchor(text.index("to"), text.index("to"), 5000, 5000, MANUAL),
    )
    result, shifted = pseudonymize(document, anchors, [NameEntry(("Nowak",), PERSON)])
    assert result.text == "Ala i [OSOBA1].\nNowakowski to nie [OSOBA1]."
    assert document.text == text  # oryginał bez zmian
    start = result.text.index("to")
    assert result.superscript_ranges == [(start, start + 2)]
    assert result.paragraph_speakers == {0: "B", 1: "I"}
    word, segment, point = shifted
    assert result.text[word.start : word.end] == "[OSOBA1]"
    assert (segment.start, segment.end) == (0, len(result.text))
    assert point.start == point.end == start


def test_pseudonymize_without_entries_keeps_content() -> None:
    document = Document(text="Jan Nowak")
    anchors = (Anchor(0, 3, 0, 100),)
    result, shifted = pseudonymize(document, anchors, [])
    assert result.text == "Jan Nowak" and shifted == anchors


def test_map_position_inside_and_around_edits() -> None:
    edits = [(2, 5, "XXXXX"), (10, 12, "Y")]  # +2, potem -1
    assert map_position(edits, 0) == 0
    assert map_position(edits, 2) == 2
    assert map_position(edits, 3) == 2
    assert map_position(edits, 3, at_end=True) == 7
    assert map_position(edits, 5) == 7
    assert map_position(edits, 11, at_end=True) == 13
    assert map_position(edits, 20) == 21
