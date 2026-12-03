"""Paczka do przekazania: format ZIP z manifestem i scalanie ustawień."""

import hashlib
import json
import zipfile
from pathlib import Path
from types import SimpleNamespace

import pytest

from transkryptor.document import pack as pack_module
from transkryptor.document.pack import (
    MANIFEST,
    PACK_VERSION,
    OpenedPack,
    PackSettings,
    PackSource,
    conflicts,
    estimated_size,
    read_manifest,
    stage_pack,
    write_pack,
)
from transkryptor.document.pack_settings import (
    ACCEPT,
    MERGE,
    NOTATION,
    RULES,
    SKIP,
    SNIPPETS,
    apply_pack_settings,
    available_groups,
)
from transkryptor.document.project import AudioRef, ProjectState, load_project
from transkryptor.errors import ProjectError
from transkryptor.notation.rules import PhoneticRule, dumps_rules
from transkryptor.settings import (
    NotationSettings,
    Settings,
    SnippetSettings,
    ValidatorSettings,
)
from transkryptor.settings_values import Snippet, encode_snippets

RULE_A = PhoneticRule("USR-A", {"*": "a"}, "a", "b", 0.5)
RULE_B = PhoneticRule("USR-B", {"*": "b"}, "b", "c", 0.5)
AUDIO = b"ID3 nagranie"
AUDIO_SHA = hashlib.sha256(AUDIO).hexdigest()


def open_pack(pack: Path, directory: Path) -> OpenedPack:
    with stage_pack(pack, directory) as staged:
        return staged.commit()


@pytest.fixture
def source(tmp_path) -> PackSource:
    audio = tmp_path / "nagrania" / "AdK 1954.mp3"
    audio.parent.mkdir()
    audio.write_bytes(AUDIO)
    template = tmp_path / "szablon.docx"
    template.write_bytes(b"PK szablon")
    state = ProjectState(
        text="raz dwa",
        audio=AudioRef(str(audio), AUDIO_SHA, relative_path="../nagrania/AdK 1954.mp3"),
    )
    return PackSource(
        state=state,
        project_name="wywiad.transkr",
        audio_path=audio,
        settings=PackSettings(
            rules_toml=dumps_rules([RULE_A]),
            snippets_spec=encode_snippets([Snippet("[śmiech]")]),
            ellipsis_style="unicode",
            validator_spec=json.dumps({"VAL-01": False}),
        ),
        template_path=template,
    )


def test_round_trip_with_audio(tmp_path, source) -> None:
    pack = tmp_path / "wywiad.tkpack"
    write_pack(pack, source)
    target = tmp_path / "odbiorca"
    opened = open_pack(pack, target)

    assert opened.manifest.version == PACK_VERSION
    assert opened.manifest.audio_included
    assert opened.project_path == target / "wywiad.transkr"
    assert opened.audio_path == target / "AdK 1954.mp3"
    assert (target / "AdK 1954.mp3").read_bytes() == AUDIO
    assert sorted(p.name for p in target.iterdir()) == [
        "AdK 1954.mp3",
        "szablon.docx",
        "wywiad.transkr",
    ]
    assert opened.template_path == target / "szablon.docx"
    assert opened.settings == source.settings
    state = load_project(opened.project_path)
    assert state.text == "raz dwa"
    assert state.audio is not None
    assert state.audio.relative_path == "AdK 1954.mp3"
    assert state.audio.sha256 == AUDIO_SHA


def test_without_audio(tmp_path, source) -> None:
    from dataclasses import replace

    pack = tmp_path / "bez.tkpack"
    write_pack(pack, replace(source, include_audio=False))
    with zipfile.ZipFile(pack) as archive:
        assert not any(name.startswith("audio/") for name in archive.namelist())
    manifest = read_manifest(pack)
    assert manifest.audio_name == "AdK 1954.mp3"
    assert manifest.audio_sha256 == AUDIO_SHA
    assert not manifest.audio_included
    opened = open_pack(pack, tmp_path / "odbiorca")
    assert opened.audio_path is None
    assert estimated_size(replace(source, include_audio=False)) < estimated_size(source)


def test_project_is_serialized_once_for_size_and_pack(
    tmp_path, source, monkeypatch
) -> None:
    from dataclasses import replace

    calls: list[object] = []
    real = pack_module.dumps

    def counting(state):
        calls.append(state)
        return real(state)

    monkeypatch.setattr(pack_module, "dumps", counting)
    estimated_size(source)
    estimated_size(replace(source, include_audio=False))
    write_pack(tmp_path / "p.tkpack", source)
    assert len(calls) == 1


def test_conflicts(tmp_path, source) -> None:
    pack = tmp_path / "p.tkpack"
    write_pack(pack, source)
    target = tmp_path / "odbiorca"
    target.mkdir()
    assert conflicts(read_manifest(pack), target) == []
    (target / "wywiad.transkr").write_text("stary", encoding="utf-8")
    assert conflicts(read_manifest(pack), target) == ["wywiad.transkr"]


def write_zip(path: Path, manifest: dict, members: dict[str, str] | None = None):
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr(MANIFEST, json.dumps(manifest))
        for name, content in (members or {}).items():
            archive.writestr(name, content)


@pytest.mark.parametrize(
    "manifest",
    [
        {"format": "inny", "version": 1, "project": "a.transkr"},
        {"format": "transkryptor-pack", "version": 1, "project": "../a.transkr"},
        {"format": "transkryptor-pack", "version": 1, "project": "a.txt"},
        {
            "format": "transkryptor-pack",
            "version": 1,
            "project": "a.transkr",
            "audio": {"name": "../../etc/x", "included": True},
        },
    ],
)
def test_invalid_or_unsafe_pack_is_rejected(tmp_path, manifest) -> None:
    pack = tmp_path / "zla.tkpack"
    write_zip(pack, manifest)
    with pytest.raises(ProjectError):
        read_manifest(pack)


@pytest.mark.parametrize(
    ("audio_name", "template"),
    [("a.transkr", ""), ("Nagranie.mp3", "nagranie.MP3"), ("x.mp3", "A.TRANSKR")],
)
def test_pack_files_with_the_same_name_are_rejected(
    tmp_path, audio_name, template
) -> None:
    pack = tmp_path / "zla.tkpack"
    manifest = {
        "format": "transkryptor-pack",
        "version": 1,
        "project": "a.transkr",
        "audio": {"name": audio_name, "included": True},
        "template": template,
    }
    write_zip(pack, manifest)
    with pytest.raises(ProjectError):
        read_manifest(pack)


def test_not_a_zip_is_rejected(tmp_path) -> None:
    pack = tmp_path / "tekst.tkpack"
    pack.write_text("to nie jest zip", encoding="utf-8")
    with pytest.raises(ProjectError):
        open_pack(pack, tmp_path / "x")


def test_newer_pack_asks_for_update(tmp_path) -> None:
    pack = tmp_path / "nowa.tkpack"
    write_zip(
        pack,
        {"format": "transkryptor-pack", "version": PACK_VERSION + 1, "project": "a"},
    )
    with pytest.raises(ProjectError) as info:
        read_manifest(pack)
    assert "nowszą wersją" in info.value.user_message


def test_only_listed_members_are_extracted(tmp_path, source) -> None:
    pack = tmp_path / "p.tkpack"
    write_pack(pack, source)
    with zipfile.ZipFile(pack, "a") as archive:
        archive.writestr("../poza.txt", "x")
    target = tmp_path / "odbiorca"
    open_pack(pack, target)
    assert not (tmp_path / "poza.txt").exists()


def test_staged_pack_without_commit_leaves_no_files(tmp_path, source) -> None:
    pack = tmp_path / "p.tkpack"
    write_pack(pack, source)
    target = tmp_path / "odbiorca"
    target.mkdir()
    (target / "wywiad.transkr").write_text("mój", encoding="utf-8")
    with stage_pack(pack, target) as staged:
        assert staged.settings == source.settings
        assert staged.has_template
        assert not (target / "AdK 1954.mp3").exists()
    assert [p.name for p in target.iterdir()] == ["wywiad.transkr"]
    assert (target / "wywiad.transkr").read_text(encoding="utf-8") == "mój"


def test_commit_overwrites_existing_files(tmp_path, source) -> None:
    pack = tmp_path / "p.tkpack"
    write_pack(pack, source)
    target = tmp_path / "odbiorca"
    target.mkdir()
    (target / "wywiad.transkr").write_text("stary", encoding="utf-8")
    opened = open_pack(pack, target)
    assert load_project(opened.project_path).text == "raz dwa"


def test_audio_with_wrong_checksum_is_rejected(tmp_path, source) -> None:
    from dataclasses import replace

    audio = replace(source.state.audio, sha256="0" * 64)
    pack = tmp_path / "p.tkpack"
    write_pack(pack, replace(source, state=replace(source.state, audio=audio)))
    target = tmp_path / "odbiorca"
    with pytest.raises(ProjectError) as info:
        open_pack(pack, target)
    assert "sumę kontrolną" in info.value.user_message
    assert list(target.iterdir()) == []


def test_included_audio_needs_a_checksum(tmp_path) -> None:
    pack = tmp_path / "zla.tkpack"
    for audio in (
        {"name": "a.mp3", "included": True},
        {"name": "a.mp3", "sha256": "x", "included": True},
    ):
        write_zip(
            pack,
            {
                "format": "transkryptor-pack",
                "version": 1,
                "project": "a.transkr",
                "audio": audio,
            },
        )
        with pytest.raises(ProjectError):
            read_manifest(pack)


def test_project_audio_must_match_the_manifest(tmp_path, source) -> None:
    pack = tmp_path / "p.tkpack"
    write_pack(pack, source)
    with zipfile.ZipFile(pack) as archive:
        members = {
            name: archive.read(name).decode("latin-1")
            for name in archive.namelist()
            if name != MANIFEST
        }
        manifest = json.loads(archive.read(MANIFEST))
    project = json.loads(members["project/wywiad.transkr"].encode("latin-1"))
    project["audio"]["sha256"] = "1" * 64
    members["project/wywiad.transkr"] = json.dumps(project)
    write_zip(pack, manifest, members)
    target = tmp_path / "odbiorca"
    with pytest.raises(ProjectError) as info:
        open_pack(pack, target)
    assert "sumę kontrolną" in info.value.user_message
    assert list(target.iterdir()) == []


def test_compressed_or_too_large_audio_is_rejected(
    tmp_path, source, monkeypatch
) -> None:
    pack = tmp_path / "p.tkpack"
    write_pack(pack, source)
    with zipfile.ZipFile(pack) as archive:
        members = {name: archive.read(name) for name in archive.namelist()}
    with zipfile.ZipFile(pack, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, data in members.items():
            archive.writestr(name, data)
    with pytest.raises(ProjectError):
        open_pack(pack, tmp_path / "skompresowane")

    write_pack(pack, source)
    monkeypatch.setattr(pack_module, "MAX_AUDIO_BYTES", len(AUDIO) - 1)
    target = tmp_path / "odbiorca"
    with pytest.raises(ProjectError):
        open_pack(pack, target)
    assert list(target.iterdir()) == []


def test_audio_needs_free_disk_space(tmp_path, source, monkeypatch) -> None:
    pack = tmp_path / "p.tkpack"
    write_pack(pack, source)
    monkeypatch.setattr(pack_module, "DISK_MARGIN_BYTES", 0)
    monkeypatch.setattr(
        pack_module.shutil,
        "disk_usage",
        lambda path: SimpleNamespace(free=len(AUDIO) - 1),
    )
    target = tmp_path / "odbiorca"
    with pytest.raises(ProjectError) as info:
        open_pack(pack, target)
    assert "wolnego miejsca" in info.value.user_message
    assert list(target.iterdir()) == []


def test_pack_computes_a_missing_audio_checksum(tmp_path, source) -> None:
    from dataclasses import replace

    audio = replace(source.state.audio, sha256="")
    pack = tmp_path / "p.tkpack"
    write_pack(pack, replace(source, state=replace(source.state, audio=audio)))
    assert read_manifest(pack).audio_sha256 == AUDIO_SHA
    opened = open_pack(pack, tmp_path / "odbiorca")
    loaded = load_project(opened.project_path).audio
    assert loaded is not None
    assert loaded.sha256 == AUDIO_SHA


@pytest.mark.parametrize(
    ("limit", "member"),
    [
        ("MAX_MANIFEST_BYTES", MANIFEST),
        ("MAX_SETTINGS_BYTES", "settings/rules.toml"),
        ("MAX_PROJECT_BYTES", "project/wywiad.transkr"),
        ("MAX_TEMPLATE_BYTES", "settings/szablon.docx"),
    ],
)
def test_oversized_members_are_rejected(
    tmp_path, source, monkeypatch, limit, member
) -> None:
    pack = tmp_path / "p.tkpack"
    write_pack(pack, source)
    with zipfile.ZipFile(pack) as archive:
        size = archive.getinfo(member).file_size
    monkeypatch.setattr(pack_module, limit, size - 1)
    target = tmp_path / "odbiorca"
    with pytest.raises(ProjectError):
        open_pack(pack, target)
    assert list(target.iterdir()) == []


def test_windows_reserved_names_are_not_used(tmp_path, source) -> None:
    from dataclasses import replace

    pack = tmp_path / "p.tkpack"
    write_pack(pack, replace(source, project_name="CON.transkr"))
    assert read_manifest(pack).project == "_CON.transkr"
    write_zip(
        pack,
        {
            "format": "transkryptor-pack",
            "version": 1,
            "project": "a.transkr",
            "audio": {"name": "nul.mp3", "included": True},
        },
    )
    with pytest.raises(ProjectError):
        read_manifest(pack)


class TestSettings:
    PACK = PackSettings(
        rules_toml=dumps_rules([RULE_A, RULE_B]),
        snippets_spec=encode_snippets([Snippet("[śmiech]"), Snippet("[x]", "Ctrl+1")]),
        ellipsis_style="unicode",
        validator_spec=json.dumps({"VAL-01": False, "VAL-02": False}),
    )
    MINE = Settings(
        notation=NotationSettings(ellipsis_style="ascii"),
        validator=ValidatorSettings(overrides_spec=json.dumps({"VAL-01": True})),
        snippets=SnippetSettings(spec=encode_snippets([Snippet("[x]", "Ctrl+2")])),
    )
    MY_RULE = PhoneticRule("USR-A", {"*": "moja"}, "x", "y", 0.5)

    def test_groups(self) -> None:
        assert available_groups(self.PACK) == [RULES, SNIPPETS, NOTATION]
        assert available_groups(PackSettings()) == []

    def test_accept_replaces(self) -> None:
        choices = {RULES: ACCEPT, SNIPPETS: ACCEPT, NOTATION: ACCEPT}
        applied = apply_pack_settings(self.PACK, choices, self.MINE, [self.MY_RULE])
        assert applied.user_rules is not None
        assert [r.code for r in applied.user_rules] == ["USR-A", "USR-B"]
        assert applied.user_rules[0].pattern == "a"
        settings = applied.settings
        assert [s.text for s in settings.snippets.snippets] == ["[śmiech]", "[x]"]
        assert settings.notation.ellipsis_style == "unicode"
        assert settings.validator.overrides == {"VAL-01": False, "VAL-02": False}

    def test_merge_keeps_mine_and_adds_missing(self) -> None:
        choices = {RULES: MERGE, SNIPPETS: MERGE, NOTATION: MERGE}
        applied = apply_pack_settings(self.PACK, choices, self.MINE, [self.MY_RULE])
        assert applied.user_rules is not None
        assert [r.label for r in applied.user_rules] == [{"*": "moja"}, {"*": "b"}]
        settings = applied.settings
        assert [(s.text, s.shortcut) for s in settings.snippets.snippets] == [
            ("[x]", "Ctrl+2"),
            ("[śmiech]", ""),
        ]
        assert settings.notation.ellipsis_style == "ascii"
        assert settings.validator.overrides == {"VAL-01": True, "VAL-02": False}

    def test_skip_changes_nothing(self) -> None:
        choices = {RULES: SKIP, SNIPPETS: SKIP, NOTATION: SKIP}
        applied = apply_pack_settings(self.PACK, choices, self.MINE, [self.MY_RULE])
        assert applied.user_rules is None
        assert applied.settings == self.MINE
