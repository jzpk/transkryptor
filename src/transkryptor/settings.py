"""Model ustawień użytkownika (bez zależności od Qt).

Ustawienia są niemutowalnymi dataclassami z wartościami domyślnymi
i zakresami. Trwałość (``QSettings``) zapewnia warstwa UI
(``ui/settings_store.py``), która przekazuje tu płaski słownik klucz → wartość.
Odczyt nigdy nie rzuca wyjątku: każde brakujące, uszkodzone lub spoza zakresu
pole dostaje wartość domyślną, a pozostałe pola są zachowane (ACC-18).

Kolejne funkcje dodają własne pola i sekcje: nowe pole w dataclassie
i wpis ``SettingField`` w ``_FIELDS`` - bez zmian w mechanizmie zapisu.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field, fields, replace
from typing import Any

from transkryptor.asr.engine import DEVICES
from transkryptor.asr.models import DEFAULT_MODEL, MODELS
from transkryptor.audio.processing import CHANNEL_BOTH, CHANNELS, AudioFilters
from transkryptor.audio.spectrogram import (
    MAX_HZ_CHOICES,
    WIDEBAND,
    WINDOWS,
    SpectrogramOptions,
)
from transkryptor.document.metadata import (
    DEFAULT_FIELDS,
    MetadataField,
    decode_fields,
)
from transkryptor.export.options import UNTIMED_INTERPOLATE, UNTIMED_MODES
from transkryptor.export.superscript import MODES as SUPERSCRIPT_MODES
from transkryptor.export.superscript import UNICODE
from transkryptor.i18n import LANGUAGES
from transkryptor.notation.ellipsis import DEFAULT_ELLIPSIS_STYLE, EllipsisStyle
from transkryptor.notation.regions import region_keys
from transkryptor.notation.validator import enabled_codes
from transkryptor.settings_values import (
    SettingField,
    Snippet,
    coerce,
    decode_bool_map,
    decode_shortcut_map,
    decode_snippets,
)

SCHEMA_VERSION = 1
SCHEMA_VERSION_KEY = "schema_version"


@dataclass(frozen=True)
class PlayerSettings:
    """Ustawienia odtwarzacza (milisekundy)."""

    skip_ms: int = 3000
    auto_rewind_enabled: bool = True
    auto_rewind_ms: int = 1500
    # Pauza przy pisaniu w edytorze i wznowienie po chwili bez pisania (#124).
    pause_while_typing: bool = False
    typing_resume_ms: int = 1000
    segment_preroll_ms: int = 500
    # Podczas odtwarzania edytor przewija się do aktywnego segmentu.
    follow_playback: bool = True
    # Fala dźwiękowa rozwinięta pod suwakiem (zapamiętane zwinięcie).
    waveform_visible: bool = True
    # Menu „Dźwięk” odtwarzacza: głośność (%) i filtry odsłuchu.
    volume_pct: int = 100
    normalize_audio: bool = False
    audio_channel: str = CHANNEL_BOTH
    highpass_filter: bool = False
    # Spektrogram pod falą: rozwinięcie, zakres częstotliwości i okno analizy.
    spectrogram_visible: bool = False
    spectrogram_max_hz: int = 5000
    spectrogram_window: str = WIDEBAND

    @property
    def spectrogram(self) -> SpectrogramOptions:
        return SpectrogramOptions(self.spectrogram_max_hz, self.spectrogram_window)

    @property
    def audio_filters(self) -> AudioFilters:
        return AudioFilters(
            normalize=self.normalize_audio,
            channel=self.audio_channel,
            highpass=self.highpass_filter,
        )


THEME_SYSTEM = "system"
THEME_LIGHT = "light"
THEME_DARK = "dark"
# Wysoki kontrast: czarne tło, biały tekst i wyraźne obramowania.
THEME_HIGH_CONTRAST = "high_contrast"
THEMES = (THEME_SYSTEM, THEME_LIGHT, THEME_DARK, THEME_HIGH_CONTRAST)

# Język interfejsu: ``system`` (za językiem systemu) albo kod z ``i18n.LANGUAGES``.
LANGUAGE_SYSTEM = "system"
LANGUAGE_CHOICES = (LANGUAGE_SYSTEM, *LANGUAGES)


@dataclass(frozen=True)
class AppearanceSettings:
    """Motyw (``THEMES``), język i skala interfejsu, ograniczenie animacji.

    Język i skala interfejsu (w procentach) działają od następnego
    uruchomienia programu. ``reduce_motion`` wyłącza animacje (np. pulsującą
    ramkę samouczków).
    """

    theme: str = THEME_SYSTEM
    language: str = LANGUAGE_SYSTEM
    ui_scale_pct: int = 100
    reduce_motion: bool = False


@dataclass(frozen=True)
class EditorSettings:
    """Czcionka edytora; wartości puste/zerowe oznaczają czcionkę domyślną.

    ``autocomplete`` włącza podpowiedzi wstawek i słów z dokumentu,
    ``warnings_visible`` - rozwinięta lista ostrzeżeń pod edytorem
    (zapamiętane zwinięcie).
    ``zoom_pct`` to powiększenie tekstu edytora niezależne od interfejsu.
    """

    font_family: str = ""
    font_size_pt: int = 0
    autocomplete: bool = False
    warnings_visible: bool = True
    zoom_pct: int = 100


@dataclass(frozen=True)
class NotationSettings:
    """Konwencje zapisu notacji (wartości ``EllipsisStyle``)."""

    ellipsis_style: str = DEFAULT_ELLIPSIS_STYLE.value

    @property
    def ellipsis(self) -> EllipsisStyle:
        return EllipsisStyle(self.ellipsis_style)


@dataclass(frozen=True)
class ValidatorSettings:
    """Włączone reguły walidatora: JSON ``{kod: true/false}`` z nadpisaniami.

    Pusty napis oznacza zestaw domyślny; brak kodu w słowniku - wartość
    domyślną tej reguły (nowe reguły dostają ją automatycznie).
    """

    overrides_spec: str = ""

    @property
    def overrides(self) -> dict[str, bool]:
        decoded = decode_bool_map(self.overrides_spec)
        return decoded if decoded is not None else {}

    @property
    def enabled(self) -> frozenset[str]:
        return enabled_codes(self.overrides)


@dataclass(frozen=True)
class ShortcutSettings:
    """Skróty różne od domyślnych: JSON ``{id akcji: [skróty]}``.

    Pusta lista oznacza akcję bez skrótu; brak akcji - skróty domyślne.
    Zapis skrótów jak w ``QKeySequence`` (np. ``Ctrl+Shift+A``).
    """

    overrides_spec: str = ""

    @property
    def overrides(self) -> dict[str, list[str]]:
        decoded = decode_shortcut_map(self.overrides_spec)
        return decoded if decoded is not None else {}


@dataclass(frozen=True)
class SnippetSettings:
    """Wstawki użytkownika: JSON listy ``{"text": …, "shortcut": …}``."""

    spec: str = ""

    @property
    def snippets(self) -> tuple[Snippet, ...]:
        decoded = decode_snippets(self.spec)
        return decoded if decoded is not None else ()


@dataclass(frozen=True)
class ProjectSettings:
    """Autozapis bieżącej pracy (sekundy), dzienny cel pracy, folder zapisu
    i blokada projektu na wspólnym folderze (``lock_files``).

    ``save_dir`` - folder zapisu wybrany przez użytkownika, nadrzędny wobec
    folderu projektu; pusty = ``Dokumenty/Transkryptor`` (``ui.save_location``).
    Zmienia się na folder, w którym użytkownik zapisał plik.
    """

    autosave_enabled: bool = True
    autosave_interval_s: int = 60
    # Dzienny cel: minuty nagrania przetranskrybowane w ciągu dnia (0 - bez celu).
    daily_goal_min: int = 0
    save_dir: str = ""
    # Plik blokady obok otwartego projektu (wspólny folder, #126).
    lock_files: bool = True


@dataclass(frozen=True)
class ReviewSettings:
    """Recenzja (faza 14): podpis autora komentarzy, zapamiętany z okna komentarza."""

    comment_author: str = ""


@dataclass(frozen=True)
class ProfileSettings:
    """Nazwa aktywnego profilu notacji (``transkryptor.profiles``).

    Bieżące ustawienia notacji są roboczą kopią aktywnego profilu.
    """

    active: str = ""


@dataclass(frozen=True)
class TutorialSettings:
    """Samouczki: ``show_on_start`` - przewodnik „Pierwsze kroki” przy starcie.

    Pole wyłącza się samo po ukończeniu albo pominięciu dowolnego samouczka;
    użytkownik może je znów włączyć w ustawieniach (zakładka „Samouczki”).
    """

    show_on_start: bool = True


@dataclass(frozen=True)
class MetadataSettings:
    """Pola metryczki zespołu: JSON z ``document.metadata.encode_fields``.

    Pusty napis oznacza zestaw domyślny.
    """

    fields_spec: str = ""

    @property
    def fields(self) -> tuple[MetadataField, ...]:
        decoded = decode_fields(self.fields_spec)
        return decoded if decoded is not None else DEFAULT_FIELDS


@dataclass(frozen=True)
class ExportSettings:
    """Eksport (faza 12): szablon DOCX i domyślne opcje „Eksportuj jako…”.

    ``template_path`` pusty = szablon wbudowany. ``last_format`` to klucz
    formatu z ``export/registry.py`` ostatnio wybrany w oknie eksportu.
    ``template_questions`` - odpowiedzi pod pytaniami szablonu (zgł. #134).
    ``readiness_check`` - raport „Gotowość do oddania” przed eksportem.
    """

    template_path: str = ""
    template_questions: bool = False
    superscript_mode: str = UNICODE
    untimed_mode: str = UNTIMED_INTERPOLATE
    last_format: str = "docx"
    readiness_check: bool = True


@dataclass(frozen=True)
class AsrSettings:
    """Model ASR, katalog modeli, urządzenie i globalny słownik.

    ``models_root`` pusty oznacza katalog domyślny w danych użytkownika;
    ``vocabulary`` to hasła rozdzielone znakami nowej linii.
    """

    model_key: str = DEFAULT_MODEL.key
    models_root: str = ""
    device: str = "auto"
    vocabulary: str = ""
    # Słownik automatyczny: formy poprawionych projektów serii i nazwy
    # z kwestionariusza dopełniają słownik ręczny (zgłoszenie #122).
    auto_vocabulary: bool = True
    # Transkrypcja fragmentami: mniej pamięci RAM przy długich nagraniach.
    chunked: bool = False
    # Słowa z czasami i pewnością (faza 11): podkreślenie niepewnych słów
    # o pewności poniżej progu (w procentach; orientacyjny - faza 15).
    word_timestamps: bool = True
    # Podział szkicu na mówców (diaryzacja) - działa po pobraniu modelu.
    diarize: bool = True
    # Liczba mówców w nagraniu; 0 - wyznaczana automatycznie. Domyślnie
    # wywiad: badacz i informator.
    diarize_speakers: int = 2
    show_uncertain_words: bool = True
    word_threshold_pct: int = 40
    # Zapis szkicu: skróty Whispera („np.”, „tzw.”) w pełnym brzmieniu
    # i zapis mowy - małe litery, bez przecinków i kropek.
    expand_abbreviations: bool = True
    lowercase_plain: bool = True
    # Zapis dosłowny: przykład stylu w prompcie Whispera - powtórzenia
    # i fatyczne „nie?” zostają w szkicu.
    verbatim: bool = True
    # Układ „pytanie - odpowiedź”: zdania ze znakiem zapytania - badacz,
    # pozostałe - informator (zamiast podziału na mówców według głosu).
    qa_layout: bool = False
    # Region/gwara wybrany w panelu ASR (``notation.regions``): zaznacza
    # reguły fonetyczne typowe dla regionu; pusty - bez regionu.
    region: str = ""

    @property
    def word_threshold(self) -> float:
        return self.word_threshold_pct / 100

    @property
    def vocabulary_words(self) -> tuple[str, ...]:
        return split_vocabulary(self.vocabulary)


def split_vocabulary(text: str) -> tuple[str, ...]:
    """Hasła słownika ASR z tekstu: po jednym w linii, bez pustych."""
    return tuple(line.strip() for line in text.splitlines() if line.strip())


@dataclass(frozen=True)
class Settings:
    player: PlayerSettings = field(default_factory=PlayerSettings)
    editor: EditorSettings = field(default_factory=EditorSettings)
    notation: NotationSettings = field(default_factory=NotationSettings)
    validator: ValidatorSettings = field(default_factory=ValidatorSettings)
    shortcuts: ShortcutSettings = field(default_factory=ShortcutSettings)
    snippets: SnippetSettings = field(default_factory=SnippetSettings)
    project: ProjectSettings = field(default_factory=ProjectSettings)
    metadata: MetadataSettings = field(default_factory=MetadataSettings)
    export: ExportSettings = field(default_factory=ExportSettings)
    appearance: AppearanceSettings = field(default_factory=AppearanceSettings)
    asr: AsrSettings = field(default_factory=AsrSettings)
    review: ReviewSettings = field(default_factory=ReviewSettings)
    tutorial: TutorialSettings = field(default_factory=TutorialSettings)
    profiles: ProfileSettings = field(default_factory=ProfileSettings)


SKIP_RANGE_MS = (500, 30_000)
AUTO_REWIND_RANGE_MS = (0, 10_000)
TYPING_RESUME_RANGE_MS = (300, 5_000)
SEGMENT_PREROLL_RANGE_MS = (0, 5_000)
VOLUME_RANGE_PCT = (0, 100)
FONT_SIZE_RANGE_PT = (6, 48)  # 0 = domyślny, poza zakresem
EDITOR_ZOOM_RANGE_PCT = (50, 300)
EDITOR_ZOOM_STEP_PCT = 10
UI_SCALE_RANGE_PCT = (100, 200)
UI_SCALE_STEP_PCT = 25
AUTOSAVE_INTERVAL_RANGE_S = (30, 600)
DAILY_GOAL_RANGE_MIN = (1, 600)
WORD_THRESHOLD_RANGE_PCT = (5, 95)
DIARIZE_SPEAKERS_RANGE = (0, 8)  # 0 = automatycznie
ELLIPSIS_STYLES = tuple(style.value for style in EllipsisStyle)
MODEL_KEYS = tuple(model.key for model in MODELS)

_FIELDS: tuple[SettingField, ...] = (
    SettingField("player", "skip_ms", int, *SKIP_RANGE_MS),
    SettingField("player", "auto_rewind_enabled", bool),
    SettingField("player", "auto_rewind_ms", int, *AUTO_REWIND_RANGE_MS),
    SettingField("player", "pause_while_typing", bool),
    SettingField("player", "typing_resume_ms", int, *TYPING_RESUME_RANGE_MS),
    SettingField("player", "segment_preroll_ms", int, *SEGMENT_PREROLL_RANGE_MS),
    SettingField("player", "follow_playback", bool),
    SettingField("player", "waveform_visible", bool),
    SettingField("player", "volume_pct", int, *VOLUME_RANGE_PCT),
    SettingField("player", "normalize_audio", bool),
    SettingField("player", "audio_channel", str, choices=CHANNELS),
    SettingField("player", "highpass_filter", bool),
    SettingField("player", "spectrogram_visible", bool),
    SettingField(
        "player", "spectrogram_max_hz", int, min(MAX_HZ_CHOICES), max(MAX_HZ_CHOICES)
    ),
    SettingField("player", "spectrogram_window", str, choices=WINDOWS),
    SettingField("editor", "font_family", str),
    SettingField("editor", "font_size_pt", int, *FONT_SIZE_RANGE_PT, allow_zero=True),
    SettingField("editor", "autocomplete", bool),
    SettingField("editor", "warnings_visible", bool),
    SettingField("editor", "zoom_pct", int, *EDITOR_ZOOM_RANGE_PCT),
    SettingField("notation", "ellipsis_style", str, choices=ELLIPSIS_STYLES),
    SettingField(
        "validator",
        "overrides_spec",
        str,
        validate=lambda raw: decode_bool_map(raw) is not None,
    ),
    SettingField(
        "shortcuts",
        "overrides_spec",
        str,
        validate=lambda raw: decode_shortcut_map(raw) is not None,
    ),
    SettingField(
        "snippets", "spec", str, validate=lambda raw: decode_snippets(raw) is not None
    ),
    SettingField("project", "autosave_enabled", bool),
    SettingField("project", "autosave_interval_s", int, *AUTOSAVE_INTERVAL_RANGE_S),
    SettingField(
        "project", "daily_goal_min", int, *DAILY_GOAL_RANGE_MIN, allow_zero=True
    ),
    SettingField("project", "save_dir", str),
    SettingField("project", "lock_files", bool),
    SettingField(
        "metadata",
        "fields_spec",
        str,
        validate=lambda raw: decode_fields(raw) is not None,
    ),
    SettingField("export", "template_path", str),
    SettingField("export", "template_questions", bool),
    SettingField("export", "superscript_mode", str, choices=SUPERSCRIPT_MODES),
    SettingField("export", "untimed_mode", str, choices=UNTIMED_MODES),
    SettingField("export", "last_format", str),
    SettingField("export", "readiness_check", bool),
    SettingField("appearance", "theme", str, choices=THEMES),
    SettingField("appearance", "language", str, choices=LANGUAGE_CHOICES),
    SettingField("appearance", "ui_scale_pct", int, *UI_SCALE_RANGE_PCT),
    SettingField("appearance", "reduce_motion", bool),
    SettingField("asr", "model_key", str, choices=MODEL_KEYS),
    SettingField("asr", "models_root", str),
    SettingField("asr", "device", str, choices=DEVICES),
    SettingField("asr", "vocabulary", str),
    SettingField("asr", "auto_vocabulary", bool),
    SettingField("asr", "chunked", bool),
    SettingField("asr", "word_timestamps", bool),
    SettingField("asr", "diarize", bool),
    SettingField("asr", "diarize_speakers", int, *DIARIZE_SPEAKERS_RANGE),
    SettingField("asr", "show_uncertain_words", bool),
    SettingField("asr", "word_threshold_pct", int, *WORD_THRESHOLD_RANGE_PCT),
    SettingField("asr", "expand_abbreviations", bool),
    SettingField("asr", "lowercase_plain", bool),
    SettingField("asr", "verbatim", bool),
    SettingField("asr", "qa_layout", bool),
    SettingField("asr", "region", str, choices=region_keys()),
    SettingField("review", "comment_author", str),
    SettingField("tutorial", "show_on_start", bool),
    SettingField("profiles", "active", str),
)


def to_mapping(settings: Settings) -> dict[str, object]:
    """Spłaszcza ustawienia do słownika ``sekcja/pole`` → wartość."""
    mapping: dict[str, object] = {SCHEMA_VERSION_KEY: SCHEMA_VERSION}
    for spec in _FIELDS:
        mapping[spec.key] = getattr(getattr(settings, spec.section), spec.name)
    return mapping


def from_mapping(mapping: Mapping[str, Any]) -> Settings:
    """Odtwarza ustawienia ze słownika, zastępując błędne pola domyślnymi.

    Akceptuje też wartości tekstowe (``"3000"``, ``"true"``) - tak zwraca je
    ``QSettings`` w formacie INI. Nieznane klucze są ignorowane.
    """
    sections: dict[str, dict[str, object]] = {
        section.name: {} for section in fields(Settings)
    }
    for spec in _FIELDS:
        if spec.key not in mapping:
            continue
        value = coerce(spec, mapping[spec.key])
        if value is not None:
            sections[spec.section][spec.name] = value
    defaults = Settings()
    return Settings(
        **{
            name: replace(getattr(defaults, name), **values)
            for name, values in sections.items()
        }
    )


RECENT_PROJECTS_LIMIT = 8


def push_recent(
    paths: list[str], path: str, limit: int = RECENT_PROJECTS_LIMIT
) -> list[str]:
    """Lista ostatnich projektów z ``path`` na początku, bez duplikatów."""
    return [path, *(p for p in paths if p != path)][:limit]
