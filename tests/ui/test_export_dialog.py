"""Testy UI eksportu do wielu formatów (faza 12, ACC-54)."""

import zipfile
from pathlib import Path

from PySide6.QtGui import QStandardItemModel
from PySide6.QtWidgets import QFileDialog

from transkryptor.document.anchors import SEGMENT, Anchor
from transkryptor.document.parts_of_speech import PartOfSpeech, paper_color
from transkryptor.export.options import UNTIMED_SKIP, ExportOptions
from transkryptor.export.registry import exporter_by_key
from transkryptor.ui.export_dialog import ExportDialog
from transkryptor.ui.main_window import MainWindow

TEXT = "Rok urodzenia?\nTysionc dziewińćset\nA brat?"


def save_dialog(monkeypatch, path: Path) -> None:
    monkeypatch.setattr(
        QFileDialog, "getSaveFileName", staticmethod(lambda *a, **k: (str(path), ""))
    )


def make_window(add_window, anchors=True) -> MainWindow:
    window = add_window(MainWindow())
    window.editor.load_content(TEXT, [], {0: "B", 1: "I"})
    window.session.mark_editor_changed()
    if anchors:
        window.sync.restore(
            [Anchor(0, 14, 0, 1500, SEGMENT), Anchor(15, 34, 1600, 4000, SEGMENT)]
        )
    return window


def test_timed_formats_need_anchors(add_window) -> None:
    window = make_window(add_window, anchors=False)
    dialog = window.exporter.create_dialog()
    model = dialog.format_combo.model()
    assert isinstance(model, QStandardItemModel)
    enabled = {
        dialog.format_combo.itemData(row): model.item(row).isEnabled()
        for row in range(model.rowCount())
    }
    assert enabled["docx"] and enabled["txt"] and not enabled["eaf"]
    assert not dialog.times_hint.isHidden()
    assert make_window(add_window).exporter.has_times()


def test_dialog_shows_only_relevant_options(qtbot) -> None:
    dialog = ExportDialog("srt", has_times=True)
    qtbot.addWidget(dialog)
    form = dialog._form
    assert dialog.exporter.key == "srt"
    assert form.isRowVisible(dialog.untimed_combo)
    dialog.format_combo.setCurrentIndex(dialog.format_combo.findData("pdf"))
    assert not form.isRowVisible(dialog.superscript_combo)
    assert not form.isRowVisible(dialog.untimed_combo)
    dialog.format_combo.setCurrentIndex(dialog.format_combo.findData("txt"))
    assert form.isRowVisible(dialog.superscript_combo)


def test_srt_export_reports_skipped_fragments(
    add_window, monkeypatch, tmp_path, no_blocking_dialogs
) -> None:
    """ACC-54: raport wskazuje fragmenty pominięte zgodnie z opcją."""
    window = make_window(add_window)
    target = tmp_path / "napisy.srt"
    save_dialog(monkeypatch, tmp_path / "napisy")

    assert window.exporter.export_with(
        exporter_by_key("srt"), ExportOptions(untimed=UNTIMED_SKIP), False
    )

    content = target.read_text(encoding="utf-8")
    assert "B: Rok urodzenia?" in content and "A brat?" not in content
    report = window.exporter.last_report
    assert report is not None and "A brat?" in report.warnings[0]
    warnings = [call for call in no_blocking_dialogs if call[0] == "warning"]
    assert warnings and "A brat?" in warnings[-1][2]
    # Wybór okna jest pamiętany, a eksport inny niż DOCX nie zdejmuje ostrzeżenia.
    assert window.settings_store.current.export.last_format == "srt"
    assert window.settings_store.current.export.untimed_mode == UNTIMED_SKIP
    assert window.document.is_dirty


def test_textgrid_suffix_is_added(add_window, monkeypatch, tmp_path) -> None:
    window = make_window(add_window)
    save_dialog(monkeypatch, tmp_path / "praat")
    assert window.exporter.export_with(
        exporter_by_key("textgrid"), ExportOptions(), False
    )
    assert (
        (tmp_path / "praat.TextGrid")
        .read_text(encoding="utf-8")
        .startswith('File type = "ooTextFile"')
    )


def test_export_as_action_opens_dialog(add_window, monkeypatch) -> None:
    window = make_window(add_window)
    opened: list[str] = []

    def fake_exec(dialog: ExportDialog) -> int:
        opened.append(dialog.exporter.key)
        return 0

    monkeypatch.setattr(ExportDialog, "exec", fake_exec)
    window.export_as_action.trigger()
    assert opened == ["docx"]


def test_docx_export_still_marks_exported(add_window, monkeypatch, tmp_path) -> None:
    window = make_window(add_window)
    save_dialog(monkeypatch, tmp_path / "wywiad.docx")
    window.export_action.trigger()
    assert (tmp_path / "wywiad.docx").is_file()
    assert not window.document.is_dirty


def test_broken_template_exports_on_builtin_with_warning(
    add_window, monkeypatch, tmp_path, no_blocking_dialogs
) -> None:
    """ACC-56: uszkodzony szablon → eksport na szablonie wbudowanym z ostrzeżeniem."""
    from dataclasses import replace

    broken = tmp_path / "zepsuty.docx"
    broken.write_bytes(b"x")
    window = make_window(add_window)
    current = window.settings_store.current
    window.settings_store.save(
        replace(current, export=replace(current.export, template_path=str(broken)))
    )
    save_dialog(monkeypatch, tmp_path / "wynik.docx")

    window.export_action.trigger()

    assert (tmp_path / "wynik.docx").is_file()
    assert not window.document.is_dirty
    warnings = [call for call in no_blocking_dialogs if call[0] == "warning"]
    assert warnings and "zepsuty.docx" in warnings[-1][2]


def test_bundled_font_is_default_for_editor_and_pdf(
    add_window, monkeypatch, tmp_path
) -> None:
    """Faza 12: Charis SIL w edytorze i osadzona w PDF."""
    from transkryptor.ui.fonts import DEFAULT_TEXT_FONT

    window = make_window(add_window)
    assert window.editor.font().family() == DEFAULT_TEXT_FONT
    save_dialog(monkeypatch, tmp_path / "wywiad.pdf")
    assert window.exporter.export_with(exporter_by_key("pdf"), ExportOptions(), False)
    assert b"CharisSIL" in (tmp_path / "wywiad.pdf").read_bytes()


def test_dialog_offers_parts_of_speech_for_rich_formats(qtbot) -> None:
    """Zgłoszenie #54: wybór podświetlanych części mowy dla DOCX, ODT i PDF."""
    initial = ExportOptions(parts_of_speech=(PartOfSpeech.NOUN,))
    dialog = ExportDialog("docx", initial)
    qtbot.addWidget(dialog)
    assert not dialog.pos_group.isHidden()
    assert dialog.parts_of_speech == (PartOfSpeech.NOUN,)
    dialog.pos_checks[PartOfSpeech.VERB].setChecked(True)
    assert dialog.options().parts_of_speech == (PartOfSpeech.NOUN, PartOfSpeech.VERB)
    dialog.format_combo.setCurrentIndex(dialog.format_combo.findData("txt"))
    assert dialog.pos_group.isHidden()
    assert dialog.options().parts_of_speech == ()


def test_dialog_without_analyser_disables_parts_of_speech(qtbot) -> None:
    initial = ExportOptions(parts_of_speech=(PartOfSpeech.NOUN,))
    dialog = ExportDialog("pdf", initial, pos_available=False)
    qtbot.addWidget(dialog)
    assert not dialog.pos_group.isEnabled()
    assert dialog.parts_of_speech == ()


def test_dialog_starts_with_editor_highlights(add_window) -> None:
    window = make_window(add_window)
    window.parts_of_speech.set_part(PartOfSpeech.NOUN, True)
    dialog = window.exporter.create_dialog()
    assert dialog.pos_checks[PartOfSpeech.NOUN].isChecked()
    assert not dialog.pos_checks[PartOfSpeech.VERB].isChecked()


def test_docx_export_highlights_chosen_parts_of_speech(
    add_window, monkeypatch, tmp_path
) -> None:
    window = make_window(add_window)
    save_dialog(monkeypatch, tmp_path / "czesci")
    options = ExportOptions(parts_of_speech=(PartOfSpeech.NOUN,))
    assert window.exporter.export_with(exporter_by_key("docx"), options, False)
    xml = zipfile.ZipFile(tmp_path / "czesci.docx").read("word/document.xml")
    fill = paper_color(PartOfSpeech.NOUN).lstrip("#").upper()
    assert f'w:fill="{fill}"'.encode() in xml
    # Bez wyboru - plik bez podświetleń.
    save_dialog(monkeypatch, tmp_path / "bez")
    assert window.exporter.export_with(exporter_by_key("docx"), ExportOptions(), False)
    assert b"<w:shd " not in zipfile.ZipFile(tmp_path / "bez.docx").read(
        "word/document.xml"
    )


def test_default_names_from_signature_are_portable(add_window, monkeypatch) -> None:
    """#101: „/” i „:” z sygnatury nie zmieniają katalogu ani nie psują nazwy."""
    window = make_window(add_window)
    window.metadata_form.set_value("signature", "WRO/12:3")
    offered: list[str] = []

    def fake_save(_parent, _title, start, *_args, **_kwargs):
        offered.append(Path(start).name)
        return "", ""

    monkeypatch.setattr(QFileDialog, "getSaveFileName", staticmethod(fake_save))
    window.exporter.export_with(exporter_by_key("txt"), ExportOptions(), False)
    window.session.save_project_as()
    assert offered == ["WRO_12_3.txt", "WRO_12_3.transkr"]


def test_timed_export_without_times_stops_before_report_and_file(
    add_window, monkeypatch, no_blocking_dialogs
) -> None:
    """#100: bez czasów błąd od razu, z tytułem eksportowanego formatu."""
    window = make_window(add_window, anchors=False)

    def no_file_dialog(*_args, **_kwargs):
        raise AssertionError("okno zapisu nie powinno się otworzyć")

    monkeypatch.setattr(QFileDialog, "getSaveFileName", staticmethod(no_file_dialog))
    assert not window.exporter.export_with(
        exporter_by_key("eaf"), ExportOptions(), False
    )

    kinds = [kind for kind, _title, _text in no_blocking_dialogs]
    assert "readiness" not in kinds
    kind, title, text = no_blocking_dialogs[-1]
    assert kind == "warning"
    assert "DOCX" not in title and "EAF" in title
    assert "ten format wymaga czasów" in text
