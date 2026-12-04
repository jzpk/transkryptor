"""Serializacja stanu projektu do JSON; odczyt z walidacją pól jest w ``decode.py``."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from transkryptor.document.anchors import Anchor
from transkryptor.document.comments import Comment
from transkryptor.document.diff import Version
from transkryptor.document.project.decode import parse_state
from transkryptor.document.project.errors import invalid
from transkryptor.document.project.migrations import SCHEMA_VERSION, migrate
from transkryptor.document.project.model import (
    AsrSegment,
    ProjectState,
)
from transkryptor.document.project.paths import relative_audio_path
from transkryptor.document.work_log import WorkLog


def to_dict(state: ProjectState, project_path: Path | None = None) -> dict[str, Any]:
    """Słownik JSON projektu; ścieżka względna liczona od ``project_path``."""
    audio: dict[str, Any] | None = None
    if state.audio is not None:
        relative = state.audio.relative_path
        if project_path is not None:
            relative = relative_audio_path(state.audio.absolute_path, project_path)
        audio = {
            "relative_path": relative,
            "absolute_path": state.audio.absolute_path,
            "sha256": state.audio.sha256,
        }
    return {
        "schema_version": SCHEMA_VERSION,
        "document": {
            "text": state.text,
            "superscript_ranges": [list(r) for r in state.superscript_ranges],
            "author": state.author,
            "date": state.date,
            "metadata": dict(state.metadata),
            "speakers": [
                {"key": s.key, "label": s.label, "role": s.role} for s in state.speakers
            ],
            "paragraph_speakers": [
                [index, key] for index, key in sorted(state.paragraph_speakers.items())
            ],
        },
        "exported": state.exported,
        "audio": audio,
        "player": {
            "position_ms": state.player.position_ms,
            "loop_a_ms": state.player.loop_a_ms,
            "loop_b_ms": state.player.loop_b_ms,
            "loop_active": state.player.loop_active,
        },
        "asr": (
            None
            if state.asr is None
            else {
                "text": state.asr.text,
                "language": state.asr.language,
                "model": state.asr.model,
                "hotwords": state.asr.hotwords,
                "segments": [_segment_dict(s) for s in state.asr.segments],
            }
        ),
        "review": [
            {
                "start": e.start,
                "end": e.end,
                "applied": e.applied,
                "code": e.code,
                "suggestion_start": e.suggestion_start,
                "suggestion_end": e.suggestion_end,
                "original": e.original,
                "replacement": e.replacement,
                "superscript_ranges": [list(r) for r in e.superscript_ranges],
                "source": e.source,
                "confidence": e.confidence,
                "message": e.message,
                "word": e.word,
                "word_start": e.word_start,
            }
            for e in state.review
        ],
        "asr_context": {
            "prompt": state.asr_context.prompt,
            "vocabulary": list(state.asr_context.vocabulary),
            "questionnaire": list(state.asr_context.questionnaire),
            "excluded_vocabulary": list(state.asr_context.excluded_vocabulary),
            "question_marks": [
                {"question": m.question, "paragraph": m.paragraph}
                for m in state.asr_context.question_marks
            ],
        },
        "ignored_warnings": [
            {"code": w.code, "start": w.start, "end": w.end, "text": w.text}
            for w in state.ignored_warnings
        ],
        "anchors": [_anchor_dict(a) for a in state.anchors],
        "comments": [_comment_dict(c) for c in state.comments],
        "verified": [list(r) for r in state.verified],
        "work": _work_dict(state.work),
        "profile": state.profile,
        "draft_baseline": _baseline_dict(state.draft_baseline),
        "pseudonyms": [
            {"forms": list(e.forms), "category": e.category, "enabled": e.enabled}
            for e in state.pseudonyms
        ],
    }


def _baseline_dict(baseline: Version | None) -> dict[str, Any] | None:
    if baseline is None:
        return None
    return {
        "text": baseline.text,
        "superscript_ranges": [list(r) for r in baseline.superscript_ranges],
        "paragraph_speakers": [
            [index, key] for index, key in sorted(baseline.paragraph_speakers.items())
        ],
    }


def _work_dict(work: WorkLog) -> dict[str, Any]:
    data: dict[str, Any] = {
        "seconds": work.seconds,
        "days": [
            {
                "date": day.date,
                "seconds": day.seconds,
                "covered_start_ms": day.covered_start_ms,
            }
            for day in work.days
        ],
    }
    if work.audio_duration_ms is not None:
        data["audio_duration_ms"] = work.audio_duration_ms
    return data


def _segment_dict(segment: AsrSegment) -> dict[str, Any]:
    data: dict[str, Any] = {
        "start_s": segment.start_s,
        "end_s": segment.end_s,
        "text": segment.text,
        "confidence": segment.confidence,
    }
    if segment.words:
        data["words"] = [
            {
                "start_s": w.start_s,
                "end_s": w.end_s,
                "text": w.text,
                "probability": w.probability,
            }
            for w in segment.words
        ]
    if segment.speaker is not None:
        data["speaker"] = segment.speaker
    return data


def _anchor_dict(anchor: Anchor) -> dict[str, Any]:
    data: dict[str, Any] = {
        "start": anchor.start,
        "end": anchor.end,
        "start_ms": anchor.start_ms,
        "end_ms": anchor.end_ms,
        "source": anchor.source,
    }
    if anchor.probability is not None:
        data["probability"] = anchor.probability
    if anchor.edited:
        data["edited"] = True
    return data


def _comment_dict(comment: Comment) -> dict[str, Any]:
    data: dict[str, Any] = {
        "id": comment.id,
        "start": comment.start,
        "end": comment.end,
        "quote": comment.quote,
        "author": comment.author,
        "created": comment.created,
        "text": comment.text,
        "replies": [
            {"author": r.author, "created": r.created, "text": r.text}
            for r in comment.replies
        ],
    }
    if comment.resolved:
        data["resolved"] = True
    return data


def dumps(state: ProjectState, project_path: Path | None = None) -> str:
    return json.dumps(to_dict(state, project_path), ensure_ascii=False, indent=1)


def from_dict(data: Any) -> ProjectState:
    """Odtwarza stan z JSON po migracji; błąd schematu → ``ProjectError``."""
    data = migrate(data)
    try:
        return parse_state(data)
    except (KeyError, TypeError, ValueError) as exc:
        raise invalid() from exc


def loads(raw: str) -> ProjectState:
    try:
        data = json.loads(raw)
    except ValueError as exc:
        raise invalid() from exc
    return from_dict(data)
