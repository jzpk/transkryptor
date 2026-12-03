"""Motyw wizualny aplikacji: paleta kolorów, arkusz stylów i czcionka.

Jedno źródło prawdy dla wyglądu. Widżety nie ustawiają kolorów same -
oznaczają się właściwościami (``card``, ``role``, ``variant``, ``tone``),
a arkusz QSS nadaje im wygląd. Dzięki temu motyw jasny i ciemny różnią się
wyłącznie tokenami w ``LIGHT``/``DARK``.

Bazą jest styl Fusion: wygląda tak samo na Windows i Linuksie i w pełni
respektuje arkusz stylów.

Motyw wysokiego kontrastu (``HIGH_CONTRAST``) ma czarne tło, biały tekst
i żółty akcent; wszystkie stany (fokus, ostrzeżenia, sukces) są w nim
dodatkowo odróżnialne obramowaniem albo wzorem, nie tylko kolorem.
"""

from __future__ import annotations

import os
from dataclasses import dataclass

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QFont, QGuiApplication, QPalette
from PySide6.QtWidgets import QApplication, QWidget

from transkryptor.settings import THEME_DARK, THEME_HIGH_CONTRAST, THEME_LIGHT
from transkryptor.ui.theme_stylesheet import stylesheet

#: Zmienna środowiskowa wymuszająca motyw (``light``/``dark``/``high_contrast``) zamiast
#: ustawienia systemu; jawny wybór w oknie „Ustawienia…” ma pierwszeństwo.
THEME_ENV = "TRANSKRYPTOR_THEME"


@dataclass(frozen=True)
class Tokens:
    """Kolory motywu (#RRGGBB)."""

    name: str
    bg: str  # tło okna
    surface: str  # karty, edytor, listy
    surface_alt: str  # najechanie, tła pomocnicze
    border: str
    border_strong: str
    text: str
    text_muted: str
    accent: str
    accent_hover: str
    accent_pressed: str
    accent_soft: str  # zaznaczenie w listach, tło wciśniętego przycisku
    accent_text: str  # tekst na ``accent_soft``
    on_accent: str  # tekst na ``accent``
    success: str
    success_soft: str
    warning: str
    warning_soft: str
    danger: str
    danger_soft: str


LIGHT = Tokens(
    name="light",
    bg="#F3F4F7",
    surface="#FFFFFF",
    surface_alt="#EEF0F4",
    border="#E1E4EA",
    border_strong="#C9CED7",
    text="#1D2129",
    text_muted="#5E6878",
    accent="#4A5BD4",
    accent_hover="#3E4FC2",
    accent_pressed="#3442A6",
    accent_soft="#E7EAFB",
    accent_text="#2E3B99",
    on_accent="#FFFFFF",
    success="#1B7F4C",
    success_soft="#E2F3E9",
    warning="#946200",
    warning_soft="#FFF3D3",
    danger="#C0392B",
    danger_soft="#FCE7E4",
)

DARK = Tokens(
    name="dark",
    bg="#15171C",
    surface="#1E2128",
    surface_alt="#292D36",
    border="#30343D",
    border_strong="#444A55",
    text="#E5E7EB",
    text_muted="#99A2AF",
    accent="#7D8CFF",
    accent_hover="#909DFF",
    accent_pressed="#6B7AEF",
    accent_soft="#2B3163",
    accent_text="#C9CFFF",
    on_accent="#10131F",
    success="#4DC38A",
    success_soft="#1B3327",
    warning="#E2B341",
    warning_soft="#3A2F12",
    danger="#F0766B",
    danger_soft="#3E201D",
)

# Kontrast tekstu do tła co najmniej 7:1 (WCAG AAA), także dla tekstu
# pomocniczego i kolorów stanów.
HIGH_CONTRAST = Tokens(
    name="high_contrast",
    bg="#000000",
    surface="#000000",
    surface_alt="#1A1A1A",
    border="#FFFFFF",
    border_strong="#FFFFFF",
    text="#FFFFFF",
    text_muted="#E0E0E0",
    accent="#FFD700",
    accent_hover="#FFE34D",
    accent_pressed="#E6C200",
    accent_soft="#3D3300",
    accent_text="#FFFFFF",
    on_accent="#000000",
    success="#7CFF7C",
    success_soft="#0F3A0F",
    warning="#FFB347",
    warning_soft="#3D2600",
    danger="#FF8080",
    danger_soft="#3D0F0F",
)

_current: Tokens = LIGHT


def tokens() -> Tokens:
    """Tokeny aktywnego motywu (np. do kolorowania ikon i rysowania)."""
    return _current


def detect_tokens(app: QGuiApplication | None = None) -> Tokens:
    """Wybiera motyw: zmienna ``TRANSKRYPTOR_THEME``, potem ustawienie systemu."""
    forced = os.environ.get(THEME_ENV, "").strip().lower()
    if forced in (THEME_LIGHT, THEME_DARK, THEME_HIGH_CONTRAST):
        return resolve_tokens(forced, app)
    if app is None:
        instance = QGuiApplication.instance()
        app = instance if isinstance(instance, QGuiApplication) else None
    if app is not None:
        scheme = app.styleHints().colorScheme()
        if scheme == Qt.ColorScheme.Dark:
            return DARK
    return LIGHT


def resolve_tokens(choice: str, app: QGuiApplication | None = None) -> Tokens:
    """Tokeny dla wyboru z ustawień (``settings.THEMES``)."""
    if choice == THEME_HIGH_CONTRAST:
        return HIGH_CONTRAST
    if choice == THEME_DARK:
        return DARK
    if choice == THEME_LIGHT:
        return LIGHT
    return detect_tokens(app)


def apply_theme(app: QApplication, theme: Tokens | None = None) -> Tokens:
    """Nadaje aplikacji styl Fusion, paletę, czcionkę i arkusz stylów."""
    global _current
    _current = theme or detect_tokens(app)
    app.setStyle("Fusion")
    app.setPalette(build_palette(_current))
    font = app.font()
    if font.pointSizeF() < 10:
        font.setPointSizeF(10)
    app.setFont(font)
    app.setStyleSheet(stylesheet(_current))
    return _current


def build_palette(t: Tokens) -> QPalette:
    """Paleta Qt zgodna z tokenami - dla elementów rysowanych przez styl."""
    palette = QPalette()
    roles = {
        QPalette.ColorRole.Window: t.bg,
        QPalette.ColorRole.WindowText: t.text,
        QPalette.ColorRole.Base: t.surface,
        QPalette.ColorRole.AlternateBase: t.surface_alt,
        QPalette.ColorRole.Text: t.text,
        QPalette.ColorRole.Button: t.surface,
        QPalette.ColorRole.ButtonText: t.text,
        QPalette.ColorRole.Highlight: t.accent,
        QPalette.ColorRole.HighlightedText: t.on_accent,
        QPalette.ColorRole.ToolTipBase: t.text,
        QPalette.ColorRole.ToolTipText: t.surface,
        QPalette.ColorRole.PlaceholderText: t.text_muted,
        QPalette.ColorRole.Link: t.accent,
        QPalette.ColorRole.Mid: t.border_strong,
        QPalette.ColorRole.Midlight: t.border,
        QPalette.ColorRole.Dark: t.border_strong,
        QPalette.ColorRole.Light: t.surface,
        QPalette.ColorRole.Shadow: "#000000",
    }
    for role, color in roles.items():
        palette.setColor(role, QColor(color))
    disabled = QPalette.ColorGroup.Disabled
    for role in (
        QPalette.ColorRole.WindowText,
        QPalette.ColorRole.Text,
        QPalette.ColorRole.ButtonText,
    ):
        palette.setColor(disabled, role, QColor(t.text_muted))
    palette.setColor(disabled, QPalette.ColorRole.Base, QColor(t.surface_alt))
    palette.setColor(disabled, QPalette.ColorRole.Highlight, QColor(t.border_strong))
    return palette


def set_props(widget: QWidget, **props: str | bool) -> QWidget:
    """Ustawia właściwości używane przez selektory QSS i odświeża styl."""
    for name, value in props.items():
        widget.setProperty(name, value)
    widget.style().unpolish(widget)
    widget.style().polish(widget)
    return widget


def section_font(base: QFont) -> QFont:
    """Czcionka nagłówków sekcji (półgruba, nieco większa)."""
    font = QFont(base)
    font.setPointSizeF(base.pointSizeF() * 1.08)
    font.setWeight(QFont.Weight.DemiBold)
    return font
