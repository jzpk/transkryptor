"""Zakładki okna „Ustawienia…”: każda edytuje jedną część ustawień.

Strona spełnia protokół :class:`SettingsPage`: ``load`` wypełnia pola
z ustawień, a ``apply`` zwraca kopię ustawień z wartościami pól strony
(pola spoza strony zostają bez zmian). Nowa sekcja ustawień to nowa klasa
strony dopisana do listy w ``SettingsDialog``.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace
from pathlib import Path
from typing import Protocol

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFileDialog,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from transkryptor.document.metadata import (
    MetadataField,
    enabled_fields,
)
from transkryptor.export.docx_template import (
    TemplateCheck,
    check_template,
    suggested_placeholders,
)
from transkryptor.export.options import UNTIMED_MODES
from transkryptor.export.superscript import MODES as SUPERSCRIPT_MODES
from transkryptor.i18n import tr
from transkryptor.notation.ellipsis import EllipsisStyle
from transkryptor.notation.validator import SEVERITY_HINT, VALIDATOR_RULES
from transkryptor.settings import Settings
from transkryptor.settings_values import (
    encode_bool_map,
    encode_shortcut_map,
    encode_snippets,
)
from transkryptor.ui.shortcuts import find_conflicts, shortcut_overrides
from transkryptor.ui.shortcuts_editor import ShortcutsEditor, SnippetsEditor
from transkryptor.ui.theme import set_props


class SettingsPage(Protocol):
    """Strona ustawień: wypełnienie pól i odczyt wartości do ustawień."""

    def load(self, settings: Settings) -> None: ...

    def apply(self, settings: Settings) -> Settings: ...


def device_labels() -> dict[str, str]:
    return {
        "auto": tr("settings.asr.device.auto"),
        "cpu": tr("settings.asr.device.cpu"),
    }


def ellipsis_style_labels() -> dict[EllipsisStyle, str]:
    return {
        EllipsisStyle.UNICODE: tr("settings.ellipsis.unicode"),
        EllipsisStyle.ASCII: tr("settings.ellipsis.ascii"),
    }


class FormPage(QScrollArea):
    """Strona z formularzem przy górnej krawędzi.

    Długi formularz (np. ASR) przewija się w pionie zamiast ściskać pola
    w niskim oknie.
    """

    def __init__(self) -> None:
        super().__init__()
        self.form = QFormLayout()
        self.form.setContentsMargins(16, 16, 16, 16)
        self.form.setVerticalSpacing(10)
        content = QWidget()
        content.setObjectName("settings_page")
        layout = QVBoxLayout(content)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addLayout(self.form)
        layout.addStretch(1)
        self.setWidgetResizable(True)
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setWidget(content)


class NotationPage(FormPage):
    """Styl wielokropka i podpowiedzi wstawek w edytorze."""

    def __init__(self, initial_ellipsis_style: str) -> None:
        super().__init__()
        self._initial_ellipsis_style = initial_ellipsis_style
        self.ellipsis_combo = QComboBox()
        for style, label in ellipsis_style_labels().items():
            self.ellipsis_combo.addItem(label, style.value)
        self.ellipsis_hint = QLabel(tr("settings.ellipsis.change_hint"))
        self.ellipsis_hint.setWordWrap(True)
        set_props(self.ellipsis_hint, role="muted")
        self.ellipsis_combo.currentIndexChanged.connect(self._update_ellipsis_hint)
        self.autocomplete_check = QCheckBox(tr("settings.editor.autocomplete"))
        autocomplete_hint = QLabel(tr("settings.editor.autocomplete.hint"))
        autocomplete_hint.setWordWrap(True)
        set_props(autocomplete_hint, role="muted")
        self.form.addRow(tr("settings.ellipsis.style"), self.ellipsis_combo)
        self.form.addRow(self.ellipsis_hint)
        self.form.addRow(self.autocomplete_check)
        self.form.addRow(autocomplete_hint)

    def load(self, settings: Settings) -> None:
        select_data(self.ellipsis_combo, settings.notation.ellipsis_style)
        self._update_ellipsis_hint()
        self.autocomplete_check.setChecked(settings.editor.autocomplete)

    def apply(self, settings: Settings) -> Settings:
        return replace(
            settings,
            notation=replace(
                settings.notation, ellipsis_style=str(self.ellipsis_combo.currentData())
            ),
            editor=replace(
                settings.editor, autocomplete=self.autocomplete_check.isChecked()
            ),
        )

    def _update_ellipsis_hint(self) -> None:
        """Podpowiedź „Ujednolić” tylko po zmianie stylu względem bieżącego."""
        changed = self.ellipsis_combo.currentData() != self._initial_ellipsis_style
        self.ellipsis_hint.setVisible(changed)


class ValidatorPage(FormPage):
    """Reguły walidatora notacji włączane pojedynczo."""

    def __init__(self) -> None:
        super().__init__()
        validator_hint = QLabel(tr("settings.validator.hint"))
        validator_hint.setWordWrap(True)
        set_props(validator_hint, role="muted")
        self.form.addRow(validator_hint)
        self.validator_checks: dict[str, QCheckBox] = {}
        for rule in VALIDATOR_RULES:
            text = rule.label
            if rule.severity == SEVERITY_HINT:
                text = tr("settings.validator.hint_rule", rule=text)
            checkbox = QCheckBox(text)
            self.form.addRow(checkbox)
            self.validator_checks[rule.code] = checkbox

    def load(self, settings: Settings) -> None:
        enabled = settings.validator.enabled
        for code, checkbox in self.validator_checks.items():
            checkbox.setChecked(code in enabled)

    def apply(self, settings: Settings) -> Settings:
        overrides = {
            rule.code: self.validator_checks[rule.code].isChecked()
            for rule in VALIDATOR_RULES
            if self.validator_checks[rule.code].isChecked() != rule.default_enabled
        }
        return replace(
            settings,
            validator=replace(
                settings.validator, overrides_spec=encode_bool_map(overrides)
            ),
        )


class ShortcutPages:
    """Zakładki „Skróty” i „Wstawki” z wspólnym sprawdzaniem konfliktów."""

    def __init__(self) -> None:
        self.shortcuts_editor = ShortcutsEditor()
        self.snippets_editor = SnippetsEditor()
        self.shortcuts_editor.changed.connect(self._update_conflicts)
        self.snippets_editor.changed.connect(self._update_conflicts)

    def load(self, settings: Settings) -> None:
        self.shortcuts_editor.set_overrides(settings.shortcuts.overrides)
        self.snippets_editor.set_taken_shortcuts(
            s for seqs in self.shortcuts_editor.mapping().values() for s in seqs
        )
        self.snippets_editor.set_snippets(settings.snippets.snippets)
        self._update_conflicts()

    def apply(self, settings: Settings) -> Settings:
        return replace(
            settings,
            shortcuts=replace(
                settings.shortcuts,
                overrides_spec=encode_shortcut_map(
                    shortcut_overrides(self.shortcuts_editor.mapping())
                ),
            ),
            snippets=replace(
                settings.snippets, spec=encode_snippets(self.snippets_editor.snippets())
            ),
        )

    def conflicts(self) -> list[str]:
        """Opisy konfliktów skrótów akcji i wstawek (ACC-43)."""
        mapping = {
            **self.shortcuts_editor.mapping(),
            **self.snippets_editor.shortcut_mapping(),
        }
        return [conflict.message for conflict in find_conflicts(mapping)]

    def _update_conflicts(self) -> None:
        self.shortcuts_editor.conflicts_label.setText("\n".join(self.conflicts()))


class ExportPage(FormPage):
    """Szablon DOCX i domyślne opcje formatów tekstowych (faza 12)."""

    def __init__(self, fields: Callable[[], tuple[MetadataField, ...]]) -> None:
        super().__init__()
        self._fields = fields
        self.template_edit = QLineEdit()
        self.template_edit.setPlaceholderText(tr("settings.export.template.builtin"))
        self.template_edit.setClearButtonEnabled(True)
        self.template_edit.editingFinished.connect(self.check_template)
        self.template_edit.textChanged.connect(
            lambda text: text or self.check_template()
        )
        self.template_button = QPushButton(tr("settings.export.template.choose"))
        self.template_button.clicked.connect(self._choose_template)
        template_row = QHBoxLayout()
        template_row.addWidget(self.template_edit, stretch=1)
        template_row.addWidget(self.template_button)
        self.template_status = QLabel()
        self.template_status.setWordWrap(True)
        self.template_status.setTextInteractionFlags(
            Qt.TextInteractionFlag.TextSelectableByMouse
        )
        self.questions_check = QCheckBox(tr("settings.export.template_questions"))
        self.questions_check.setObjectName("export_template_questions_check")
        self.questions_hint = hint_label(tr("settings.export.template_questions.hint"))
        self.placeholders_hint = QLabel()
        self.placeholders_hint.setWordWrap(True)
        self.placeholders_hint.setTextInteractionFlags(
            Qt.TextInteractionFlag.TextSelectableByMouse
        )
        set_props(self.placeholders_hint, role="muted")
        self.superscript_mode_combo = QComboBox()
        for mode in SUPERSCRIPT_MODES:
            self.superscript_mode_combo.addItem(tr(f"export.superscript.{mode}"), mode)
        self.untimed_mode_combo = QComboBox()
        for mode in UNTIMED_MODES:
            self.untimed_mode_combo.addItem(tr(f"export.untimed.{mode}"), mode)
        self.form.addRow(tr("settings.export.template"), template_row)
        self.form.addRow(self.template_status)
        self.form.addRow(self.questions_check)
        self.form.addRow(self.questions_hint)
        self.form.addRow(self.placeholders_hint)
        self.form.addRow(tr("export_dialog.superscript"), self.superscript_mode_combo)
        self.form.addRow(tr("export_dialog.untimed"), self.untimed_mode_combo)

    def load(self, settings: Settings) -> None:
        self.template_edit.setText(settings.export.template_path)
        self.questions_check.setChecked(settings.export.template_questions)
        select_data(self.superscript_mode_combo, settings.export.superscript_mode)
        select_data(self.untimed_mode_combo, settings.export.untimed_mode)
        self.check_template()

    def apply(self, settings: Settings) -> Settings:
        # Ostatni format okna „Eksportuj jako…” nie jest polem tej strony.
        return replace(
            settings,
            export=replace(
                settings.export,
                template_path=self.template_edit.text().strip(),
                template_questions=self.questions_check.isChecked(),
                superscript_mode=str(self.superscript_mode_combo.currentData()),
                untimed_mode=str(self.untimed_mode_combo.currentData()),
            ),
        )

    def _choose_template(self) -> None:
        start = self.template_edit.text().strip()
        path, _selected = QFileDialog.getOpenFileName(
            self,
            tr("settings.export.template.dialog"),
            str(Path(start).parent) if start else "",
            tr("export.filter"),
        )
        if path:
            self.template_edit.setText(path)
            self.check_template()

    def check_template(self) -> TemplateCheck | None:
        """ACC-56: walidacja szablonu przy wyborze - ostrzeżenie, nie blokada."""
        fields = self._fields()
        self.placeholders_hint.setText(
            tr(
                "settings.export.placeholders",
                names=" ".join(suggested_placeholders(enabled_fields(fields))),
            )
        )
        path = self.template_edit.text().strip()
        self.questions_check.setEnabled(bool(path))
        if not path:
            self.template_status.setText(tr("settings.export.template.builtin_hint"))
            set_props(self.template_status, role="muted", tone="")
            return None
        check = check_template(path, fields)
        if check.error is not None:
            text = tr("settings.export.template.invalid", reason=check.error)
            tone = "danger"
        elif check.unknown:
            text = tr(
                "settings.export.template.unknown",
                names=", ".join(f"{{{{{name}}}}}" for name in check.unknown),
            )
            tone = "warning"
        else:
            text = tr("settings.export.template.ok", count=len(check.placeholders))
            tone = "success"
        self.template_status.setText(text)
        set_props(self.template_status, role="status", tone=tone)
        return check


def hint_label(text: str) -> QLabel:
    """Szary opis pod polem formularza."""
    label = QLabel(text)
    label.setWordWrap(True)
    set_props(label, role="muted")
    return label


def select_data(combo: QComboBox, value: object) -> None:
    """Wybiera pozycję o danych ``value`` (nieznana - pierwsza)."""
    combo.setCurrentIndex(max(combo.findData(value), 0))
