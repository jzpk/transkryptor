"""Odczyt stanu projektu z JSON z walidacją typów i zakresów pól.

Słownik po migracji schematu (``migrations.py``) zamienia się tu
w ``ProjectState``; zapis do JSON jest w ``codec.py``.
"""

from __future__ import annotations

from typing import Any

from transkryptor.document.anchors import Anchor, check_anchor
from transkryptor.document.comments import Comment, Reply, check_comment
from transkryptor.document.diff import Version
from transkryptor.document.project.model import (
    AsrContext,
    AsrDraft,
    AsrSegment,
    AsrWord,
    AudioRef,
    IgnoredWarning,
    PlayerState,
    ProjectState,
    ReviewEntry,
)
from transkryptor.document.pseudonyms import CATEGORIES, OTHER, NameEntry
from transkryptor.document.questionnaire import QuestionMark
from transkryptor.document.speakers import Speaker, check_speakers, paragraph_count
from transkryptor.document.verification import normalized as verified_ranges
from transkryptor.document.work_log import WorkDay, WorkLog


def parse_state(data: dict[str, Any]) -> ProjectState:
    """Stan projektu z JSON po migracji; zły typ albo zakres → ``ValueError``.

    Także ``KeyError`` (brak pola) i ``TypeError`` - ``codec.from_dict``
    zamienia je na ``ProjectError``.
    """
    document = _dict(data["document"])
    text = _str(document["text"])
    ranges = _ranges(document.get("superscript_ranges", []))
    if any(end > len(text) for _start, end in ranges):
        raise ValueError("zakres indeksu górnego poza tekstem")
    speakers = _parse_speakers(document)
    metadata = _dict(document.get("metadata", {}))
    player = _dict(data.get("player", {}))
    return ProjectState(
        text=text,
        superscript_ranges=ranges,
        author=_str(document.get("author", "")),
        date=_str(document.get("date", "")),
        metadata={_str(k): _str(v) for k, v in metadata.items()},
        exported=_bool(data.get("exported", False)),
        audio=_parse_audio(data.get("audio")),
        player=PlayerState(
            position_ms=max(0, _int(player.get("position_ms", 0))),
            loop_a_ms=_optional_int(player.get("loop_a_ms")),
            loop_b_ms=_optional_int(player.get("loop_b_ms")),
            loop_active=_bool(player.get("loop_active", False)),
        ),
        asr=_parse_asr(data.get("asr")),
        review=_parse_review(data, len(text)),
        asr_context=_parse_context(_dict(data.get("asr_context", {}))),
        ignored_warnings=_parse_ignored(data, len(text)),
        anchors=_parse_anchors(data, len(text)),
        speakers=speakers,
        paragraph_speakers=_parse_assignments(document, text, speakers),
        comments=_parse_comments(data, len(text)),
        verified=verified_ranges(_ranges(data.get("verified", []))),
        work=_parse_work(_dict(data.get("work", {}))),
        profile=_str(data.get("profile", "")),
        draft_baseline=_parse_baseline(data.get("draft_baseline")),
        pseudonyms=_parse_pseudonyms(data.get("pseudonyms", [])),
    )


def _parse_pseudonyms(value: Any) -> tuple[NameEntry, ...]:
    """Nazwy do pseudonimizacji (#125); nieznany rodzaj → inna nazwa."""
    entries = []
    for item in map(_dict, _list(value)):
        forms = tuple(form for form in map(_str, _list(item["forms"])) if form)
        category = _str(item.get("category", OTHER))
        if forms:
            entries.append(
                NameEntry(
                    forms,
                    category if category in CATEGORIES else OTHER,
                    _bool(item.get("enabled", True)),
                )
            )
    return tuple(entries)


def _parse_audio(value: Any) -> AudioRef | None:
    if value is None:
        return None
    audio = _dict(value)
    return AudioRef(
        absolute_path=_str(audio["absolute_path"]),
        sha256=_str(audio["sha256"]),
        relative_path=_optional_str(audio.get("relative_path")),
    )


def _parse_asr(value: Any) -> AsrDraft | None:
    if value is None:
        return None
    asr = _dict(value)
    return AsrDraft(
        text=_str(asr["text"]),
        language=_str(asr.get("language", "pl")),
        model=_optional_str(asr.get("model")),
        hotwords=_optional_str(asr.get("hotwords")),
        segments=tuple(
            AsrSegment(
                start_s=_float(s["start_s"]),
                end_s=_float(s["end_s"]),
                text=_str(s["text"]),
                confidence=_float(s["confidence"]),
                words=tuple(
                    AsrWord(
                        start_s=_float(w["start_s"]),
                        end_s=_float(w["end_s"]),
                        text=_str(w["text"]),
                        probability=_float(w["probability"]),
                    )
                    for w in map(_dict, _list(s.get("words", [])))
                ),
                speaker=_optional_int(s.get("speaker")),
            )
            for s in map(_dict, _list(asr.get("segments", [])))
        ),
    )


def _parse_review(data: dict[str, Any], length: int) -> tuple[ReviewEntry, ...]:
    review = tuple(
        ReviewEntry(
            start=_int(e["start"]),
            end=_int(e["end"]),
            applied=_bool(e["applied"]),
            code=_str(e["code"]),
            suggestion_start=_int(e["suggestion_start"]),
            suggestion_end=_int(e["suggestion_end"]),
            original=_str(e["original"]),
            replacement=_str(e["replacement"]),
            superscript_ranges=_ranges(e.get("superscript_ranges", [])),
            source=_str(e.get("source", "rule")),
            confidence=_float(e.get("confidence", 0.0)),
            message=_str(e.get("message", "")),
            word=_str(e.get("word", "")),
            word_start=_int(e.get("word_start", 0)),
        )
        for e in map(_dict, _list(data.get("review", [])))
    )
    if any(not 0 <= e.start <= e.end <= length for e in review):
        raise ValueError("zakres przeglądu poza tekstem")
    return review


def _parse_ignored(data: dict[str, Any], length: int) -> tuple[IgnoredWarning, ...]:
    ignored = tuple(
        IgnoredWarning(
            code=_str(w["code"]),
            start=_int(w["start"]),
            end=_int(w["end"]),
            text=_str(w.get("text", "")),
        )
        for w in map(_dict, _list(data.get("ignored_warnings", [])))
    )
    if any(not 0 <= w.start <= w.end <= length for w in ignored):
        raise ValueError("zakres zignorowanego ostrzeżenia poza tekstem")
    return ignored


def _parse_anchors(data: dict[str, Any], length: int) -> tuple[Anchor, ...]:
    anchors = tuple(
        Anchor(
            start=_int(a["start"]),
            end=_int(a["end"]),
            start_ms=_int(a["start_ms"]),
            end_ms=_int(a["end_ms"]),
            source=_str(a["source"]),
            probability=(
                None if a.get("probability") is None else _float(a["probability"])
            ),
            edited=_bool(a.get("edited", False)),
        )
        for a in map(_dict, _list(data.get("anchors", [])))
    )
    for anchor in anchors:
        check_anchor(anchor, length)
    return anchors


def _parse_comments(data: dict[str, Any], length: int) -> tuple[Comment, ...]:
    comments = tuple(
        Comment(
            id=_str(c["id"]),
            start=_int(c["start"]),
            end=_int(c["end"]),
            quote=_str(c.get("quote", "")),
            author=_str(c.get("author", "")),
            created=_str(c.get("created", "")),
            text=_str(c["text"]),
            replies=tuple(
                Reply(
                    author=_str(r.get("author", "")),
                    created=_str(r.get("created", "")),
                    text=_str(r["text"]),
                )
                for r in map(_dict, _list(c.get("replies", [])))
            ),
            resolved=_bool(c.get("resolved", False)),
        )
        for c in map(_dict, _list(data.get("comments", [])))
    )
    for comment in comments:
        check_comment(comment, length)
    if len({comment.id for comment in comments}) != len(comments):
        raise ValueError("powtórzony identyfikator komentarza")
    return comments


def _parse_speakers(document: dict[str, Any]) -> tuple[Speaker, ...]:
    speakers = tuple(
        Speaker(
            key=_str(entry["key"]),
            label=_str(entry.get("label", "")),
            role=_str(entry.get("role", "other")),
        )
        for entry in map(_dict, _list(document.get("speakers", [])))
    )
    check_speakers(speakers)
    return speakers


def _parse_assignments(
    document: dict[str, Any], text: str, speakers: tuple[Speaker, ...]
) -> dict[int, str]:
    """Mówcy akapitów: pary ``[indeks akapitu, klucz mówcy]``."""
    keys = {speaker.key for speaker in speakers}
    paragraphs = paragraph_count(text)
    assignments: dict[int, str] = {}
    for item in _list(document.get("paragraph_speakers", [])):
        pair = _list(item)
        if len(pair) != 2:
            raise ValueError("przypisanie mówcy musi mieć dwa elementy")
        index, key = _int(pair[0]), _str(pair[1])
        if not 0 <= index < paragraphs or key not in keys or index in assignments:
            raise ValueError("nieprawidłowe przypisanie mówcy")
        assignments[index] = key
    return assignments


def _parse_baseline(value: Any) -> Version | None:
    """Szkic po wstawieniu (opcjonalny, #74); uszkodzony nie blokuje projektu."""
    if value is None:
        return None
    try:
        baseline = _dict(value)
        text = _str(baseline.get("text", ""))
        speakers = {
            _int(index): _str(key)
            for index, key in map(_list, _list(baseline.get("paragraph_speakers", [])))
        }
        ranges = _ranges(baseline.get("superscript_ranges", []))
    except (TypeError, ValueError):
        return None
    return Version(text, ranges, speakers)


def _parse_context(context: dict[str, Any]) -> AsrContext:
    """Kontekst nagrania; kwestionariusz, wskazania pytań i wykluczenia są
    opcjonalne - projekty sprzed zgłoszeń #47, #72 i #122 ich nie mają."""
    marks = map(_dict, _list(context.get("question_marks", [])))
    return AsrContext(
        prompt=_str(context.get("prompt", "")),
        vocabulary=tuple(map(_str, _list(context.get("vocabulary", [])))),
        questionnaire=tuple(map(_str, _list(context.get("questionnaire", [])))),
        question_marks=tuple(
            QuestionMark(_int(mark.get("question")), _str(mark.get("paragraph", "")))
            for mark in marks
        ),
        excluded_vocabulary=tuple(
            map(_str, _list(context.get("excluded_vocabulary", [])))
        ),
    )


def _parse_work(work: dict[str, Any]) -> WorkLog:
    duration = _optional_int(work.get("audio_duration_ms"))
    log = WorkLog(
        seconds=max(0, _int(work.get("seconds", 0))),
        audio_duration_ms=duration if duration and duration > 0 else None,
        days=tuple(
            WorkDay(
                date=_str(day["date"]),
                seconds=max(0, _int(day.get("seconds", 0))),
                covered_start_ms=max(0, _int(day.get("covered_start_ms", 0))),
            )
            for day in map(_dict, _list(work.get("days", [])))
        ),
    )
    if len({day.date for day in log.days}) != len(log.days):
        raise ValueError("powtórzony dzień pracy")
    return log


def _dict(value: Any) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise TypeError("oczekiwano obiektu")
    return value


def _list(value: Any) -> list[Any]:
    if not isinstance(value, list):
        raise TypeError("oczekiwano listy")
    return value


def _str(value: Any) -> str:
    if not isinstance(value, str):
        raise TypeError("oczekiwano tekstu")
    return value


def _optional_str(value: Any) -> str | None:
    return None if value is None else _str(value)


def _bool(value: Any) -> bool:
    if not isinstance(value, bool):
        raise TypeError("oczekiwano wartości logicznej")
    return value


def _int(value: Any) -> int:
    if not isinstance(value, int) or isinstance(value, bool):
        raise TypeError("oczekiwano liczby całkowitej")
    return value


def _optional_int(value: Any) -> int | None:
    return None if value is None else _int(value)


def _float(value: Any) -> float:
    if isinstance(value, bool) or not isinstance(value, int | float):
        raise TypeError("oczekiwano liczby")
    return float(value)


def _ranges(value: Any) -> tuple[tuple[int, int], ...]:
    ranges: list[tuple[int, int]] = []
    for item in _list(value):
        pair = _list(item)
        if len(pair) != 2:
            raise ValueError("zakres musi mieć dwa elementy")
        start, end = _int(pair[0]), _int(pair[1])
        if not 0 <= start < end:
            raise ValueError("nieprawidłowy zakres")
        ranges.append((start, end))
    return tuple(ranges)
