"""Lista automatyczna słownika ASR w panelu (zgłoszenie #122)."""

from __future__ import annotations

from pathlib import Path

import pytest
from tests.ui.test_asr_panel import stop_threads, wait_until

from transkryptor.asr.manager import ModelManager
from transkryptor.asr.project_draft import draft_from_result, result_from_draft
from transkryptor.asr.results import TranscriptionResult
from transkryptor.document.project import (
    AsrContext,
    AsrDraft,
    AsrSegment,
    ProjectState,
    load_project,
    save_project,
)
from transkryptor.i18n import tr
from transkryptor.settings import AsrSettings
from transkryptor.ui.asr_panel import AsrPanel


def corrected(text: str) -> ProjectState:
    draft = AsrDraft(text="", segments=(AsrSegment(0.0, 10.0, "", 1),))
    return ProjectState(text=text, asr=draft, verified=((0, 10_000),))


@pytest.fixture
def series(tmp_path) -> Path:
    folder = tmp_path / "seria"
    folder.mkdir()
    for name in ("01.mp3", "02.mp3", "03.mp3"):
        (folder / name).write_bytes(b"")
    for name in ("01", "02"):
        save_project(corrected("byli w Maniewie"), folder / f"{name}.transkr")
    return folder


@pytest.fixture
def panel(qtbot, tmp_path, series) -> AsrPanel:
    widget = AsrPanel(
        ModelManager(models_root=tmp_path / "models"),
        audio_path_provider=lambda: series / "03.mp3",
    )
    qtbot.addWidget(widget, before_close_func=stop_threads)
    widget.set_asr_settings(AsrSettings(vocabulary="Oborniki"))
    widget.set_audio_available(True)
    box = widget.transcription.context.auto
    wait_until(lambda: "Maniewie" in box.label.text(), what="lista z serii")
    return widget


def test_series_names_follow_manual_entries(panel) -> None:
    panel.transcription.context.vocabulary_edit.setPlainText("Ocieszyn")
    assert panel.decoding_options().hotwords == "Oborniki Ocieszyn Maniewie"


def test_questionnaire_names_are_added(panel) -> None:
    panel.set_questionnaire(("Czy w Rożnowie mówiło się inaczej?",))
    assert panel.decoding_options().hotwords == "Oborniki Rożnowie Maniewie"


def test_move_entry_to_project_vocabulary(panel) -> None:
    box = panel.transcription.context.auto
    box.label.linkActivated.emit("add:0")
    assert panel.asr_context()[1] == ("Maniewie",)
    assert "Maniewie" not in box.label.text()  # teraz w słowniku ręcznym
    assert panel.decoding_options().hotwords == "Oborniki Maniewie"


def test_exclude_and_restore_entry(panel) -> None:
    box = panel.transcription.context.auto
    box.label.linkActivated.emit("skip:0")
    assert panel.excluded_vocabulary() == ("Maniewie",)
    assert panel.decoding_options().hotwords == "Oborniki"
    assert tr("asr.auto_vocabulary.restore", count=1) in box.label.text()
    box.label.linkActivated.emit("restore")
    assert panel.excluded_vocabulary() == ()
    assert "Maniewie" in (panel.decoding_options().hotwords or "")


def test_setting_turns_feature_off(panel) -> None:
    panel.set_asr_settings(AsrSettings(vocabulary="Oborniki", auto_vocabulary=False))
    box = panel.transcription.context.auto
    assert not box.label.isVisibleTo(panel)
    assert panel.decoding_options().hotwords == "Oborniki"


def test_without_series_nothing_is_added(qtbot, tmp_path) -> None:
    lonely = tmp_path / "sam.mp3"
    lonely.write_bytes(b"")
    widget = AsrPanel(
        ModelManager(models_root=tmp_path / "models"),
        audio_path_provider=lambda: lonely,
    )
    qtbot.addWidget(widget, before_close_func=stop_threads)
    widget.set_audio_available(True)
    assert widget.decoding_options().hotwords is None
    label = widget.transcription.context.auto.label.text()
    assert label == tr("asr.auto_vocabulary.none")


def test_exclusions_and_hotwords_are_saved_in_project(tmp_path) -> None:
    result = TranscriptionResult("są", "pl", hotwords="Oborniki Maniewie")
    state = ProjectState(
        text="są",
        asr=draft_from_result(result, "medium"),
        asr_context=AsrContext(excluded_vocabulary=("raczyj",)),
    )
    path = tmp_path / "p.transkr"
    save_project(state, path)
    loaded = load_project(path)
    assert loaded.asr_context.excluded_vocabulary == ("raczyj",)
    assert loaded.asr is not None
    assert loaded.asr.hotwords == "Oborniki Maniewie"
    restored = result_from_draft(loaded.asr)
    assert restored is not None
    assert restored.hotwords == "Oborniki Maniewie"
