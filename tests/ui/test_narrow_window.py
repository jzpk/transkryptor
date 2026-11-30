"""Okno w wąskim układzie: najmniejsza szerokość i zawijanie wierszy (#99)."""

import pytest
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from transkryptor.ui.main_window import MainWindow
from transkryptor.ui.wrap_row import ElidedLabel, WrapRow

SAMPLE_MP3 = "tests/fixtures/audio/sample.mp3"
# Pół ekranu 1920 px, z zapasem na ramkę okna.
MAX_MIN_WIDTH = 900


def _row(*texts: str) -> QHBoxLayout:
    row = QHBoxLayout()
    for text in texts:
        row.addWidget(QPushButton(text))
    return row


def test_wrap_row_moves_extra_part_below_when_narrow(qtbot) -> None:
    row = WrapRow(_row("Odtwórz", "00:00 / 01:30"), _row("Tempo", "A", "B", "Pętla"))
    container = QWidget()
    QVBoxLayout(container).addWidget(row)
    qtbot.addWidget(container)
    container.show()
    wide = row.sizeHint().width()
    assert row.minimumSizeHint().width() < wide
    container.resize(wide + 50, 200)
    qtbot.waitUntil(lambda: not row.wrapped)
    container.resize(row.minimumSizeHint().width() + 20, 200)
    qtbot.waitUntil(lambda: row.wrapped)


def test_elided_label_keeps_full_text_in_tooltip(qtbot) -> None:
    text = "Niewyeksportowane zmiany - eksportuj DOCX (Ctrl+E)"
    label = ElidedLabel(text)
    qtbot.addWidget(label)
    label.show()
    assert label.minimumSizeHint().width() < QLabel(text).minimumSizeHint().width()
    label.resize(label.minimumSizeHint().width(), label.sizeHint().height())
    qtbot.waitUntil(lambda: label.toolTip() == text)
    assert label.text() == text
    label.resize(label.sizeHint().width(), label.sizeHint().height())
    qtbot.waitUntil(lambda: label.toolTip() == "")


@pytest.mark.parametrize("with_audio", [False, True])
def test_main_window_fits_half_of_a_full_hd_screen(
    add_window, qtbot, with_audio
) -> None:
    window = add_window(MainWindow())
    window.show()
    if with_audio:
        window._on_import_audio(SAMPLE_MP3)
        qtbot.waitUntil(lambda: window.player_bar.has_media, timeout=10000)
    window.editor.setPlainText("niewyeksportowana praca")
    assert window.minimumSizeHint().width() <= MAX_MIN_WIDTH
    assert window.statusBar().minimumSizeHint().width() <= MAX_MIN_WIDTH

    window.resize(MAX_MIN_WIDTH, 700)
    bar = window.player_bar
    qtbot.waitUntil(
        lambda: bar.play_button.geometry().right()
        < bar.position_slider.geometry().left()
    )
    assert bar.time_label.width() >= bar.time_label.sizeHint().width()


def test_compact_button_keeps_only_the_icon_when_narrow(qtbot) -> None:
    from transkryptor.ui.status_links import report_button

    button = report_button()
    container = QWidget()
    QVBoxLayout(container).addWidget(button)
    qtbot.addWidget(container)
    container.show()
    full = button.sizeHint().width()
    assert button.minimumSizeHint().width() < full
    assert button.text() == button.accessibleName() != ""
    container.resize(full + 40, 60)
    qtbot.waitUntil(lambda: button.width() >= full)
    container.resize(button.minimumSizeHint().width() + 20, 60)
    qtbot.waitUntil(lambda: button.width() < full)
    assert button.text() and button.toolTip()
