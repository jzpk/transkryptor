"""Automatyczny słownik ASR z form serii i kwestionariusza (zgłoszenie #122, bez Qt).

W serii nagrań z jednej miejscowości te same formy gwarowe i nazwy wracają
w kolejnych wywiadach. Lista automatyczna podsuwa Whisperowi (``hotwords``)
formy, które transkrybent już poprawił w innych projektach serii:

- tylko z projektów **poprawionych** - sprawdzono co najmniej
  ``CORRECTED_SHARE`` nagrania (zakresy weryfikacji), bo surowy szkic
  zwróciłby do podpowiedzi błędy ASR,
- tylko z wypowiedzi informatora (dokument bez mówców - cały tekst),
- tylko formy **nietypowe**: nieznane słownikowi (Morfeusz 2) albo nazwy
  własne pisane wielką literą w środku zdania, występujące w co najmniej
  ``MIN_PROJECTS`` projektach; bez Morfeusza - tylko nazwy własne.

Do tego nazwy własne z kwestionariusza (wielka litera nie na początku
zdania). Lista nie trafia do słownika projektu - liczy ją panel ASR przy
szkicu, a hasła wpisane ręcznie mają pierwszeństwo w limicie znaków
(``build_hotwords``).

Wczytanie projektów serii trwa, więc :class:`SeriesFormsCache` pamięta
formy każdego pliku i wczytuje ponownie tylko pliki zmienione od
poprzedniego razu (czas zmiany i rozmiar); jest bezpieczna dla wątków.
"""

from __future__ import annotations

import threading
from collections import Counter
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass
from pathlib import Path

from transkryptor.corpus.concordance import informant_ranges
from transkryptor.corpus.forms import sort_key, word_spans
from transkryptor.corpus.projects import CorpusProject
from transkryptor.corpus.series import audio_files, project_for
from transkryptor.document import verification
from transkryptor.document.project import ProjectState, load_project
from transkryptor.document.search import restrict_to
from transkryptor.errors import AppError

# Projekt jest poprawiony, gdy sprawdzono co najmniej tyle nagrania.
CORRECTED_SHARE = 0.8
# Forma musi wystąpić w tylu poprawionych projektach serii.
MIN_PROJECTS = 2
# Krótsze formy (``a``, ``no``, ``to``) nie pomagają rozpoznaniu.
MIN_FORM_LENGTH = 3
_SENTENCE_END = ".?!…"

# Czy słownik zna formę (Morfeusz: jakakolwiek interpretacja poza ``ign``).
Known = Callable[[str], bool]
# Czy słowo pisane wielką literą może być nazwą własną.
Proper = Callable[[str], bool]
# Długość nagrania w ms (None - nie udało się jej odczytać).
DurationOf = Callable[[Path], int | None]


@dataclass(frozen=True)
class ProjectForms:
    """Formy z wypowiedzi informatora jednego poprawionego projektu.

    ``counts`` - forma w zapisie z tekstu (bez znaczników indeksu górnego
    ``^``) i liczba wystąpień; ``names`` - formy pisane wielką literą
    w środku zdania (kandydaci na nazwy własne).
    """

    counts: dict[str, int]
    names: frozenset[str]


def is_corrected(state: ProjectState, duration_ms: int | None) -> bool:
    """Czy sprawdzono co najmniej ``CORRECTED_SHARE`` nagrania projektu.

    Bez długości nagrania liczy się zasięg szkicu ASR i kotwic czasowych.
    """
    total = duration_ms or _known_span_ms(state)
    return verification.coverage(state.verified, total) >= CORRECTED_SHARE


def _known_span_ms(state: ProjectState) -> int:
    ends = [anchor.end_ms for anchor in state.anchors]
    if state.asr is not None:
        ends.extend(int(segment.end_s * 1000) for segment in state.asr.segments)
    return max(ends, default=0)


def project_forms(state: ProjectState, path: Path | None = None) -> ProjectForms:
    """Formy informatora z tekstu projektu (dokument bez mówców - cały tekst)."""
    text = state.text
    spans = list(word_spans(text))
    if state.paragraph_speakers:
        spans = restrict_to(spans, informant_ranges(CorpusProject(path, state)))
    counts: Counter[str] = Counter()
    names: set[str] = set()
    for start, end in spans:
        form = text[start:end]
        if len(form) < MIN_FORM_LENGTH:
            continue
        counts[form] += 1
        if form[0].isupper() and not _starts_sentence(text, start):
            names.add(form)
    return ProjectForms(dict(counts), frozenset(names))


def _starts_sentence(text: str, start: int) -> bool:
    """Słowo na początku akapitu albo po kropce, pytajniku, wykrzykniku."""
    before = text[:start].rstrip(" \t\"'„”«»(")
    return not before or before[-1] == "\n" or before[-1] in _SENTENCE_END


def series_candidates(
    projects: Iterable[ProjectForms],
    known: Known | None = None,
    proper: Proper | None = None,
) -> list[str]:
    """Nietypowe formy z co najmniej ``MIN_PROJECTS`` projektów, od najlepszych.

    Kolejność: liczba projektów, potem liczba wystąpień, potem alfabetycznie.
    ``known`` - słownik form ogólnopolskich (None - brak Morfeusza: tylko
    nazwy własne), ``proper`` - dodatkowe sprawdzenie nazw własnych.
    """
    in_projects: Counter[str] = Counter()
    occurrences: Counter[str] = Counter()
    spelling: dict[str, Counter[str]] = {}
    names: set[str] = set()
    for forms in projects:
        seen: set[str] = set()
        for form, count in forms.counts.items():
            key = form.casefold()
            occurrences[key] += count
            spelling.setdefault(key, Counter())[form] += count
            seen.add(key)
        in_projects.update(seen)
        names.update(name.casefold() for name in forms.names)
    chosen: list[tuple[int, int, str]] = []
    for key, project_count in in_projects.items():
        if project_count < MIN_PROJECTS:
            continue
        if key in names:
            form = next(f for f, _ in spelling[key].most_common() if f[0].isupper())
            if proper is not None and not proper(form):
                continue
        elif known is None or known(key):
            continue
        else:
            form = spelling[key].most_common(1)[0][0]
        chosen.append((project_count, occurrences[key], form))
    chosen.sort(key=lambda item: (-item[0], -item[1], sort_key(item[2])))
    return [form for _, _, form in chosen]


def questionnaire_names(questions: Iterable[str]) -> list[str]:
    """Nazwy własne z kwestionariusza: wielka litera nie na początku zdania."""
    found: dict[str, str] = {}
    for question in questions:
        for start, end in word_spans(question):
            word = question[start:end]
            if (
                len(word) >= MIN_FORM_LENGTH
                and word[0].isupper()
                and not _starts_sentence(question, start)
            ):
                found.setdefault(word.casefold(), word)
    return list(found.values())


def auto_vocabulary(
    candidates: Iterable[str],
    questionnaire: Iterable[str] = (),
    excluded: Iterable[str] = (),
) -> tuple[str, ...]:
    """Lista automatyczna: nazwy z kwestionariusza, potem formy serii.

    Bez powtórzeń i bez haseł wykluczonych przez użytkownika (bez względu
    na wielkość liter). Limit znaków nakłada dopiero ``build_hotwords``.
    """
    skip = {word.casefold() for word in excluded}
    words: list[str] = []
    for word in [*questionnaire_names(questionnaire), *candidates]:
        key = word.casefold()
        if key not in skip:
            skip.add(key)
            words.append(word)
    return tuple(words)


def series_projects(recording: Path) -> list[Path]:
    """Istniejące projekty pozostałych nagrań z folderu nagrania (serii)."""
    recordings = audio_files(recording.parent)
    projects = [
        project_for(other, recordings)
        for other in recordings
        if other.name != recording.name
    ]
    return [path for path in projects if path.is_file()]


class SeriesFormsCache:
    """Formy poprawionych projektów serii z pamięcią podręczną plików."""

    def __init__(
        self,
        duration_of: DurationOf,
        load: Callable[[Path], ProjectState] = load_project,
    ) -> None:
        self._duration_of = duration_of
        self._load = load
        self._lock = threading.Lock()
        self._entries: dict[Path, tuple[tuple[int, int], ProjectForms | None]] = {}

    def forms(self, paths: Sequence[Path]) -> list[ProjectForms]:
        """Formy poprawionych projektów spośród ``paths``.

        Wczytuje tylko pliki nowe albo zmienione; projekty nieczytelne
        i niepoprawione są pomijane.
        """
        found: list[ProjectForms] = []
        with self._lock:
            for path in paths:
                forms = self._forms_of(path)
                if forms is not None:
                    found.append(forms)
        return found

    def _forms_of(self, path: Path) -> ProjectForms | None:
        try:
            stat = path.stat()
        except OSError:
            return None
        key = (stat.st_mtime_ns, stat.st_size)
        cached = self._entries.get(path)
        if cached is not None and cached[0] == key:
            return cached[1]
        forms = self._read(path)
        self._entries[path] = (key, forms)
        return forms

    def _read(self, path: Path) -> ProjectForms | None:
        try:
            state = self._load(path)
        except (AppError, OSError):
            return None
        project = CorpusProject(path, state)
        audio = project.audio_path()
        duration = self._duration_of(audio) if audio is not None else None
        if not is_corrected(state, duration):
            return None
        return project_forms(state, path)


__all__ = [
    "CORRECTED_SHARE",
    "MIN_PROJECTS",
    "ProjectForms",
    "SeriesFormsCache",
    "auto_vocabulary",
    "is_corrected",
    "project_forms",
    "questionnaire_names",
    "series_candidates",
    "series_projects",
]
