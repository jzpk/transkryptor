"""Testy szablonu DOCX z kwestionariuszem (zgłoszenie #134)."""

from docx import Document as DocxDocument

from transkryptor.document.comments import Comment
from transkryptor.document.model import Document
from transkryptor.export.docx_export import export_docx
from transkryptor.export.options import ExportOptions


def export(tmp_path, template, rows, questions=True, comments=(), **fields):
    """Eksport rozmowy ``rows`` („B:tekst”; „-:tekst” - bez mówcy)."""
    pairs = [row.split(":", 1) for row in rows]
    document = Document(
        text="\n".join(text for _, text in pairs),
        paragraph_speakers={i: key for i, (key, _) in enumerate(pairs) if key != "-"},
        **fields,
    )
    source, target = tmp_path / "ankieta.docx", tmp_path / "wynik.docx"
    template.save(str(source))
    report = export_docx(
        document,
        target,
        options=ExportOptions(template_path=str(source), template_questions=questions),
        comments=comments,
    )
    return DocxDocument(str(target)), report


def template(*lines):
    docx = DocxDocument()
    for line in lines:
        docx.add_paragraph(line)
    return docx


def texts(docx):
    return [p.text for p in docx.paragraphs]


def test_answers_go_under_questions(tmp_path) -> None:
    source = template("Rok urodzenia", "Jak nazywano czarownicę?", "Kto leczył dzieci?")
    rows = [
        "B:Dzień dobry.",
        "B:A w którym roku się pani urodziła?",
        "I:W trzydziestym.",
        "B:Tutaj?",
        "I:Tak.",
        "B:Kto leczył dzieci?",
        "I:Babka.",
    ]
    read, report = export(tmp_path, source, rows)
    assert texts(read) == [
        "B:\tDzień dobry.",
        "Rok urodzenia [A w którym roku się pani urodziła?]",
        "I:\tW trzydziestym.",
        "B:\tTutaj?",
        "I:\tTak.",
        "Jak nazywano czarownicę?",
        "Kto leczył dzieci?",
        "I:\tBabka.",
    ]
    assert not report.warnings


def test_conversation_order_repeats_section_headings(tmp_path) -> None:
    source = template(
        "CIĄŻA",
        "Jak nazywano kobietę ciężarną?",
        "Czego nie wolno jeść?",
        "PORÓD",
        "Kto odbierał poród?",
        "WESELE",
        "Kto piekł kołacz?",
    )
    rows = [
        "B:Kto odbierał poród?",
        "I:Babka.",
        "B:Jak nazywano kobietę ciężarną?",
        "I:Brzemienna.",
        "B:Czego nie wolno jeść?",
        "I:Ryby.",
    ]
    read, _ = export(tmp_path, source, rows)
    assert texts(read) == [
        "PORÓD",
        "Kto odbierał poród?",
        "I:\tBabka.",
        "WESELE",
        "Kto piekł kołacz?",
        "CIĄŻA",
        "Jak nazywano kobietę ciężarną?",
        "I:\tBrzemienna.",
        "Czego nie wolno jeść?",
        "I:\tRyby.",
    ]
    rows += ["B:Kto piekł kołacz?", "I:Starościna.", "B:Kto odbierał poród?"]
    rows = [rows[2], rows[3], rows[0], rows[1], *rows[4:8]]
    read, _ = export(tmp_path, source, rows)
    assert [text for text in texts(read) if text.isupper()] == [
        "CIĄŻA",
        "PORÓD",
        "CIĄŻA",
        "WESELE",
    ]


def test_title_and_metadata_stay_on_top(tmp_path) -> None:
    source = template("ANKIETA", "Miejscowość: {{miejscowosc}}", "Rok urodzenia?")
    source.add_paragraph("Kto leczył dzieci?")
    rows = ["B:Kto leczył dzieci?", "I:Babka.", "B:Rok urodzenia?", "I:Trzydziesty."]
    read, _ = export(tmp_path, source, rows, metadata={"place": "Ocieszyn"})
    assert texts(read) == [
        "ANKIETA",
        "Miejscowość: Ocieszyn",
        "Kto leczył dzieci?",
        "I:\tBabka.",
        "Rok urodzenia?",
        "I:\tTrzydziesty.",
    ]
    assert not read.tables


def test_default_header_precedes_the_questionnaire(tmp_path) -> None:
    source = template("Rok urodzenia?", "{{transkrypcja}}")
    rows = ["B:Rok urodzenia?", "I:Trzydziesty."]
    read, _ = export(
        tmp_path, source, rows, author="Ewa", metadata={"place": "Ocieszyn"}
    )
    assert read.element.body[0].tag.endswith("tbl")
    assert texts(read)[0].startswith("Autor: Ewa")
    assert texts(read)[1:] == ["Rok urodzenia?", "I:\tTrzydziesty."]


def test_paragraph_without_speakers_is_split_at_the_question(tmp_path) -> None:
    source = template("Rok urodzenia", "Kto leczył dzieci?")
    rows = ["-:Dobrze. Rok pani urodzenia? Trzydziesty. A kto leczył dzieci? Babka."]
    read, _ = export(tmp_path, source, rows)
    assert texts(read) == [
        "Dobrze.",
        "Rok urodzenia [Rok pani urodzenia?]",
        "Trzydziesty.",
        "Kto leczył dzieci? [A kto leczył dzieci?]",
        "Babka.",
    ]


def test_formatting_and_comments_follow_the_text(tmp_path) -> None:
    source = template("Rok urodzenia")
    rows = ["B:W którym roku urodzenie?", "I:Trzydziesty."]
    read, _ = export(
        tmp_path,
        source,
        rows,
        superscript_ranges=[(0, 1), (26, 27)],
        comments=[Comment("1", 26, 30, "Ewa", "2026-12-29T10:00", "Sprawdzić")],
    )
    raised = [r.text for p in read.paragraphs for r in p.runs if r.font.superscript]
    assert raised == ["W", "r"]
    assert [comment.text for comment in read.comments] == ["Sprawdzić"]


def test_unrecognized_questions_leave_the_text_whole(tmp_path) -> None:
    read, report = export(tmp_path, template("Rok urodzenia"), ["I:Nie wiem."])
    assert texts(read) == ["Rok urodzenia", "I:\tNie wiem."]
    assert len(report.warnings) == 1


def test_option_is_off_by_default(tmp_path) -> None:
    assert not ExportOptions().template_questions
    source = template("Rok urodzenia?", "Kto leczył dzieci?")
    rows = ["B:Rok urodzenia?", "I:Trzydziesty."]
    read, report = export(tmp_path, source, rows, questions=False)
    assert texts(read)[-2:] == ["B:\tRok urodzenia?", "I:\tTrzydziesty."]
    assert not report.warnings
