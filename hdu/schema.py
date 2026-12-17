"""Versioned output contract (report section 7.4) and validation invariants (7.4.1)."""
from __future__ import annotations

from typing import Any

import jsonschema

from . import SCHEMA_VERSION

ENTITY_TYPES = ["SYMPTOM", "PROBLEM", "MEDICATION", "TEST", "TREATMENT", "PROCEDURE"]
ASSERTIONS = ["present", "absent", "possible", "conditional", "unknown"]
TEMPORALITIES = ["current", "historical", "planned", "unspecified"]
EXPERIENCERS = ["patient", "family", "other", "unknown"]
REVIEW_STATUSES = ["pending", "accepted", "rejected", "corrected"]
RELATION_TYPES = ["treated_by", "investigated_by", "reveals", "corefers_to"]

# (head types, tail types) allowed per relation type -- section 6.7
RELATION_CONSTRAINTS = {
    "treated_by": ({"SYMPTOM", "PROBLEM"}, {"MEDICATION", "TREATMENT", "PROCEDURE"}),
    "investigated_by": ({"SYMPTOM", "PROBLEM"}, {"TEST"}),
    "reveals": ({"TEST"}, {"PROBLEM", "SYMPTOM"}),
    "corefers_to": ({"REFERENCE"}, set(ENTITY_TYPES)),
}

_evidence = {
    "type": "object",
    "required": ["page_id", "start", "end"],
    "properties": {
        "page_id": {"type": "string", "minLength": 1},
        "start": {"type": "integer", "minimum": 0},
        "end": {"type": "integer", "minimum": 0},
        "sentence": {"type": "string"},
        "section": {"type": ["string", "null"]},
        "cues": {"type": "array"},
        "bbox": {"type": ["array", "null"]},
        "bbox_norm": {"type": ["array", "null"]},
    },
}

DOCUMENT_SCHEMA: dict[str, Any] = {
    "$schema": "https://json-schema.org/draft/2020-12/schema",
    "type": "object",
    "required": ["schema_version", "document_id", "pages", "mentions", "relations"],
    "properties": {
        "schema_version": {"const": SCHEMA_VERSION},
        "document_id": {"type": "string", "minLength": 1},
        "config": {"type": "object"},
        "pages": {
            "type": "array",
            "items": {
                "type": "object",
                "required": ["page_id", "text"],
                "properties": {"page_id": {"type": "string", "minLength": 1}, "text": {"type": "string"}},
            },
        },
        "mentions": {
            "type": "array",
            "items": {
                "type": "object",
                "required": [
                    "document_id", "page_id", "mention_id", "mention_text", "start", "end",
                    "entity_type", "assertion", "temporality", "experiencer",
                    "concept_id", "terminology_version", "evidence", "review_status",
                ],
                "properties": {
                    "document_id": {"type": "string", "minLength": 1},
                    "page_id": {"type": "string", "minLength": 1},
                    "mention_id": {"type": "string", "minLength": 1},
                    "mention_text": {"type": "string", "minLength": 1},
                    "start": {"type": "integer", "minimum": 0},
                    "end": {"type": "integer", "minimum": 1},
                    "entity_type": {"enum": ENTITY_TYPES},
                    "assertion": {"enum": ASSERTIONS},
                    "temporality": {"enum": TEMPORALITIES},
                    "experiencer": {"enum": EXPERIENCERS},
                    "concept_id": {"type": ["string", "null"]},
                    "terminology_version": {"type": ["string", "null"]},
                    "evidence": _evidence,
                    "review_status": {"enum": REVIEW_STATUSES},
                    "review_flags": {"type": "array", "items": {"type": "string"}},
                },
            },
        },
        "references": {"type": "array"},
        "relations": {
            "type": "array",
            "items": {
                "type": "object",
                "required": ["relation_id", "type", "head", "tail", "evidence"],
                "properties": {
                    "relation_id": {"type": "string"},
                    "type": {"enum": RELATION_TYPES},
                    "head": {"type": "string"},
                    "tail": {"type": "string"},
                    "evidence": _evidence,
                },
            },
        },
        "review_flags": {"type": "array"},
    },
}


class ValidationError(Exception):
    """Raised when an extraction record violates the output contract."""


def validate_document(doc: dict) -> list[str]:
    """Return a list of violation strings (empty list == valid).

    Structural validation (JSON Schema) plus the semantic invariants from section 7.4.1:
    exact span slice match, unique IDs, known endpoints, relation type constraints.
    A record passing these checks is structurally valid, NOT necessarily clinically correct.
    """
    problems: list[str] = []
    validator = jsonschema.Draft202012Validator(DOCUMENT_SCHEMA)
    for err in validator.iter_errors(doc):
        problems.append(f"schema: {'/'.join(map(str, err.path))}: {err.message}")
    if problems:
        return problems

    pages = {p["page_id"]: p["text"] for p in doc["pages"]}
    if len(pages) != len(doc["pages"]):
        problems.append("duplicate page_id")

    ids: dict[str, str] = {}
    for m in doc["mentions"]:
        mid = m["mention_id"]
        if mid in ids:
            problems.append(f"duplicate mention_id {mid}")
        ids[mid] = m["entity_type"]
        text = pages.get(m["page_id"])
        if text is None:
            problems.append(f"{mid}: unknown page_id {m['page_id']}")
            continue
        if not (0 <= m["start"] < m["end"] <= len(text)):
            problems.append(f"{mid}: span out of range")
        elif text[m["start"]:m["end"]] != m["mention_text"]:
            problems.append(f"{mid}: mention_text does not equal source slice")
        ev = m["evidence"]
        if (ev["start"], ev["end"], ev["page_id"]) != (m["start"], m["end"], m["page_id"]):
            problems.append(f"{mid}: evidence span differs from mention span")
    for r in doc.get("references", []):
        ids[r["reference_id"]] = "REFERENCE"
        text = pages.get(r["page_id"], "")
        if text[r["start"]:r["end"]] != r["text"]:
            problems.append(f"{r['reference_id']}: reference text does not equal source slice")

    seen_rel: set[str] = set()
    for r in doc["relations"]:
        if r["relation_id"] in seen_rel:
            problems.append(f"duplicate relation_id {r['relation_id']}")
        seen_rel.add(r["relation_id"])
        for end in ("head", "tail"):
            if r[end] not in ids:
                problems.append(f"{r['relation_id']}: dangling {end} {r[end]}")
        if r["head"] in ids and r["tail"] in ids:
            heads, tails = RELATION_CONSTRAINTS[r["type"]]
            if ids[r["head"]] not in heads or ids[r["tail"]] not in tails:
                problems.append(
                    f"{r['relation_id']}: {r['type']} not allowed for "
                    f"{ids[r['head']]} -> {ids[r['tail']]}"
                )
    return problems


def assert_valid(doc: dict) -> None:
    problems = validate_document(doc)
    if problems:
        raise ValidationError("; ".join(problems))
