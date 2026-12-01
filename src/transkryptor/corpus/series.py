"""Seria nagrań: folder z nagraniami transkrybowanymi po kolei (bez Qt).

Seria to zwykły folder z nagraniami - bez osobnego pliku opisu. Projekt
nagrania leży obok niego pod tą samą nazwą (``wywiad_01.mp3`` →
``wywiad_01.transkr``), więc kolejność i postęp serii wynikają z samych
plików: następne nagranie to kolejne w porządku naturalnym nazw
(``wywiad_2`` przed ``wywiad_10``), a gotowe - to, które ma projekt.
Folder serii jest też zwykłym folderem korpusu (``corpus/projects.py``).

:func:`extract_series` rozpakowuje do folderu nagrania z archiwum ZIP.
Bierze tylko pliki obsługiwanych formatów, pod bezpiecznymi nazwami (bez
katalogów z archiwum, ``safe_name``), z limitem rozmiaru elementu, i zapisuje
je atomowo - przerwane rozpakowanie nie zostawia uciętego nagrania. Nagranie
o tej samej nazwie i rozmiarze, które już jest w folderze (ponowny import
tego samego archiwum), zostaje bez zmian; inny plik o tej nazwie dostaje
nazwę z numerem (``wywiad (2).mp3``).

Rozpakowanie zgłasza postęp (pliki i bajty) funkcji ``progress``; gdy ta
zwróci False, przerywa się wyjątkiem :class:`ExtractionCancelled`. Plik
w trakcie zapisu znika (zapis atomowy), a nagrania rozpakowane w całości
zostają - ponowny import je pomija.
"""

from __future__ import annotations

import math
import re
import shutil
import zipfile
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

from transkryptor.audio.formats import SUPPORTED_FORMATS_LABEL, is_audio
from transkryptor.audio.probe import is_decodable
from transkryptor.document.pack_checks import safe_name
from transkryptor.document.project import PROJECT_SUFFIX
from transkryptor.errors import ProjectError
from transkryptor.fileio import SizeLimitError, atomic_output_raw, limited_chunks
from transkryptor.i18n import tr

ZIP_SUFFIX = ".zip"
# Największe nagranie w archiwum i zapas wolnego miejsca po rozpakowaniu.
MAX_RECORDING_BYTES = 16 * 1024**3
DISK_MARGIN_BYTES = 256 * 1024 * 1024
_COPY_CHUNK = 1 << 20
_DIGITS = re.compile(r"(\d+)")


@dataclass(frozen=True)
class SeriesImport:
    """Wynik rozpakowania: nagrania serii i pominięte pliki archiwum."""

    folder: Path
    recordings: tuple[Path, ...]
    # Nowo rozpakowane nagrania (bez tych, które już były w folderze).
    extracted: tuple[Path, ...]
    skipped: tuple[str, ...] = ()
    # Pliki nagrań w folderze, z których nie da się odczytać dźwięku (#102).
    unreadable: tuple[str, ...] = ()
    # Wpisy ze ścieżką wychodzącą poza archiwum (``../``) - pominięte (#110).
    unsafe: tuple[str, ...] = ()


@dataclass(frozen=True)
class ExtractStatus:
    """Postęp rozpakowania: gotowe nagrania i bajty z wszystkich."""

    files_done: int
    files_total: int
    bytes_done: int
    bytes_total: int


# ``progress(status)`` w trakcie rozpakowania; False - przerwij.
ExtractProgress = Callable[[ExtractStatus], bool]


class ExtractionCancelled(Exception):
    """Rozpakowanie przerwane przez użytkownika."""


@dataclass(frozen=True)
class SeriesPosition:
    """Miejsce nagrania w serii (numer od 1) i liczba gotowych projektów."""

    number: int
    total: int
    done: int
    next_recording: Path | None


def natural_key(path: Path) -> tuple[tuple[int, int | str], ...]:
    """Klucz sortowania nazw z liczbami po wartości (``2`` przed ``10``)."""
    parts = _DIGITS.split(path.name.casefold())
    return tuple(
        (0, int(part)) if part.isdigit() else (1, part) for part in parts if part
    )


def audio_files(folder: Path) -> list[Path]:
    """Pliki nagrań w folderze wg rozszerzenia (bez podfolderów i ukrytych)."""
    try:
        entries = list(folder.iterdir())
    except OSError:
        return []
    recordings = [
        entry
        for entry in entries
        if not entry.name.startswith(".") and is_audio(entry) and entry.is_file()
    ]
    return sorted(recordings, key=natural_key)


def series_recordings(folder: Path) -> list[Path]:
    """Nagrania serii po kolei - bez plików, których nie da się odczytać (#102).

    Uszkodzone, puste albo niebędące nagraniem pliki nie liczą się do serii
    ani do jej licznika; ``unreadable_recordings`` je wymienia.
    """
    return [path for path in audio_files(folder) if is_decodable(path)]


def unreadable_recordings(folder: Path) -> list[Path]:
    """Pliki z rozszerzeniem nagrania, z których nie da się odczytać dźwięku."""
    return [path for path in audio_files(folder) if not is_decodable(path)]


def project_for(recording: Path, recordings: Sequence[Path] = ()) -> Path:
    """Plik projektu nagrania w folderze serii.

    Zwykle ``<nazwa>.transkr``; gdy w serii jest inne nagranie o tej samej
    nazwie bez rozszerzenia (``a.mp3`` i ``a.wav``), projekt zachowuje
    rozszerzenie nagrania (``a.mp3.transkr``), żeby się nie nadpisywały.
    """
    stem = recording.stem.casefold()
    twins = [
        other
        for other in recordings
        if other.stem.casefold() == stem and other.name != recording.name
    ]
    if twins:
        return recording.with_name(f"{recording.name}{PROJECT_SUFFIX}")
    return recording.with_suffix(PROJECT_SUFFIX)


def series_position(recording: Path) -> SeriesPosition | None:
    """Miejsce nagrania w serii jego folderu (None - nagranie poza serią).

    Serią jest folder z co najmniej dwoma nagraniami.
    """
    recordings = series_recordings(recording.parent)
    names = [path.name for path in recordings]
    if len(recordings) < 2 or recording.name not in names:
        return None
    index = names.index(recording.name)
    done = sum(1 for path in recordings if project_for(path, recordings).is_file())
    following = recordings[index + 1] if index + 1 < len(recordings) else None
    return SeriesPosition(index + 1, len(recordings), done, following)


def first_unfinished(recordings: Sequence[Path]) -> Path | None:
    """Pierwsze nagranie bez projektu, a gdy wszystkie mają - pierwsze."""
    for recording in recordings:
        if not project_for(recording, recordings).is_file():
            return recording
    return recordings[0] if recordings else None


# --- rozpakowanie archiwum -----------------------------------------------------


def extract_series(
    archive_path: Path, folder: Path, progress: ExtractProgress | None = None
) -> SeriesImport:
    """Rozpakowuje nagrania z archiwum ZIP do ``folder`` (tworzy go, gdy trzeba).

    Błąd odczytu archiwum, zapisu albo brak nagrań → ``ProjectError``,
    a foldery utworzone dla serii, które zostały puste, są usuwane;
    przerwanie przez ``progress`` → :class:`ExtractionCancelled`.
    """
    created = _missing_folders(folder)
    try:
        folder.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(archive_path) as archive:
            members, skipped, unsafe = _audio_members(archive)
            if not members:
                raise _no_recordings(archive_path)
            _check_space(members, folder)
            extracted = _extract_all(
                archive, members, folder, _Tracker(members, progress)
            )
    except ProjectError:
        _remove_empty(created)
        raise
    except SizeLimitError as exc:
        _remove_empty(created)
        raise _invalid(archive_path) from exc
    except (OSError, zipfile.BadZipFile, ValueError) as exc:
        _remove_empty(created)
        raise _invalid(archive_path, exc) from exc
    return SeriesImport(
        folder,
        tuple(series_recordings(folder)),
        tuple(extracted),
        tuple(skipped),
        tuple(path.name for path in unreadable_recordings(folder)),
        tuple(unsafe),
    )


def _missing_folders(folder: Path) -> list[Path]:
    """Foldery, które ``mkdir(parents=True)`` utworzy - od najgłębszego."""
    missing: list[Path] = []
    for candidate in (folder, *folder.parents):
        if candidate.exists():
            break
        missing.append(candidate)
    return missing


def _remove_empty(folders: Sequence[Path]) -> None:
    """Usuwa puste foldery utworzone dla nieudanego importu."""
    for candidate in folders:
        try:
            candidate.rmdir()
        except OSError:
            return  # niepusty albo już usunięty - wyżej też zostaje


def _audio_members(
    archive: zipfile.ZipFile,
) -> tuple[list[zipfile.ZipInfo], list[str], list[str]]:
    """Nagrania w archiwum (po kolei), pominięte pliki i niebezpieczne wpisy.

    Pomija katalogi, pliki ukryte i systemowe (``__MACOSX``, ``.DS_Store``)
    bez wymieniania ich - użytkownik ich nie widzi w archiwum. Wpisy ze
    ścieżką wychodzącą poza archiwum (``../``) są wymieniane osobno.
    """
    members: list[zipfile.ZipInfo] = []
    skipped: list[str] = []
    unsafe: list[str] = []
    for info in archive.infolist():
        path = PurePosixPath(info.filename.replace("\\", "/"))
        parts = path.parts
        if info.is_dir() or not parts:
            continue
        if ".." in parts:
            unsafe.append(info.filename)
            continue
        if any(part.startswith(".") or part == "__MACOSX" for part in parts):
            continue
        if is_audio(parts[-1]) and safe_name(parts[-1]):
            members.append(info)
        else:
            skipped.append(parts[-1])
    members.sort(key=lambda info: natural_key(Path(info.filename)))
    return members, skipped, unsafe


def _check_space(members: Sequence[zipfile.ZipInfo], folder: Path) -> None:
    """Nagrania mieszczą się w limicie elementu i na dysku (z zapasem)."""
    for info in members:
        if info.file_size > MAX_RECORDING_BYTES:
            raise SizeLimitError(MAX_RECORDING_BYTES)
    needed = sum(info.file_size for info in members)
    if needed + DISK_MARGIN_BYTES > shutil.disk_usage(folder).free:
        raise ProjectError(
            user_message=tr(
                "series.error.no_space", size=math.ceil(needed / (1024 * 1024))
            ),
            retry_hint=tr("series.error.no_space.hint"),
        )


class _Tracker:
    """Liczy rozpakowane pliki i bajty i zgłasza je funkcji postępu."""

    def __init__(
        self, members: Sequence[zipfile.ZipInfo], progress: ExtractProgress | None
    ) -> None:
        self._progress = progress
        self._files_total = len(members)
        self._bytes_total = sum(info.file_size for info in members)
        self._files = 0
        self._bytes = 0
        self._report()

    def add_bytes(self, count: int) -> None:
        self._bytes += count
        self._report()

    def file_done(self, size: int, written: int) -> None:
        """Nagranie gotowe; ``size - written`` bajtów pominiętych (już było)."""
        self._files += 1
        self._bytes += size - written
        self._report()

    def _report(self) -> None:
        if self._progress is None:
            return
        status = ExtractStatus(
            self._files, self._files_total, self._bytes, self._bytes_total
        )
        if not self._progress(status):
            raise ExtractionCancelled


def _extract_all(
    archive: zipfile.ZipFile,
    members: Sequence[zipfile.ZipInfo],
    folder: Path,
    tracker: _Tracker,
) -> list[Path]:
    taken: set[str] = set()
    extracted: list[Path] = []
    for info in members:
        name = safe_name(PurePosixPath(info.filename.replace("\\", "/")).name)
        target = _target(folder, name, info.file_size, taken)
        taken.add(target.name.casefold())
        if target.is_file() and target.stat().st_size == info.file_size:
            tracker.file_done(info.file_size, 0)  # nagranie z wcześniejszego importu
            continue
        written = _extract(archive, info, target, tracker)
        extracted.append(target)
        tracker.file_done(info.file_size, written)
    return extracted


def _target(folder: Path, name: str, size: int, taken: set[str]) -> Path:
    """Wolna nazwa w folderze: ta sama albo z numerem (``a (2).mp3``).

    Istniejący plik o tym samym rozmiarze to nagranie z poprzedniego importu
    - zostaje pod swoją nazwą (i nie jest rozpakowywany ponownie).
    """
    path = Path(name)
    number = 1
    while True:
        candidate = folder / (
            name if number == 1 else f"{path.stem} ({number}){path.suffix}"
        )
        if candidate.name.casefold() not in taken and (
            not candidate.exists()
            or (candidate.is_file() and candidate.stat().st_size == size)
        ):
            return candidate
        number += 1


def _extract(
    archive: zipfile.ZipFile, info: zipfile.ZipInfo, target: Path, tracker: _Tracker
) -> int:
    """Element archiwum zapisany atomowo; dłuższy niż w nagłówku → błąd.

    Zwraca liczbę zapisanych bajtów. Przerwanie w trakcie usuwa plik
    tymczasowy - nie zostaje ucięte nagranie.
    """
    written = 0
    with archive.open(info) as source, atomic_output_raw(target) as handle:
        chunks = iter(lambda: source.read(_COPY_CHUNK), b"")
        for chunk in limited_chunks(chunks, info.file_size):
            handle.write(chunk)
            written += len(chunk)
            tracker.add_bytes(len(chunk))
    return written


def _no_recordings(path: Path) -> ProjectError:
    return ProjectError(
        user_message=tr(
            "series.error.empty", name=path.name, formats=SUPPORTED_FORMATS_LABEL
        ),
        retry_hint=tr("series.error.empty.hint"),
    )


def _invalid(path: Path, exc: Exception | None = None) -> ProjectError:
    """Archiwum nie do rozpakowania; techniczna przyczyna - w szczegółach."""
    if isinstance(exc, zipfile.BadZipFile):
        reason = tr("series.error.not_zip")
    elif isinstance(exc, OSError) and exc.strerror:
        reason = exc.strerror  # komunikat systemu w języku systemu
    else:
        reason = ""
    return ProjectError(
        user_message=tr("series.error.invalid", name=path.name, reason=reason),
        retry_hint=tr("series.error.invalid.hint"),
        details=str(exc or ""),
    )
