"""Sekcje arkusza stylów motywu: listy, przewijanie, zakładki, fokus i reszta.

Składa je ``stylesheet`` w ``ui/theme_stylesheet.py``.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from transkryptor.ui.theme import Tokens


def lists(t: Tokens) -> str:
    """Listy i tabele."""
    return f"""
/* --- listy -------------------------------------------------------------- */
QListWidget {{
    background: {t.surface};
    color: {t.text};
    border: 1px solid {t.border};
    border-radius: 8px;
    padding: 4px;
    outline: none;
}}
QListWidget[flat="true"] {{
    border: none;
    border-top: 1px solid {t.border};
    border-radius: 0;
    border-bottom-left-radius: 10px;
    border-bottom-right-radius: 10px;
}}
QListWidget::item {{
    padding: 5px 6px;
    border-radius: 6px;
}}
QListWidget::item:hover {{
    background: {t.surface_alt};
}}
QListWidget::item:selected {{
    background: {t.accent_soft};
    color: {t.accent_text};
}}

"""


def scrolling(t: Tokens) -> str:
    """Suwak, pasek postępu i przewijanie."""
    return f"""
/* --- suwak, postęp, przewijanie ----------------------------------------- */
QSlider::groove:horizontal {{
    height: 4px;
    background: {t.border};
    border-radius: 2px;
}}
QSlider::sub-page:horizontal {{
    background: {t.accent};
    border-radius: 2px;
}}
QSlider::handle:horizontal {{
    background: {t.surface};
    border: 2px solid {t.accent};
    width: 12px;
    height: 12px;
    margin: -6px 0;
    border-radius: 8px;
}}
QSlider::handle:horizontal:hover {{
    background: {t.accent_soft};
}}
QSlider::sub-page:horizontal:disabled {{
    background: {t.border};
}}
QSlider::handle:horizontal:disabled {{
    border-color: {t.border_strong};
    background: {t.surface_alt};
}}
QProgressBar {{
    background: {t.surface_alt};
    border: none;
    border-radius: 4px;
    max-height: 8px;
    min-height: 8px;
}}
QProgressBar::chunk {{
    background: {t.accent};
    border-radius: 4px;
}}
QScrollBar:vertical {{
    background: transparent;
    width: 10px;
    margin: 2px;
}}
QScrollBar:horizontal {{
    background: transparent;
    height: 10px;
    margin: 2px;
}}
QScrollBar::handle:vertical, QScrollBar::handle:horizontal {{
    background: {t.border_strong};
    border-radius: 3px;
    min-height: 24px;
    min-width: 24px;
}}
QScrollBar::handle:vertical:hover, QScrollBar::handle:horizontal:hover {{
    background: {t.text_muted};
}}
QScrollBar::add-line, QScrollBar::sub-line {{
    width: 0; height: 0;
}}
QScrollBar::add-page, QScrollBar::sub-page {{
    background: transparent;
}}

"""


def tabs(t: Tokens) -> str:
    """Zakładki."""
    return f"""
/* --- zakładki ----------------------------------------------------------- */
QTabWidget::pane {{
    background: {t.surface};
    border: 1px solid {t.border};
    border-radius: 8px;
    top: -1px;
}}
QTabBar::tab {{
    background: transparent;
    color: {t.text_muted};
    border: none;
    border-bottom: 2px solid transparent;
    padding: 6px 14px;
}}
QTabBar::tab:hover {{
    color: {t.text};
}}
QTabBar::tab:selected {{
    color: {t.text};
    border-bottom-color: {t.accent};
    font-weight: 600;
}}

"""


def other(t: Tokens) -> str:
    """Pozostałe elementy (menu, pasek stanu...)."""
    return f"""
/* --- pozostałe ---------------------------------------------------------- */
QFrame[role="divider"] {{
    background: {t.border};
}}
QCheckBox {{
    spacing: 8px;
    color: {t.text};
    padding: 2px 0;
}}
QSplitter::handle {{
    background: transparent;
}}
QSplitter::handle:hover {{
    background: {t.accent_soft};
}}
QDockWidget {{
    color: {t.text};
    font-weight: 600;
}}
QDockWidget::title {{
    background: {t.surface};
    border-bottom: 1px solid {t.border};
    border-left: 1px solid {t.border};
    padding: 8px 12px;
    text-align: left;
}}
QDockWidget > QWidget {{
    font-weight: normal;
}}
QScrollArea {{
    background: transparent;
    border: none;
}}
QWidget#asr_panel_content, QWidget#settings_page {{
    background: {t.surface};
}}
QWidget#asr_panel {{
    background: {t.surface};
    border-left: 1px solid {t.border};
}}
QStatusBar {{
    background: {t.surface};
    border-top: 1px solid {t.border};
    color: {t.text_muted};
}}
QStatusBar::item {{
    border: none;
}}
QStatusBar QLabel {{
    padding: 2px 8px;
}}
"""


def focus_stylesheet(t: Tokens) -> str:
    """Widoczny fokus klawiatury we wszystkich motywach.

    Obramowanie zastępuje przezroczyste (bez zmiany rozmiaru elementu),
    a przyciski narzędzi i pola wyboru dostają też tło - fokus widać
    niezależnie od rozróżniania kolorów.
    """
    return f"""
/* --- fokus klawiatury ---------------------------------------------------- */
QToolButton:focus {{
    border: 1px solid {t.accent};
    background: {t.accent_soft};
}}
QCheckBox:focus, QRadioButton:focus {{
    background: {t.accent_soft};
    border-radius: 4px;
}}
QListWidget:focus, QTableWidget:focus, QTreeWidget:focus,
QPlainTextEdit:focus, QSpinBox:focus {{
    border: 1px solid {t.accent};
}}
QSlider:focus {{
    background: {t.accent_soft};
    border-radius: 4px;
}}
"""
