"""Arkusz stylów QSS motywu (``ui/theme.py``), złożony z sekcji.

Tu są okna, karty, przyciski, pasek narzędzi i pola edycyjne; listy,
przewijanie, zakładki, pozostałe elementy i fokus - w
``ui/theme_stylesheet_views.py``.

Kolory pochodzą wyłącznie z tokenów motywu, więc motyw jasny, ciemny
i wysokiego kontrastu dzielą ten sam arkusz.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from transkryptor.ui.theme_stylesheet_views import (
    focus_stylesheet,
    lists,
    other,
    scrolling,
    tabs,
)

if TYPE_CHECKING:
    from transkryptor.ui.theme import Tokens


def stylesheet(t: Tokens) -> str:
    """Arkusz stylów dla podanych tokenów."""
    parts = (
        _window,
        _cards,
        _buttons,
        _toolbar,
        _inputs,
        lists,
        scrolling,
        tabs,
        other,
        focus_stylesheet,
    )
    return "".join(part(t) for part in parts)


def _window(t: Tokens) -> str:
    """Okna, okna dialogowe i podpowiedzi."""
    return f"""
QMainWindow, QDialog, QMessageBox {{
    background: {t.bg};
}}
/* Przyciski OK/Anuluj bez ikon motywu systemu - jak reszta programu. */
QDialogButtonBox {{
    dialogbuttonbox-buttons-have-icons: 0;
}}
QWidget#central {{
    background: {t.bg};
}}
QToolTip {{
    background: {t.text};
    color: {t.surface};
    border: none;
    border-radius: 4px;
    padding: 5px 8px;
}}

"""


def _cards(t: Tokens) -> str:
    """Karty i role etykiet."""
    return f"""
/* --- karty i etykiety -------------------------------------------------- */
QFrame[card="true"] {{
    background: {t.surface};
    border: 1px solid {t.border};
    border-radius: 10px;
}}
QFrame[card="true"] QLabel {{
    background: transparent;
}}
QLabel[role="section"] {{
    color: {t.text};
    font-weight: 600;
}}
QLabel[role="caption"] {{
    color: {t.text_muted};
    font-size: 8.5pt;
    font-weight: 600;
    letter-spacing: 0.5px;
}}
QLabel[role="muted"] {{
    color: {t.text_muted};
}}
QLabel[role="title"] {{
    color: {t.text};
    font-weight: 600;
}}
QLabel[role="badge"] {{
    background: {t.surface_alt};
    color: {t.text_muted};
    border-radius: 9px;
    padding: 1px 8px;
    font-weight: 600;
}}
QLabel[role="badge"][tone="warning"] {{
    background: {t.warning_soft};
    color: {t.warning};
}}
QLabel[role="badge"][tone="success"] {{
    background: {t.success_soft};
    color: {t.success};
}}
QLabel[role="status"] {{
    border-radius: 6px;
    padding: 6px 10px;
    background: {t.surface_alt};
    color: {t.text_muted};
}}
QLabel[role="status"][tone="success"] {{
    background: {t.success_soft};
    color: {t.success};
}}
QLabel[role="status"][tone="warning"] {{
    background: {t.warning_soft};
    color: {t.warning};
}}
QLabel[role="status"][tone="accent"] {{
    background: {t.accent_soft};
    color: {t.accent_text};
}}
QLabel[role="status"][tone="danger"] {{
    background: {t.danger_soft};
    color: {t.danger};
}}
QLabel[role="step"] {{
    background: {t.accent_soft};
    color: {t.accent_text};
    border-radius: 11px;
    min-width: 22px; max-width: 22px;
    min-height: 22px; max-height: 22px;
    font-weight: 700;
    qproperty-alignment: AlignCenter;
}}

"""


def _buttons(t: Tokens) -> str:
    """Przyciski."""
    return f"""
/* --- przyciski ---------------------------------------------------------- */
QPushButton {{
    background: {t.surface};
    color: {t.text};
    border: 1px solid {t.border_strong};
    border-radius: 7px;
    padding: 6px 14px;
    min-height: 20px;
}}
QPushButton:hover {{
    background: {t.surface_alt};
}}
QPushButton:pressed {{
    background: {t.accent_soft};
    border-color: {t.accent};
}}
QPushButton:focus {{
    border-color: {t.accent};
}}
QPushButton:disabled {{
    color: {t.text_muted};
    background: {t.surface_alt};
    border-color: {t.border};
}}
QPushButton[variant="primary"] {{
    background: {t.accent};
    color: {t.on_accent};
    border: 1px solid {t.accent};
    font-weight: 600;
}}
QPushButton[variant="primary"]:hover {{
    background: {t.accent_hover};
    border-color: {t.accent_hover};
}}
QPushButton[variant="primary"]:pressed {{
    background: {t.accent_pressed};
}}
QPushButton[variant="primary"]:disabled {{
    background: {t.surface_alt};
    color: {t.text_muted};
    border-color: {t.border};
    font-weight: 600;
}}
QPushButton[variant="ghost"] {{
    background: transparent;
    border-color: transparent;
    color: {t.text_muted};
}}
QPushButton[variant="ghost"]:hover {{
    background: {t.surface_alt};
    color: {t.text};
}}
QPushButton[variant="ghost"]:disabled {{
    background: transparent;
}}
QPushButton[variant="danger"] {{
    color: {t.danger};
}}
QPushButton[variant="danger"]:hover {{
    background: {t.danger_soft};
    border-color: {t.danger};
}}

"""


def _toolbar(t: Tokens) -> str:
    """Pasek narzędzi."""
    return f"""
/* --- pasek narzędzi ----------------------------------------------------- */
QToolBar {{
    background: {t.surface};
    border: none;
    border-bottom: 1px solid {t.border};
    padding: 6px 12px;
    spacing: 2px;
}}
QToolBar::separator {{
    background: {t.border};
    width: 1px;
    margin: 6px 8px;
}}
QToolBar QLabel[role="caption"] {{
    padding: 0 6px 0 2px;
}}
QToolButton {{
    background: transparent;
    color: {t.text};
    border: 1px solid transparent;
    border-radius: 7px;
    padding: 5px 9px;
}}
QToolButton:hover {{
    background: {t.surface_alt};
}}
QToolButton:pressed, QToolButton:checked {{
    background: {t.accent_soft};
    color: {t.accent_text};
}}
QToolButton:disabled {{
    color: {t.text_muted};
}}
QToolButton[variant="primary"] {{
    background: {t.accent};
    color: {t.on_accent};
    font-weight: 600;
    padding: 5px 12px;
}}
QToolButton[variant="primary"]:hover {{
    background: {t.accent_hover};
}}
QToolButton[variant="primary"]:pressed {{
    background: {t.accent_pressed};
}}
QToolButton[variant="primary"]:disabled {{
    background: {t.surface_alt};
    color: {t.text_muted};
}}

/* Menu „Więcej poleceń”: ikona ☰ sama mówi, że to lista - bez strzałki. */
QToolButton#more_button::menu-indicator,
QToolButton#notation_more_button::menu-indicator,
QToolButton#tutorial_button::menu-indicator {{
    image: none;
    width: 0;
}}

QToolButton#rules_toggle, QToolButton#waveform_toggle {{
    color: {t.accent_text};
    padding: 3px 6px;
}}
QToolButton#rules_toggle:checked, QToolButton#waveform_toggle:checked {{
    background: transparent;
}}
QToolButton#rules_toggle:hover, QToolButton#waveform_toggle:hover {{
    background: {t.accent_soft};
}}

"""


def _inputs(t: Tokens) -> str:
    """Pola edycyjne."""
    return f"""
/* --- pola edycyjne ------------------------------------------------------ */
QLineEdit, QDateEdit, QComboBox {{
    background: {t.surface};
    color: {t.text};
    border: 1px solid {t.border_strong};
    border-radius: 7px;
    padding: 5px 8px;
    min-height: 20px;
    selection-background-color: {t.accent};
    selection-color: {t.on_accent};
}}
QLineEdit:hover, QDateEdit:hover, QComboBox:hover {{
    border-color: {t.text_muted};
}}
QLineEdit:focus, QDateEdit:focus, QComboBox:focus {{
    border: 1px solid {t.accent};
}}
QLineEdit:disabled, QDateEdit:disabled, QComboBox:disabled {{
    background: {t.surface_alt};
    color: {t.text_muted};
    border-color: {t.border};
}}
QComboBox::drop-down, QDateEdit::drop-down {{
    border: none;
    width: 22px;
}}
QComboBox QAbstractItemView {{
    background: {t.surface};
    border: 1px solid {t.border};
    border-radius: 6px;
    padding: 4px;
    selection-background-color: {t.accent_soft};
    selection-color: {t.accent_text};
    outline: none;
}}
QTextEdit#editor {{
    background: {t.surface};
    color: {t.text};
    border: none;
    border-top: 1px solid {t.border};
    border-bottom-left-radius: 10px;
    border-bottom-right-radius: 10px;
    selection-background-color: {t.accent};
    selection-color: {t.on_accent};
}}

"""
