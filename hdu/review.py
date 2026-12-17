"""Human-review workflow with an audit trail (report section 6.8, Fig. 3).

An accepted candidate is NOT proof of clinical truth; it records an annotation decision in the research
workflow. Each decision stores the prior candidate, the reviewer decision, corrected values, a timestamp and
the configuration version.
"""
from __future__ import annotations

import copy
import datetime as dt

from .schema import ASSERTIONS, EXPERIENCERS, TEMPORALITIES

DECISIONS = ("accept", "reject", "correct")
EDITABLE = {"assertion": ASSERTIONS, "temporality": TEMPORALITIES, "experiencer": EXPERIENCERS}
_STATUS = {"accept": "accepted", "reject": "rejected", "correct": "corrected"}


def apply_decision(doc: dict, mention_id: str, decision: str, corrections: dict | None = None,
                   reviewer: str = "reviewer", now: dt.datetime | None = None) -> dict:
    """Mutate `doc` in place and append an audit event. Returns the event."""
    if decision not in DECISIONS:
        raise ValueError(f"decision must be one of {DECISIONS}")
    mention = next((m for m in doc["mentions"] if m["mention_id"] == mention_id), None)
    if mention is None:
        raise KeyError(f"unknown mention_id {mention_id}")
    corrections = corrections or {}
    if decision == "correct":
        if not corrections:
            raise ValueError("a 'correct' decision needs at least one corrected field")
        for k, v in corrections.items():
            if k not in EDITABLE or v not in EDITABLE[k]:
                raise ValueError(f"cannot set {k}={v!r}")
    prior = {k: mention[k] for k in ("assertion", "temporality", "experiencer", "review_status")}
    if decision == "correct":
        mention.update(corrections)
    mention["review_status"] = _STATUS[decision]
    event = {
        "timestamp": (now or dt.datetime.now(dt.timezone.utc)).isoformat(timespec="seconds"),
        "mention_id": mention_id, "prior_candidate": prior, "decision": decision,
        "corrected_values": corrections, "reviewer": reviewer,
        "config": {"mode": doc["config"]["mode"], "schema_version": doc["schema_version"],
                   "terminology_version": doc["config"].get("terminology_version")},
    }
    doc.setdefault("audit", []).append(event)
    return event


def export_reviewed(doc: dict, include_pending: bool = True) -> dict:
    """Versioned export: rejected candidates are dropped; relations touching them are dropped too."""
    out = copy.deepcopy(doc)
    keep = {m["mention_id"] for m in out["mentions"]
            if m["review_status"] != "rejected" and (include_pending or m["review_status"] != "pending")}
    out["mentions"] = [m for m in out["mentions"] if m["mention_id"] in keep]
    ref_ids = {r["reference_id"] for r in out.get("references", [])}
    out["relations"] = [r for r in out["relations"]
                        if (r["head"] in keep or r["head"] in ref_ids) and r["tail"] in keep]
    return out


def queue(doc: dict) -> list[dict]:
    """Mentions that need attention first: flagged and still pending."""
    items = [m for m in doc["mentions"] if m["review_status"] == "pending" and m.get("review_flags")]
    return sorted(items, key=lambda m: m["start"])
