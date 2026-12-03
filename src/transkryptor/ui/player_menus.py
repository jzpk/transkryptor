"""Menu karty odtwarzacza: „Dźwięk” i postęp weryfikacji nagrania.

``SoundMenu`` ustawia głośność i filtry odsłuchu (``audio/processing.py``);
``VerificationButton`` pokazuje procent sprawdzonego nagrania i menu akcji
``ui/verification.py``.
"""

from __future__ import annotations

from dataclasses import replace

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QAction, QActionGroup
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QMenu,
    QSlider,
    QToolButton,
    QWidget,
    QWidgetAction,
)

from transkryptor.audio.player import AudioPlayer
from transkryptor.audio.processing import CHANNELS
from transkryptor.i18n import tr
from transkryptor.settings import PlayerSettings
from transkryptor.ui import icons


def menu_button(object_name: str, menu: QMenu, icon: str) -> QToolButton:
    """Przycisk z tekstem i ikoną, który od razu otwiera ``menu``."""
    button = QToolButton()
    button.setObjectName(object_name)
    button.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
    button.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
    button.setMenu(menu)
    icons.set_icon(button, icon, "text", "text_muted")
    button.setIconSize(icons.ICON_SIZE)
    return button


class SoundMenu(QMenu):
    """Głośność i filtry odsłuchu; ``changed`` - wybór do zapamiętania."""

    changed = Signal()

    def __init__(self, player: AudioPlayer, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._player = player
        self.setObjectName("sound_menu")
        row = QWidget()
        row_layout = QHBoxLayout(row)
        row_layout.setContentsMargins(12, 6, 12, 6)
        caption = QLabel(tr("player.sound.volume"))
        self.volume_slider = QSlider(Qt.Orientation.Horizontal)
        self.volume_slider.setRange(0, 100)
        self.volume_slider.setValue(100)
        self.volume_slider.setMinimumWidth(140)
        self.volume_slider.setToolTip(tr("player.sound.volume.tooltip"))
        self.volume_label = QLabel("100%")
        self.volume_label.setMinimumWidth(36)
        row_layout.addWidget(caption)
        row_layout.addWidget(self.volume_slider, stretch=1)
        row_layout.addWidget(self.volume_label)
        volume_action = QWidgetAction(self)
        volume_action.setDefaultWidget(row)
        self.addAction(volume_action)
        self.addSeparator()
        self.normalize_action = self._check(
            "player.sound.normalize", "player.sound.normalize.tooltip"
        )
        self.highpass_action = self._check(
            "player.sound.highpass", "player.sound.highpass.tooltip"
        )
        self.addSeparator()
        self.channel_group = QActionGroup(self)
        self.channel_group.setExclusive(True)
        self.channel_actions: dict[str, QAction] = {}
        for channel in CHANNELS:
            action = self.addAction(tr(f"player.sound.channel.{channel}"))
            action.setCheckable(True)
            action.setData(channel)
            self.channel_group.addAction(action)
            self.channel_actions[channel] = action
        self.channel_actions[CHANNELS[0]].setChecked(True)
        self.setToolTipsVisible(True)
        self.volume_slider.valueChanged.connect(self._on_volume)
        self.volume_slider.sliderReleased.connect(self.changed)
        self.channel_group.triggered.connect(lambda _action: self.changed.emit())

    def _check(self, text_key: str, tooltip_key: str) -> QAction:
        action = self.addAction(tr(text_key))
        action.setCheckable(True)
        action.setToolTip(tr(tooltip_key))
        action.triggered.connect(lambda _checked=False: self.changed.emit())
        return action

    @property
    def channel(self) -> str:
        checked = self.channel_group.checkedAction()
        return str(checked.data()) if checked is not None else CHANNELS[0]

    def set_values(self, settings: PlayerSettings) -> None:
        """Pokazuje ustawienia bez emitowania ``changed``."""
        self.blockSignals(True)
        self.volume_slider.blockSignals(True)
        self.volume_slider.setValue(settings.volume_pct)
        self.volume_slider.blockSignals(False)
        self.normalize_action.setChecked(settings.normalize_audio)
        self.highpass_action.setChecked(settings.highpass_filter)
        action = self.channel_actions.get(settings.audio_channel)
        if action is not None:
            action.setChecked(True)
        self.blockSignals(False)
        self._show_volume(settings.volume_pct)

    def values(self, base: PlayerSettings) -> PlayerSettings:
        return replace(
            base,
            volume_pct=self.volume_slider.value(),
            normalize_audio=self.normalize_action.isChecked(),
            highpass_filter=self.highpass_action.isChecked(),
            audio_channel=self.channel,
        )

    def _on_volume(self, value: int) -> None:
        self._show_volume(value)
        # Przeciąganie zmienia głośność od razu, a zapis - po puszczeniu.
        if not self.volume_slider.isSliderDown():
            self.changed.emit()

    def _show_volume(self, value: int) -> None:
        self._player.set_volume(value / 100)
        self.volume_label.setText(f"{value}%")


class VerificationButton(QToolButton):
    """Procent sprawdzonego nagrania z menu akcji; widoczny tylko z nagraniem."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("verification_button")
        self.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        self.setMenu(QMenu(self))
        icons.set_icon(self, "flag", "text", "text_muted")
        self.setIconSize(icons.ICON_SIZE)
        self.setVisible(False)

    def set_actions(self, actions: list[QAction | None]) -> None:
        """Pozycje menu (None - separator)."""
        menu = self.menu()
        menu.clear()
        for action in actions:
            if action is None:
                menu.addSeparator()
            else:
                menu.addAction(action)

    def set_progress(self, text: str | None, tooltip: str) -> None:
        """Procent sprawdzonego nagrania (None - przycisk schowany)."""
        self.setVisible(text is not None)
        self.setText(text or "")
        self.setToolTip(tooltip)
