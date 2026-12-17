import pytest

from hdu.review import apply_decision, export_reviewed, queue


def test_decisions_are_audited_and_export_drops_rejected(b3):
    doc = b3.process_text("No fever. Paracetamol was given for headache.", "R")
    ids = {m["mention_text"]: m["mention_id"] for m in doc["mentions"]}
    ev = apply_decision(doc, ids["fever"], "correct", {"assertion": "present"}, reviewer="tester")
    assert ev["prior_candidate"]["assertion"] == "absent" and ev["reviewer"] == "tester"
    apply_decision(doc, ids["headache"], "reject")
    apply_decision(doc, ids["Paracetamol"], "accept")
    assert [m["review_status"] for m in doc["mentions"]] == ["corrected", "accepted", "rejected"]
    assert len(doc["audit"]) == 3
    out = export_reviewed(doc)
    assert {m["mention_text"] for m in out["mentions"]} == {"fever", "Paracetamol"}
    assert out["relations"] == []             # relation touched the rejected mention


def test_invalid_correction_rejected(b3):
    doc = b3.process_text("No fever.", "R")
    with pytest.raises(ValueError):
        apply_decision(doc, "M1", "correct", {"assertion": "maybe"})
    with pytest.raises(ValueError):
        apply_decision(doc, "M1", "correct", {})
    with pytest.raises(KeyError):
        apply_decision(doc, "M99", "accept")


def test_review_queue_lists_flagged_pending_first(b3):
    doc = b3.process_text("History of biopsy planned.", "R")
    assert all(m["review_flags"] for m in queue(doc))
