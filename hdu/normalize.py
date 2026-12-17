"""Local DEMO terminology (report section 6.8).

Identifiers such as DEMO:SYM001 are FICTIONAL project-specific ids; they are NOT SNOMED CT / UMLS /
ICD codes. Exact (case-insensitive) matches and supported aliases are linked; ambiguous abbreviations
are preserved without assigning a concept; lexical overlap (Jaccard, eq. 8) only *ranks* candidates for
a reviewer and never auto-links.
"""
from __future__ import annotations

import re

from .synth import VOCAB

TERMINOLOGY_VERSION = "demo-1.0"
_PREFIX = {"SYMPTOM": "SYM", "PROBLEM": "PRB", "MEDICATION": "MED", "TEST": "TST",
           "TREATMENT": "TRT", "PROCEDURE": "PRC"}

CONCEPTS: dict[str, dict] = {}   # concept_id -> {label, type}
_BY_LABEL: dict[tuple[str, str], str] = {}
for _etype, _terms in VOCAB.items():
    for _i, _t in enumerate(_terms, start=1):
        _cid = f"DEMO:{_PREFIX[_etype]}{_i:03d}"
        CONCEPTS[_cid] = {"label": _t, "type": _etype}
        _BY_LABEL[(_etype, _t.lower())] = _cid

ALIASES = {("TEST", "cxr"): "chest X-ray", ("TEST", "ekg"): "ECG", ("TEST", "ecg"): "ECG"}
AMBIGUOUS_ABBREVIATIONS = {"sob", "ms", "ca", "pt", "cp"}


def _norm(s: str) -> str:
    return re.sub(r"\s+", " ", s.strip().lower())


def _tokens(s: str) -> set[str]:
    return set(re.findall(r"[a-z0-9]+", s.lower()))


def jaccard(a: str, b: str) -> float:
    """Eq. (8): |tokens(a) ∩ tokens(b)| / |tokens(a) ∪ tokens(b)|."""
    ta, tb = _tokens(a), _tokens(b)
    return len(ta & tb) / len(ta | tb) if ta | tb else 0.0


def link(mention_text: str, etype: str) -> dict:
    """Return {concept_id, terminology_version, flags, candidates}."""
    key = _norm(mention_text)
    if key in AMBIGUOUS_ABBREVIATIONS:
        return {"concept_id": None, "flags": ["ambiguous_abbreviation"], "candidates": []}
    cid = _BY_LABEL.get((etype, key))
    if cid is None and (etype, key) in ALIASES:
        cid = _BY_LABEL[(etype, ALIASES[(etype, key)].lower())]
    if cid:
        return {"concept_id": cid, "flags": [], "candidates": []}
    cands = sorted(
        ((jaccard(mention_text, c["label"]), cid2, c["label"]) for cid2, c in CONCEPTS.items() if c["type"] == etype),
        reverse=True,
    )
    cands = [(round(j, 3), cid2, lab) for j, cid2, lab in cands if j >= 0.34][:3]
    flags = ["candidate_concept_needs_review"] if cands else ["no_local_concept"]
    return {"concept_id": None, "flags": flags, "candidates": cands}
