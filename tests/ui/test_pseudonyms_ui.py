"""Okno nazw własnych i kontroler pseudonimów (zgłoszenie #125)."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QComboBox, QTableWidget, QTableWidgetItem, QWidget

from transkryptor.document.parts_of_speech import AnalyserUnavailable
from transkryptor.document.pseudonyms import OTHER, PERSON, PLACE, NameEntry
from transkryptor.ui.pseudonyms_controller import PseudonymsController
from transkryptor.ui.pseudonyms_dialog import (
    CATEGORY,
    NAME,
    PSEUDONYM,
    PseudonymsDialog,
)

TEXT = "Był u nas Nowak z Maniewa. Potem Nowak poszedł."


def _cell(table: QTableWidget, row: int, column: int) -> QTableWidgetItem:
    item = table.item(row, column)
    assert item is not None
    return item


def _no_morfeusz():
    raise AnalyserUnavailable("brak")


def test_dialog_shows_suggestions_with_pseudonyms(qtbot) -> None:
    seen = []

    def accept(dialog: PseudonymsDialog) -> bool:
        qtbot.addWidget(dialog)
        seen.append(dialog)
        return True

    controller = PseudonymsController(QWidget(), _no_morfeusz, run=accept)
    entries = controller.review(TEXT, [], ["Miejscowość"])
    (dialog,) = seen
    table = dialog.table
    assert [_cell(table, r, NAME).text() for r in range(table.rowCount())] == [
        "Nowak",
        "Maniewa",
    ]
    # Bez Morfeusza nazwy mają rodzaj „inna” i nie są zaznaczone domyślnie.
    assert _cell(table, 0, NAME).checkState() == Qt.CheckState.Unchecked
    assert _cell(table, 0, PSEUDONYM).text() == ""
    assert "Miejscowość" in dialog.warning_label.text()
    assert entries == (
        NameEntry(("Nowak",), OTHER, False),
        NameEntry(("Maniewa",), OTHER, False),
    )


def test_checking_and_kind_update_the_pseudonym(qtbot) -> None:
    dialog = PseudonymsDialog(TEXT, [])
    qtbot.addWidget(dialog)
    assert dialog.empty_label.isVisibleTo(dialog)
    dialog.add_edit.setText("Maniewa, Maniewo")
    dialog.add_from_edit()
    dialog.add_edit.setText("Nowak")
    dialog.add_from_edit()
    table = dialog.table
    assert _cell(table, 0, NAME).text() == "Maniewa, Maniewo"
    assert _cell(table, 0, PSEUDONYM).text() == "[NAZWA2]"
    assert _cell(table, 1, PSEUDONYM).text() == "[NAZWA1]"  # pierwsze w tekście
    combo = table.cellWidget(0, CATEGORY)
    assert isinstance(combo, QComboBox)
    combo.setCurrentIndex(combo.findData(PLACE))
    assert _cell(table, 0, PSEUDONYM).text() == "[MIEJSCE1]"
    _cell(table, 1, NAME).setCheckState(Qt.CheckState.Unchecked)
    assert _cell(table, 1, PSEUDONYM).text() == ""
    dialog.add_edit.setText("Nowak")  # już na liście - bez duplikatu
    dialog.add_from_edit()
    assert table.rowCount() == 2


def test_controller_keeps_decisions_and_reports_changes(qtbot) -> None:
    parent = QWidget()
    qtbot.addWidget(parent)
    results = iter([True, False])
    controller = PseudonymsController(
        parent, _no_morfeusz, run=lambda _dialog: next(results)
    )
    absent = NameEntry(("Zenon",), PERSON)
    controller.restore([NameEntry(("Nowak",), PERSON), absent])
    with qtbot.waitSignal(controller.changed):
        entries = controller.review(TEXT, [], [])
    # Zapisana decyzja zostaje, nazwa spoza tekstu też, a odrzucona
    # propozycja jest zapamiętana, żeby nie wracała jako nowa.
    assert entries == (
        NameEntry(("Nowak",), PERSON),
        NameEntry(("Maniewa",), OTHER, False),
        absent,
    )
    assert controller.entries() == entries
    with qtbot.assertNotEmitted(controller.changed):
        assert controller.review(TEXT, [], []) is None  # anulowano
    assert controller.entries() == entries
