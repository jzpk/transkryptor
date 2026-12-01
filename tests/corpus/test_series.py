"""Seria nagrań: rozpakowanie ZIP, kolejność nagrań i projekty obok nich."""

from __future__ import annotations

import zipfile
from pathlib import Path

import pytest
from tests.recordings import recording_bytes

from transkryptor.corpus.series import (
    ExtractionCancelled,
    ExtractStatus,
    extract_series,
    first_unfinished,
    project_for,
    series_position,
    series_recordings,
    unreadable_recordings,
)
from transkryptor.errors import ProjectError


def _zip(path: Path, members: dict[str, bytes]) -> Path:
    with zipfile.ZipFile(path, "w") as archive:
        for name, data in members.items():
            archive.writestr(name, data)
    return path


def _touch(folder: Path, *names: str) -> list[Path]:
    folder.mkdir(parents=True, exist_ok=True)
    paths = [folder / name for name in names]
    for path in paths:
        path.write_bytes(recording_bytes())
    return paths


class TestOrder:
    def test_recordings_sorted_naturally_without_other_files(
        self, tmp_path: Path
    ) -> None:
        _touch(tmp_path, "w10.mp3", "w2.wav", "w1.MP3", "notes.txt", ".hidden.mp3")
        (tmp_path / "sub").mkdir()
        _touch(tmp_path / "sub", "w0.mp3")
        names = [path.name for path in series_recordings(tmp_path)]
        assert names == ["w1.MP3", "w2.wav", "w10.mp3"]

    def test_position_and_next(self, tmp_path: Path) -> None:
        first, second, third = _touch(tmp_path, "a1.mp3", "a2.mp3", "a3.mp3")
        project_for(first).write_text("{}", encoding="utf-8")
        position = series_position(second)
        assert position is not None
        assert (position.number, position.total, position.done) == (2, 3, 1)
        assert position.next_recording == third
        last = series_position(third)
        assert last is not None and last.next_recording is None

    def test_unreadable_files_are_not_recordings(self, tmp_path: Path) -> None:
        """#102: puste, uszkodzone i tekstowe pliki nie liczą się do serii."""
        first, second, third = _touch(tmp_path, "n1.ogg", "n2.m4a", "n3.wav")
        (tmp_path / "pusty.mp3").write_bytes(b"")
        (tmp_path / "tekst.wav").write_text("to nie nagranie", encoding="utf-8")
        (tmp_path / "zepsuty.mp3").write_bytes(bytes(range(256)) * 64)
        assert series_recordings(tmp_path) == [first, second, third]
        assert [p.name for p in unreadable_recordings(tmp_path)] == [
            "pusty.mp3",
            "tekst.wav",
            "zepsuty.mp3",
        ]
        position = series_position(third)
        assert position is not None
        assert (position.number, position.total) == (3, 3)
        project_for(first).write_text("{}", encoding="utf-8")
        project_for(second).write_text("{}", encoding="utf-8")
        project_for(third).write_text("{}", encoding="utf-8")
        assert first_unfinished(series_recordings(tmp_path)) == first

    def test_single_recording_is_not_a_series(self, tmp_path: Path) -> None:
        (only,) = _touch(tmp_path, "a.mp3")
        assert series_position(only) is None

    def test_first_unfinished(self, tmp_path: Path) -> None:
        recordings = _touch(tmp_path, "a1.mp3", "a2.mp3")
        project_for(recordings[0]).write_text("{}", encoding="utf-8")
        assert first_unfinished(recordings) == recordings[1]
        project_for(recordings[1]).write_text("{}", encoding="utf-8")
        assert first_unfinished(recordings) == recordings[0]

    def test_project_name_keeps_suffix_for_same_stem(self, tmp_path: Path) -> None:
        mp3, wav, other = _touch(tmp_path, "a.mp3", "a.wav", "b.mp3")
        recordings = [mp3, wav, other]
        assert project_for(mp3, recordings).name == "a.mp3.transkr"
        assert project_for(wav, recordings).name == "a.wav.transkr"
        assert project_for(other, recordings).name == "b.transkr"


class TestExtract:
    def test_extracts_only_recordings_flat(self, tmp_path: Path) -> None:
        archive = _zip(
            tmp_path / "seria.zip",
            {
                "seria/w2.mp3": recording_bytes(b"two"),
                "seria/w10.mp3": recording_bytes(b"ten"),
                "seria/inne/w1.wav": recording_bytes(b"one"),
                "seria/opis.txt": b"x",
                "__MACOSX/seria/._w2.mp3": b"junk",
                "seria/.DS_Store": b"junk",
            },
        )
        folder = tmp_path / "out" / "seria"
        result = extract_series(archive, folder)
        assert [p.name for p in result.recordings] == ["w1.wav", "w2.mp3", "w10.mp3"]
        assert (folder / "w10.mp3").read_bytes() == recording_bytes(b"ten")
        assert result.skipped == ("opis.txt",)
        assert sorted(p.name for p in folder.iterdir()) == [
            "w1.wav",
            "w10.mp3",
            "w2.mp3",
        ]

    def test_reports_unreadable_recordings(self, tmp_path: Path) -> None:
        archive = _zip(
            tmp_path / "s.zip",
            {"a.mp3": recording_bytes(), "pusty.mp3": b"", "zly.wav": b"tekst"},
        )
        result = extract_series(archive, tmp_path / "s")
        assert [p.name for p in result.recordings] == ["a.mp3"]
        assert result.unreadable == ("pusty.mp3", "zly.wav")

    def test_same_names_get_numbers(self, tmp_path: Path) -> None:
        archive = _zip(
            tmp_path / "s.zip",
            {"a/x.mp3": recording_bytes(b"1"), "b/x.mp3": recording_bytes(b"22")},
        )
        result = extract_series(archive, tmp_path / "s")
        assert sorted(p.name for p in result.recordings) == ["x (2).mp3", "x.mp3"]

    def test_reimport_keeps_existing_recordings_and_projects(
        self, tmp_path: Path
    ) -> None:
        archive = _zip(
            tmp_path / "s.zip",
            {"a.mp3": recording_bytes(b"a"), "b.mp3": recording_bytes(b"b")},
        )
        folder = tmp_path / "s"
        extract_series(archive, folder)
        project_for(folder / "a.mp3").write_text("{}", encoding="utf-8")
        again = extract_series(archive, folder)
        assert again.extracted == ()
        assert [p.name for p in again.recordings] == ["a.mp3", "b.mp3"]
        assert project_for(folder / "a.mp3").is_file()

    def test_different_file_with_same_name_is_not_overwritten(
        self, tmp_path: Path
    ) -> None:
        folder = tmp_path / "s"
        _touch(folder, "a.mp3")  # inny rozmiar - inne nagranie
        archive = _zip(tmp_path / "s.zip", {"a.mp3": recording_bytes(b"xyz")})
        result = extract_series(archive, folder)
        assert (folder / "a.mp3").read_bytes() == recording_bytes()
        assert [p.name for p in result.extracted] == ["a (2).mp3"]

    def test_unsafe_names_stay_inside_folder(self, tmp_path: Path) -> None:
        archive = _zip(
            tmp_path / "s.zip",
            {"../../evil.mp3": b"e", "/abs.mp3": recording_bytes()},
        )
        folder = tmp_path / "out"
        result = extract_series(archive, folder)
        assert all(path.parent == folder for path in result.recordings)
        assert [path.name for path in result.recordings] == ["abs.mp3"]
        assert result.unsafe == ("../../evil.mp3",)
        assert not (tmp_path / "evil.mp3").exists()
        assert not (folder / "evil.mp3").exists()

    def test_archive_without_recordings(self, tmp_path: Path) -> None:
        archive = _zip(tmp_path / "s.zip", {"a.txt": b"x"})
        with pytest.raises(ProjectError):
            extract_series(archive, tmp_path / "s")

    def test_broken_archive(self, tmp_path: Path) -> None:
        archive = tmp_path / "s.zip"
        archive.write_bytes(b"not a zip")
        with pytest.raises(ProjectError) as exc_info:
            extract_series(archive, tmp_path / "cel" / "s")
        assert not (tmp_path / "cel").exists()
        assert "nie jest archiwum ZIP" in exc_info.value.user_message
        assert "zip" in exc_info.value.details

    def test_failed_import_keeps_existing_folder(self, tmp_path: Path) -> None:
        archive = _zip(tmp_path / "s.zip", {"a.txt": b"x"})
        (tmp_path / "s").mkdir()
        with pytest.raises(ProjectError):
            extract_series(archive, tmp_path / "s")
        assert (tmp_path / "s").is_dir()


def _recorder(seen: list[ExtractStatus]):
    def progress(status: ExtractStatus) -> bool:
        seen.append(status)
        return True

    return progress


class TestExtractProgress:
    def test_reports_files_and_bytes(self, tmp_path: Path) -> None:
        archive = _zip(tmp_path / "s.zip", {"a1.mp3": b"x" * 10, "a2.mp3": b"y" * 5})
        seen: list[ExtractStatus] = []
        extract_series(archive, tmp_path / "out", _recorder(seen))
        assert seen[0] == ExtractStatus(0, 2, 0, 15)
        assert seen[-1] == ExtractStatus(2, 2, 15, 15)
        assert [s.bytes_done for s in seen] == sorted(s.bytes_done for s in seen)

    def test_reimport_counts_existing_recordings(self, tmp_path: Path) -> None:
        archive = _zip(tmp_path / "s.zip", {"a1.mp3": b"x" * 10})
        extract_series(archive, tmp_path / "out")
        seen: list[ExtractStatus] = []
        extract_series(archive, tmp_path / "out", _recorder(seen))
        assert seen[-1] == ExtractStatus(1, 1, 10, 10)

    def test_cancel_keeps_finished_and_drops_partial(self, tmp_path: Path) -> None:
        archive = _zip(
            tmp_path / "s.zip", {"a1.mp3": b"x" * 10, "a2.mp3": b"y" * (3 << 20)}
        )
        folder = tmp_path / "out"

        def progress(status: ExtractStatus) -> bool:
            # Przerwij w trakcie drugiego nagrania (po pierwszej porcji).
            return status.bytes_done <= 10

        with pytest.raises(ExtractionCancelled):
            extract_series(archive, folder, progress)
        assert sorted(p.name for p in folder.iterdir()) == ["a1.mp3"]
