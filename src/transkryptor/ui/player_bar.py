"""Karta odtwarzacza nagrań: import, nazwa pliku, transport, pozycja i prędkość.

Menu **Dźwięk** (``SoundMenu``) ustawia głośność i filtry odsłuchu
(``audio/processing.py``); przefiltrowaną kopię nagrania przygotowuje
``ui/audio_filters.py``.

UI jedynie steruje modułem ``audio`` i prezentuje jego stan; nie zawiera
logiki odczytu plików. Publiczne metody (``toggle_play``, ``skip``,
``step_rate``, ``mark_a``/``mark_b``/``toggle_loop``) wywołują zarówno
przyciski karty, jak i skróty klawiaturowe z ``ui/shortcuts.py``.
"""

from __future__ import annotations

from dataclasses import replace

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QAction, QActionGroup
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMenu,
    QPushButton,
    QSlider,
    QToolButton,
    QVBoxLayout,
    QWidget,
    QWidgetAction,
)

from transkryptor.audio.formats import SUPPORTED_FORMATS_LABEL, file_dialog_filter
from transkryptor.audio.player import AudioPlayer
from transkryptor.audio.processing import CHANNELS
from transkryptor.document.project import PlayerState
from transkryptor.i18n import tr
from transkryptor.settings import PlayerSettings
from transkryptor.ui import icons
from transkryptor.ui.layout import shrinkable
from transkryptor.ui.shortcuts import (
    LOOP_A,
    LOOP_B,
    LOOP_TOGGLE,
    PLAY_PAUSE,
    RATE_DOWN,
    RATE_UP,
    action_tooltip,
)
from transkryptor.ui.theme import set_props
from transkryptor.ui.wrap_row import WrapRow

PLAYBACK_RATES: tuple[tuple[str, float], ...] = (
    ("0.5x", 0.5),
    ("0.75x", 0.75),
    ("1x", 1.0),
    ("1.25x", 1.25),
    ("1.5x", 1.5),
    ("2x", 2.0),
)
DEFAULT_RATE_INDEX = 2  # 1x


def _clamp(value: int | None, maximum: int) -> int | None:
    return None if value is None else max(0, min(value, maximum))


def format_ms(milliseconds: int) -> str:
    """Formatuje milisekundy jako mm:ss."""
    total_seconds = max(0, milliseconds // 1000)
    return f"{total_seconds // 60:02d}:{total_seconds % 60:02d}"


def format_loop(start_ms: int | None, end_ms: int | None) -> str:
    """Etykieta zakresu pętli, np. „A 01:12 - B 01:18”; pusta bez znaczników."""
    if start_ms is None:
        return ""
    label = f"A {format_ms(start_ms)}"
    if end_ms is not None:
        label += f" - B {format_ms(end_ms)}"
    return label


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


class PlayerBar(QFrame):
    """Karta sterowania odtwarzaniem umieszczana nad edytorem."""

    import_requested = Signal(str)  # ścieżka wybranego nagrania
    media_available_changed = Signal(bool)
    loop_points_changed = Signal()  # punkty A-B albo stan pętli
    sound_changed = Signal()  # głośność albo filtry w menu „Dźwięk”

    def __init__(
        self,
        player: AudioPlayer,
        settings: PlayerSettings | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._player = player
        self._settings = settings or PlayerSettings()
        self._seeking = False
        self._has_media = False
        self._loop_a: int | None = None
        self._loop_b: int | None = None
        self._pending_state: PlayerState | None = None

        set_props(self, card=True)
        self.setObjectName("player_bar")

        self._build_transport()
        self._build_sound_and_verification()
        self._build_layout()

        self._connect_signals()

    def _build_transport(self) -> None:
        """Import, odtwarzanie, suwak pozycji, czas, tempo i pętla A-B."""
        self.import_button = QPushButton(tr("player.import"))
        self.import_button.setObjectName("player_import_button")
        icons.set_icon(self.import_button, "import", "text", "text_muted")
        self.import_button.setIconSize(icons.ICON_SIZE)
        self.import_button.setToolTip(
            tr("player.import.tooltip", formats=SUPPORTED_FORMATS_LABEL)
        )
        self.play_button = QPushButton(tr("player.play"))
        self.play_button.setObjectName("player_play_button")
        set_props(self.play_button, variant="primary")
        self._set_play_icon(playing=False)
        self.play_button.setIconSize(icons.ICON_SIZE)
        # Stała szerokość: przycisk nie skacze przy zmianie „Odtwórz”/„Pauza”.
        self.play_button.setMinimumWidth(116)
        self.play_button.setEnabled(False)
        self.position_slider = QSlider(Qt.Orientation.Horizontal)
        self.position_slider.setEnabled(False)
        self.time_label = QLabel("00:00 / 00:00")
        set_props(self.time_label, role="muted")
        time_font = self.time_label.font()
        time_font.setFamily("monospace")
        time_font.setStyleHint(time_font.StyleHint.Monospace)
        self.time_label.setFont(time_font)
        self.rate_combo = QComboBox()
        self.rate_combo.setObjectName("player_rate_combo")
        for label, _rate in PLAYBACK_RATES:
            self.rate_combo.addItem(label)
        self.rate_combo.setCurrentIndex(DEFAULT_RATE_INDEX)
        self.rate_combo.setEnabled(False)

        self.loop_a_button = QPushButton("A")
        self.loop_b_button = QPushButton("B")
        self.loop_button = QPushButton(tr("player.loop"))
        self.loop_button.setObjectName("player_loop_button")
        self.loop_button.setCheckable(True)
        icons.set_icon(self.loop_button, "loop", "text", "text_muted")
        self.loop_button.setIconSize(icons.ICON_SIZE)
        self.apply_shortcuts({})
        for button in (self.loop_a_button, self.loop_b_button):
            button.setFixedWidth(40)
        for button in (self.loop_a_button, self.loop_b_button, self.loop_button):
            button.setEnabled(False)
        self.loop_label = QLabel()
        set_props(self.loop_label, role="muted")
        self.loop_label.setFont(time_font)

    def _build_sound_and_verification(self) -> None:
        """Menu „Dźwięk”, stan filtrów i menu postępu weryfikacji nagrania."""
        self.sound_menu = SoundMenu(self._player, self)
        self.sound_button = QToolButton()
        self.sound_button.setObjectName("sound_button")
        self.sound_button.setText(tr("player.sound"))
        self.sound_button.setToolTip(tr("player.sound.tooltip"))
        self.sound_button.setToolButtonStyle(
            Qt.ToolButtonStyle.ToolButtonTextBesideIcon
        )
        self.sound_button.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        self.sound_button.setMenu(self.sound_menu)
        icons.set_icon(self.sound_button, "volume", "text", "text_muted")
        self.sound_button.setIconSize(icons.ICON_SIZE)
        # Postęp weryfikacji nagrania (``ui/verification.py``): procent
        # i menu akcji; widoczny tylko z nagraniem.
        self.verification_menu = QMenu(self)
        self.verification_button = QToolButton()
        self.verification_button.setObjectName("verification_button")
        self.verification_button.setToolButtonStyle(
            Qt.ToolButtonStyle.ToolButtonTextBesideIcon
        )
        self.verification_button.setPopupMode(
            QToolButton.ToolButtonPopupMode.InstantPopup
        )
        self.verification_button.setMenu(self.verification_menu)
        icons.set_icon(self.verification_button, "flag", "text", "text_muted")
        self.verification_button.setIconSize(icons.ICON_SIZE)
        self.verification_button.setVisible(False)
        self.sound_status_label = QLabel()
        set_props(self.sound_status_label, role="muted")
        shrinkable(self.sound_status_label)
        self.sound_menu.set_values(self._settings)
        self.sound_menu.changed.connect(self.sound_changed)

    def _build_layout(self) -> None:
        file_icon = QLabel()
        icons.set_pixmap(file_icon, "audio_file", "accent", 28)
        self.file_label = QLabel(tr("player.no_media"))
        set_props(self.file_label, role="title")
        self.file_hint_label = QLabel(tr("player.no_media.hint"))
        set_props(self.file_hint_label, role="muted")
        # Długa nazwa nagrania nie może poszerzać okna (pełna ścieżka w podpowiedzi).
        shrinkable(self.file_label)
        shrinkable(self.file_hint_label)
        file_text = QVBoxLayout()
        file_text.setSpacing(0)
        file_text.addWidget(self.file_label)
        file_text.addWidget(self.file_hint_label)

        header = QHBoxLayout()
        header.setSpacing(10)
        header.addWidget(file_icon)
        header.addLayout(file_text, stretch=1)
        header.addWidget(self.sound_status_label)
        header.addWidget(self.verification_button)
        header.addWidget(self.sound_button)
        header.addWidget(self.import_button)

        rate_caption = QLabel(tr("player.rate"))
        set_props(rate_caption, role="caption")
        # Tempo i pętla A-B w wąskim oknie przechodzą pod suwak (#99).
        transport = QHBoxLayout()
        transport.setSpacing(12)
        transport.addWidget(self.play_button)
        transport.addWidget(self.position_slider, stretch=1)
        transport.addWidget(self.time_label)
        controls = QHBoxLayout()
        controls.setSpacing(12)
        for widget in (rate_caption, self.rate_combo, self.loop_a_button):
            controls.addWidget(widget)
        for widget in (self.loop_b_button, self.loop_button, self.loop_label):
            controls.addWidget(widget)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 12, 16, 14)
        layout.setSpacing(12)
        layout.addLayout(header)
        layout.addWidget(WrapRow(transport, controls, spacing=12))

    def _connect_signals(self) -> None:
        self.import_button.clicked.connect(self._on_import_clicked)
        self.play_button.clicked.connect(self.toggle_play)
        self.rate_combo.currentIndexChanged.connect(self._on_rate_changed)
        self.position_slider.sliderPressed.connect(self._on_seek_start)
        self.position_slider.sliderReleased.connect(self._on_seek_end)
        self.loop_a_button.clicked.connect(self.mark_a)
        self.loop_b_button.clicked.connect(self.mark_b)
        self.loop_button.clicked.connect(self.toggle_loop)
        self._player.position_changed.connect(self._on_position_changed)
        self._player.duration_changed.connect(self._on_duration_changed)
        self._player.playback_state_changed.connect(self._on_playback_changed)
        self._player.loop_changed.connect(self._on_loop_changed)

    @property
    def has_media(self) -> bool:
        """Czy załadowane nagranie ma znany czas trwania (można nim sterować)."""
        return self._has_media

    def state(self) -> PlayerState:
        """Pozycja i pętla A-B do zapisu w projekcie."""
        if self._pending_state is not None:
            return self._pending_state
        return PlayerState(
            position_ms=self._player.position_ms if self._has_media else 0,
            loop_a_ms=self._loop_a,
            loop_b_ms=self._loop_b,
            loop_active=self._player.loop_range is not None,
        )

    def set_waveform(self, widget: QWidget) -> None:
        """Umieszcza falę dźwiękową pod suwakiem (faza 11)."""
        layout = self.layout()
        if layout is not None:
            layout.addWidget(widget)

    def set_loop_points(self, start_ms: int, end_ms: int) -> None:
        """Ustawia punkty A-B i włącza pętlę (przeciągnięcie na fali)."""
        if not self._has_media or end_ms <= start_ms:
            return
        duration = self._player.duration_ms
        self._loop_a = max(0, start_ms)
        self._loop_b = min(end_ms, duration) if duration > 0 else end_ms
        self._player.set_loop(self._loop_a, self._loop_b)
        self._update_loop_controls()

    def loop_points(self) -> tuple[int, int] | None:
        """Punkty A-B (ms), gdy oba są ustawione - zakres fragmentu dla ASR."""
        if not self._has_media or self._loop_a is None or self._loop_b is None:
            return None
        return self._loop_a, self._loop_b

    def restore_state(self, state: PlayerState) -> None:
        """Przywraca pozycję i pętlę z projektu.

        Qt Multimedia ładuje nagranie asynchronicznie - gdy czas trwania nie
        jest jeszcze znany, stan czeka na ``duration_changed``.
        """
        if not self._has_media:
            self._pending_state = state
            return
        self._pending_state = None
        duration = self._player.duration_ms
        self._player.set_position(min(state.position_ms, duration))
        self._loop_a = _clamp(state.loop_a_ms, duration)
        self._loop_b = _clamp(state.loop_b_ms, duration)
        if (
            self._loop_a is not None
            and self._loop_b is not None
            and self._loop_b <= self._loop_a
        ):
            self._loop_b = None
        self._player.clear_loop()
        if state.loop_active and self._loop_a is not None:
            end = self._loop_b if self._loop_b is not None else duration
            if end > self._loop_a:
                self._player.set_loop(self._loop_a, end)
        self._update_loop_controls()

    def apply_shortcuts(self, shortcuts: dict[str, tuple[str, ...]]) -> None:
        """Podpowiedzi przycisków z bieżącymi skrótami (klucz akcji → skróty).

        Brak klucza oznacza skróty domyślne.
        """

        def tip(key: str, text: str | None = None) -> str:
            return action_tooltip(key, text, shortcuts.get(key))

        self.play_button.setToolTip(tip(PLAY_PAUSE))
        self.rate_combo.setToolTip(
            tr("player.rate.tooltip") + "\n" + tip(RATE_DOWN) + "\n" + tip(RATE_UP)
        )
        self.loop_a_button.setToolTip(tip(LOOP_A, tr("player.loop_a.tooltip")))
        self.loop_b_button.setToolTip(tip(LOOP_B, tr("player.loop_b.tooltip")))
        self.loop_button.setToolTip(tip(LOOP_TOGGLE, tr("player.loop.tooltip")))

    def apply_settings(self, settings: PlayerSettings) -> None:
        """Przyjmuje nowe ustawienia odtwarzacza bez restartu."""
        self._settings = settings
        self.sound_menu.set_values(settings)

    def sound_settings(self, base: PlayerSettings) -> PlayerSettings:
        """``base`` z głośnością i filtrami wybranymi w menu „Dźwięk”."""
        return self.sound_menu.values(base)

    def set_verification_actions(self, actions: list[QAction | None]) -> None:
        """Pozycje menu postępu weryfikacji (None - separator)."""
        self.verification_menu.clear()
        for action in actions:
            if action is None:
                self.verification_menu.addSeparator()
            else:
                self.verification_menu.addAction(action)

    def set_verification_progress(self, text: str | None, tooltip: str) -> None:
        """Procent sprawdzonego nagrania (None - przycisk schowany)."""
        self.verification_button.setVisible(text is not None)
        self.verification_button.setText(text or "")
        self.verification_button.setToolTip(tooltip)

    def set_sound_status(self, text: str) -> None:
        """Stan przygotowania filtrów odsłuchu (pusty - brak komunikatu)."""
        self.sound_status_label.setText(text)
        self.sound_status_label.setVisible(bool(text))

    def _on_import_clicked(self) -> None:
        path, _selected_filter = QFileDialog.getOpenFileName(
            self, tr("player.import.dialog"), "", file_dialog_filter()
        )
        if path:
            self.import_requested.emit(path)

    # --- sterowanie (przyciski i skróty) ---------------------------------------

    def toggle_play(self) -> None:
        """Odtwórz/pauza; wznowienie po pauzie cofa nagranie (auto-cofanie)."""
        if not self._has_media:
            return
        if self._player.is_playing:
            self._player.pause()
        elif self._settings.auto_rewind_enabled and self._player.can_auto_rewind:
            self._player.resume(self._settings.auto_rewind_ms)
        else:
            self._player.play()

    def skip(self, direction: int) -> None:
        """Przewija o długość skoku z ustawień: ``direction`` = -1 albo 1."""
        if not self._has_media:
            return
        self._player.set_position(
            self._player.position_ms + direction * self._settings.skip_ms
        )

    def step_rate(self, delta: int) -> None:
        """Zmienia tempo o ``delta`` pozycji listy; combo pozostaje źródłem tempa."""
        if not self._has_media:
            return
        index = self.rate_combo.currentIndex() + delta
        self.rate_combo.setCurrentIndex(max(0, min(len(PLAYBACK_RATES) - 1, index)))

    def mark_a(self) -> None:
        """Ustawia początek pętli w bieżącym miejscu."""
        if not self._has_media:
            return
        self._loop_a = self._player.position_ms
        if self._loop_b is not None and self._loop_b <= self._loop_a:
            self._loop_b = None
        self._sync_active_loop()

    def mark_b(self) -> None:
        """Koniec pętli; bez A od początku nagrania, przed A - zamiana A i B."""
        if not self._has_media:
            return
        position = self._player.position_ms
        start = self._loop_a if self._loop_a is not None else 0
        if position == start:
            QApplication.beep()
            return
        self._loop_a, self._loop_b = sorted((start, position))
        self._sync_active_loop()

    def toggle_loop(self) -> None:
        """Włącza pętlę A-B albo ją wyłącza i czyści znaczniki."""
        if not self._has_media:
            self._update_loop_controls()
            return
        if self._player.loop_range is not None:
            self._loop_a = None
            self._loop_b = None
            self._player.clear_loop()
        elif self._loop_a is not None:
            end = self._loop_b if self._loop_b is not None else self._player.duration_ms
            if end > self._loop_a:
                self._player.set_loop(self._loop_a, end)
        self._update_loop_controls()

    def _sync_active_loop(self) -> None:
        """Przy aktywnej pętli zmiana znaczników od razu zmienia jej zakres."""
        if self._player.loop_range is not None:
            end = self._loop_b if self._loop_b is not None else self._player.duration_ms
            if self._loop_a is not None and end > self._loop_a:
                self._player.set_loop(self._loop_a, end)
        self._update_loop_controls()

    def _on_loop_changed(self, _loop: tuple[int, int] | None) -> None:
        # Znaczniki A-B przy zmianie nagrania czyści ``reset()``.
        self._update_loop_controls()

    def _update_loop_controls(self) -> None:
        active = self._player.loop_range is not None
        self.loop_a_button.setEnabled(self._has_media)
        self.loop_b_button.setEnabled(self._has_media)
        self.loop_button.setEnabled(self._has_media and self._loop_a is not None)
        self.loop_button.setChecked(active)
        self.loop_label.setText(format_loop(self._loop_a, self._loop_b))
        self.loop_points_changed.emit()

    def _on_rate_changed(self, index: int) -> None:
        self._player.set_rate(PLAYBACK_RATES[index][1])

    def _on_seek_start(self) -> None:
        self._seeking = True

    def _on_seek_end(self) -> None:
        self._seeking = False
        self._player.set_position(self.position_slider.value())

    def _on_position_changed(self, position_ms: int) -> None:
        if not self._seeking:
            self.position_slider.setValue(position_ms)
        self._update_time_label(position_ms, self._player.duration_ms)

    def _on_duration_changed(self, duration_ms: int) -> None:
        has_media = duration_ms > 0
        if has_media != self._has_media:
            self._has_media = has_media
            self.media_available_changed.emit(has_media)
        self.position_slider.setEnabled(has_media)
        self.position_slider.setRange(0, max(0, duration_ms))
        self.play_button.setEnabled(has_media)
        self.rate_combo.setEnabled(has_media)
        self._update_time_label(self._player.position_ms, duration_ms)
        self._update_loop_controls()
        source = self._player.source_path
        if has_media and source is not None:
            self.file_label.setText(source.name)
            self.file_label.setToolTip(str(source))
            self.file_hint_label.setText(
                tr("player.duration", duration=format_ms(duration_ms))
            )
        if has_media and self._pending_state is not None:
            self.restore_state(self._pending_state)

    def _on_playback_changed(self, is_playing: bool) -> None:
        self.play_button.setText(
            tr("player.pause") if is_playing else tr("player.play")
        )
        self._set_play_icon(is_playing)

    def _set_play_icon(self, playing: bool) -> None:
        name = "pause" if playing else "play"
        icons.set_icon(self.play_button, name, "on_accent", "text_muted")

    def _update_time_label(self, position_ms: int, duration_ms: int) -> None:
        self.time_label.setText(f"{format_ms(position_ms)} / {format_ms(duration_ms)}")

    def reset(self) -> None:
        """Przywraca stan pusty po zwolnieniu nagrania."""
        self.position_slider.setValue(0)
        self.position_slider.setEnabled(False)
        self.play_button.setEnabled(False)
        self.play_button.setText(tr("player.play"))
        self._set_play_icon(playing=False)
        self.rate_combo.setEnabled(False)
        self.rate_combo.setCurrentIndex(DEFAULT_RATE_INDEX)
        self._update_time_label(0, 0)
        self.file_label.setText(tr("player.no_media"))
        self.file_label.setToolTip("")
        self.file_hint_label.setText(tr("player.no_media.hint"))
        self._loop_a = None
        self._loop_b = None
        self._pending_state = None
        if self._has_media:
            self._has_media = False
            self.media_available_changed.emit(False)
        self._update_loop_controls()
