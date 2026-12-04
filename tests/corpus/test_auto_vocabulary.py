"""Automatyczny słownik ASR z form serii i kwestionariusza (zgłoszenie #122)."""

from __future__ import annotations

from pathlib import Path

import pytest

from transkryptor.asr.engine import PROMPT_MAX_CHARS, build_hotwords, hotword_list
from transkryptor.corpus.auto_vocabulary import (
    ProjectForms,
    SeriesFormsCache,
    auto_vocabulary,
    is_corrected,
    project_forms,
    questionnaire_names,
    series_candidates,
    series_projects,
)
from transkryptor.document.project import (
    AsrDraft,
    AsrSegment,
    ProjectState,
    load_project,
    save_project,
)

DURATION_MS = 100_000


def corrected(text: str, verified_ms: int = DURATION_MS, **kwargs) -> ProjectState:
    """Projekt ze szkicem do 100 s i sprawdzonym zakresem od początku."""
    draft = AsrDraft(text="", segments=(AsrSegment(0.0, DURATION_MS / 1000, "", 1),))
    return ProjectState(text=text, asr=draft, verified=((0, verified_ms),), **kwargs)


def forms(counts: dict[str, int], names: tuple[str, ...] = ()) -> ProjectForms:
    return ProjectForms(counts, frozenset(names))


GENERAL = {"miała", "wiadomo", "kobieta", "mówi", "jakie", "taki"}


def known(word: str) -> bool:
    return word.casefold() in GENERAL


class TestCorrected:
    def test_threshold_of_checked_recording(self) -> None:
        assert is_corrected(corrected("x", verified_ms=80_000), DURATION_MS)
        assert not is_corrected(corrected("x", verified_ms=79_000), DURATION_MS)

    def test_without_duration_uses_draft_span(self) -> None:
        assert is_corrected(corrected("x"), None)
        assert not is_corrected(corrected("x", verified_ms=10_000), None)

    def test_raw_draft_is_not_corrected(self) -> None:
        assert not is_corrected(ProjectState(text="szkic"), None)


class TestProjectForms:
    def test_only_informant_paragraphs_when_speakers_assigned(self) -> None:
        state = corrected(
            "Czy pamięta Pani Ocieszyn?\nno cienżarna nie?",
            paragraph_speakers={0: "B", 1: "I"},
        )
        found = project_forms(state)
        assert "cienżarna" in found.counts
        assert "Ocieszyn" not in found.counts
        assert "no" not in found.counts  # za krótkie

    def test_whole_text_without_speakers(self) -> None:
        found = project_forms(corrected("byli w Maniewie. Potem cienżarna"))
        assert found.counts["Maniewie"] == 1
        assert found.names == {"Maniewie"}  # „Potem” zaczyna zdanie


class TestCandidates:
    def test_needs_two_projects(self) -> None:
        series = [forms({"cienżarna": 5}), forms({"raczyj": 1}), forms({"raczyj": 1})]
        assert series_candidates(series, known) == ["raczyj"]

    def test_order_projects_then_occurrences(self) -> None:
        series = [
            forms({"raczyj": 1, "som": 9, "tyko": 1}),
            forms({"raczyj": 1, "som": 1, "tyko": 1}),
            forms({"raczyj": 1}),
        ]
        assert series_candidates(series, known) == ["raczyj", "som", "tyko"]

    def test_general_forms_are_skipped(self) -> None:
        series = [forms({"wiadomo": 3, "cienżarna": 1})] * 2
        assert series_candidates(series, known) == ["cienżarna"]

    def test_without_morfeusz_only_proper_names(self) -> None:
        series = [
            forms({"Ocieszyn": 1, "cienżarna": 1}, ("Ocieszyn",)),
            forms({"Ocieszyn": 1, "cienżarna": 1}, ("Ocieszyn",)),
        ]
        assert series_candidates(series) == ["Ocieszyn"]

    def test_proper_check_drops_common_words(self) -> None:
        series = [forms({"Rok": 1, "Maniewo": 1}, ("Rok", "Maniewo"))] * 2
        found = series_candidates(series, known, proper=lambda w: w != "Rok")
        assert found == ["Maniewo"]

    def test_name_keeps_capital_letter(self) -> None:
        series = [
            forms({"maniewo": 3}),
            forms({"Maniewo": 1}, ("Maniewo",)),
        ]
        assert series_candidates(series, known) == ["Maniewo"]


class TestQuestionnaire:
    def test_capitalised_words_inside_sentence(self) -> None:
        questions = ["Czy w Ocieszynie mówiło się o Bożym Ciele?", "Jak mówi Pani?"]
        assert questionnaire_names(questions) == [
            "Ocieszynie",
            "Bożym",
            "Ciele",
            "Pani",
        ]

    def test_auto_list_order_and_exclusions(self) -> None:
        words = auto_vocabulary(
            ["raczyj", "Ocieszynie", "som"],
            ["Czy w Ocieszynie?"],
            excluded=["SOM"],
        )
        assert words == ("Ocieszynie", "raczyj")


class TestHotwords:
    def test_manual_entries_first_and_limit(self) -> None:
        manual = ("Oborniki",)
        auto = tuple(f"forma{i:03d}" for i in range(60))
        words = hotword_list(("Ocieszyn",), manual, auto)
        assert words[:2] == ("Ocieszyn", "Oborniki")
        assert len(" ".join(words)) <= PROMPT_MAX_CHARS
        assert build_hotwords(("Ocieszyn",), manual, auto) == " ".join(words)

    def test_duplicates_of_manual_entries_are_dropped(self) -> None:
        assert hotword_list(("Maniewo",), ("maniewo", "som")) == ("Maniewo", "som")


class TestSeriesCache:
    @pytest.fixture
    def series(self, tmp_path) -> Path:
        for name in ("01.mp3", "02.mp3", "03.mp3", "04.mp3"):
            (tmp_path / name).write_bytes(b"")
        text = "byli w Maniewie raczyj"
        save_project(corrected(text), tmp_path / "01.transkr")
        save_project(corrected(text), tmp_path / "02.transkr")
        # Surowy szkic: nie liczy się do serii.
        save_project(ProjectState(text="Kraków Kraków"), tmp_path / "03.transkr")
        return tmp_path

    def test_series_projects_skip_current_recording(self, series) -> None:
        names = [path.name for path in series_projects(series / "01.mp3")]
        assert names == ["02.transkr", "03.transkr"]

    def test_only_corrected_projects(self, series) -> None:
        cache = SeriesFormsCache(lambda _path: None)
        found = cache.forms(series_projects(series / "04.mp3"))
        assert len(found) == 2
        assert series_candidates(found, known) == ["byli", "Maniewie", "raczyj"]

    def test_reads_only_changed_files(self, series) -> None:
        loaded: list[str] = []

        def load(path: Path) -> ProjectState:
            loaded.append(path.name)
            return load_project(path)

        cache = SeriesFormsCache(lambda _path: None, load)
        paths = series_projects(series / "04.mp3")
        cache.forms(paths)
        cache.forms(paths)
        assert sorted(loaded) == ["01.transkr", "02.transkr", "03.transkr"]
        save_project(corrected("inny tekst"), series / "02.transkr")
        cache.forms(paths)
        assert loaded[3:] == ["02.transkr"]

    def test_unreadable_project_is_skipped(self, series) -> None:
        (series / "02.transkr").write_text("{", encoding="utf-8")
        cache = SeriesFormsCache(lambda _path: None)
        assert len(cache.forms(series_projects(series / "04.mp3"))) == 1
