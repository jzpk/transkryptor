"""Szablon DOCX z kwestionariuszem: odpowiedzi pod pytaniami (zgłoszenie #134).

Szablonem eksportu może być kwestionariusz - zwykły plik Worda z pytaniami.
:func:`find_questions` rozpoznaje pytania zadane w rozmowie, a
:meth:`QuestionnaireLayout.arrange` układa akapity szablonu w kolejności
rozmowy i zostawia miejsca na tekst (puste akapity, które wypełnia
``export/docx_export.py``):

- pytania są w kolejności zadania, a tekst sprzed pierwszego z nich stoi
  tuż przed nim,
- pytanie niezadane (i każdy inny akapit) zostaje za tym zadanym pytaniem,
  za którym było w szablonie,
- nagłówek działu powtarza się, gdy rozmowa wraca do działu,
- początek szablonu do ostatniego akapitu z tytułem, tabelą albo
  placeholderem zostaje na górze dokumentu.

Pytania są rozpoznawane w akapitach treści, nie w tabelach. Nagłówek działu
to akapit pisany wielkimi literami albo w stylu nagłówka.
"""

from __future__ import annotations

from collections.abc import Iterator
from copy import deepcopy
from dataclasses import dataclass, field
from typing import Any

from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.text.paragraph import Paragraph

from transkryptor.document.asked_questions import AskedQuestion, find_asked_questions
from transkryptor.document.questionnaire import parse_lines
from transkryptor.export.docx_template import PLACEHOLDER_RE
from transkryptor.export.model import ExportDocument, ExportParagraph

INTRO = 0  # numer części „przed pierwszym pytaniem”


@dataclass
class _Item:
    """Zadane pytanie (``part`` - numer części) i akapity, które zostają za nim."""

    part: int
    question: Any
    rest: list[Any] = field(default_factory=list)
    # Za pytaniem stoi dział bez zadanych pytań, więc następne pytanie
    # potrzebuje nagłówka swojego działu.
    ends_elsewhere: bool = False


@dataclass
class _Section:
    headings: list[Any] = field(default_factory=list)
    leading: list[Any] = field(default_factory=list)
    items: list[_Item] = field(default_factory=list)


@dataclass(frozen=True)
class TextPiece:
    """Fragment akapitu rozmowy: zadane pytanie albo tekst części ``part``."""

    part: int
    start: int
    end: int
    is_question: bool = False


class QuestionnaireLayout:
    """Układ szablonu według pytań; część ``n`` to n-te zadane pytanie."""

    def __init__(
        self,
        docx: Any,
        asked: tuple[AskedQuestion, ...],
        questions: list[Any],
        headings: list[Any],
        fixed: list[Any],
    ) -> None:
        self._docx = docx
        self.asked = asked
        self._questions = questions
        self._parts = {
            questions[found.question]: number
            for number, found in enumerate(asked, start=1)
        }
        self._headings = set(headings) - set(self._parts)
        self._fixed = set(fixed)
        self._slots = [self._slot() for _ in range(len(asked) + 1)]

    def _slot(self) -> Paragraph:
        return Paragraph(OxmlElement("w:p"), self._docx._body)

    def slot(self, part: int) -> Paragraph:
        """Akapit, przed którym staje tekst części."""
        return self._slots[part]

    def question(self, part: int) -> Paragraph:
        """Akapit szablonu z pytaniem części."""
        element = self._questions[self.asked[part - 1].question]
        return Paragraph(element, self._docx._body)

    def arrange(self) -> None:
        """Układa akapity szablonu w kolejności rozmowy (z miejscami na tekst)."""
        body = self._docx.element.body
        blocks = [child for child in body if child.tag != qn("w:sectPr")]
        first = next(i for i, block in enumerate(blocks) if block in self._parts)
        pinned = max(
            (i + 1 for i, block in enumerate(blocks[:first]) if self._stays(block)),
            default=0,
        )
        start, sections = blocks[:pinned], self._sections(blocks[pinned:])
        for block in list(self._ordered(start, sections)):
            _append(body, block)

    def _stays(self, block: Any) -> bool:
        return block in self._fixed or block.tag == qn("w:tbl")

    def _sections(self, blocks: list[Any]) -> list[_Section]:
        sections = [_Section()]
        for block in blocks:
            current = sections[-1]
            if block in self._headings:
                if current.leading or current.items:
                    current = _Section()
                    sections.append(current)
                current.headings.append(block)
            elif block in self._parts:
                current.items.append(_Item(self._parts[block], block))
            elif current.items:
                current.items[-1].rest.append(block)
            else:
                current.leading.append(block)
        return sections

    def _ordered(self, start: list[Any], sections: list[_Section]) -> Iterator[Any]:
        """Akapity w kolejności rozmowy; działy bez zadanych pytań zostają
        za poprzednim zadanym pytaniem szablonu (albo na początku)."""
        opening = list(start)
        previous: _Item | None = None
        for section in sections:
            if section.items:
                previous = section.items[-1]
            elif previous is None:
                opening += section.headings + section.leading
            else:
                previous.rest += section.headings + section.leading
                previous.ends_elsewhere = bool(section.headings)
        yield from opening
        pairs = [(item, section) for section in sections for item in section.items]
        current: _Section | None = None
        opened: list[_Section] = []
        for item, section in sorted(pairs, key=lambda pair: pair[0].part):
            if not any(section is other for other in opened):
                opened.append(section)
                yield from section.headings + section.leading
            elif section is not current and section.headings:
                yield _copy(section.headings[-1])
            if item.part == INTRO + 1:
                yield self.slot(INTRO)._p
            yield item.question
            yield self.slot(item.part)._p
            yield from item.rest
            current = None if item.ends_elsewhere else section

    def pieces(self, paragraph: ExportParagraph, text: str) -> Iterator[TextPiece]:
        """Akapit rozmowy podzielony na zadane pytania i tekst odpowiedzi."""
        part = sum(found.end <= paragraph.start for found in self.asked)
        position = paragraph.start
        for found in self.asked:
            if not (paragraph.start <= found.start and found.end <= paragraph.end):
                continue
            if text[position : found.start].strip():
                yield _trimmed(part, text, position, found.start)
            part += 1
            yield TextPiece(part, found.start, found.end, is_question=True)
            position = found.end
        if position == paragraph.start:
            yield TextPiece(part, paragraph.start, paragraph.end)
        elif text[position : paragraph.end].strip():
            yield _trimmed(part, text, position, paragraph.end)

    def finish(self) -> None:
        """Usuwa puste akapity, przed którymi stanął tekst."""
        for slot in self._slots:
            parent = slot._p.getparent()
            if parent is not None:
                parent.remove(slot._p)


def _trimmed(part: int, text: str, start: int, end: int) -> TextPiece:
    """Część akapitu bez odstępów, które dzieliły ją od pytania."""
    fragment = text[start:end]
    start += len(fragment) - len(fragment.lstrip())
    return TextPiece(part, start, start + len(fragment.strip()))


def _append(body: Any, block: Any) -> None:
    """Przenosi element na koniec treści (przed właściwości sekcji)."""
    if len(body) and body[-1].tag == qn("w:sectPr"):
        body[-1].addprevious(block)
    else:
        body.append(block)


def _copy(heading: Any) -> Any:
    """Powtórzony nagłówek działu (bez zakładek - ich nazwy są unikatowe)."""
    element = deepcopy(heading)
    for tag in ("w:bookmarkStart", "w:bookmarkEnd"):
        for bookmark in list(element.iter(qn(tag))):
            bookmark.getparent().remove(bookmark)
    return element


def _style_name(paragraph: Paragraph) -> str:
    style = paragraph.style
    return (style.name or "").lower() if style is not None else ""


def find_questions(docx: Any, document: ExportDocument) -> QuestionnaireLayout | None:
    """Układ według pytań szablonu; None, gdy w rozmowie nie ma żadnego z nich.

    Wołane przed wypełnieniem placeholderów: akapit z placeholderem
    (np. „Rok urodzenia: {{rok_urodzenia}}”) nie jest pytaniem.
    """
    texts: list[str] = []
    questions: list[Any] = []
    headings: list[Any] = []
    fixed: list[Any] = []
    for paragraph in docx.paragraphs:
        text, style = paragraph.text, _style_name(paragraph)
        if PLACEHOLDER_RE.search(text) or style == "title":
            fixed.append(paragraph._p)
            continue
        if not any(char.isalpha() for char in text):
            continue
        found = parse_lines([" ".join(text.split())])
        if found:
            texts.append(found[0])
            questions.append(paragraph._p)
        if not found or style.startswith("heading"):
            headings.append(paragraph._p)
    asked = find_asked_questions(
        document.text,
        {
            index: paragraph.speaker.key
            for index, paragraph in enumerate(document.paragraphs)
            if paragraph.speaker is not None
        },
        document.speakers,
        texts,
    )
    if not asked:
        return None
    return QuestionnaireLayout(docx, asked, questions, headings, fixed)


__all__ = ["INTRO", "QuestionnaireLayout", "TextPiece", "find_questions"]
