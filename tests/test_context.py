import pytest

from hdu.context import assign_context
from hdu.preprocess import preprocess


def ctx(text, *terms):
    """terms: (surface, type). Locate each surface in text (first occurrence at/after previous one)."""
    prep = preprocess(text)
    ms, pos = [], 0
    for i, (surf, et) in enumerate(terms, 1):
        s = text.index(surf, pos)
        ms.append({"mention_id": f"M{i}", "start": s, "end": s + len(surf), "entity_type": et})
        pos = s + len(surf)
    return assign_context(prep, ms)


def test_negation_scope_stops_at_but():            # T2 / report 6.6.1
    r = ctx("No fever, but cough persists.", ("fever", "SYMPTOM"), ("cough", "SYMPTOM"))
    assert r["M1"]["assertion"] == "absent"
    assert r["M2"]["assertion"] == "present"


@pytest.mark.parametrize("text", ["No fever.", "Denies fever.", "Patient denies fever.", "Negative for fever.",
                                  "Without fever.", "No evidence of fever."])
def test_negation_cues(text):
    assert ctx(text, ("fever", "SYMPTOM"))["M1"]["assertion"] == "absent"


def test_post_negation():
    assert ctx("Fever absent.", ("Fever", "SYMPTOM"))["M1"]["assertion"] == "absent"


def test_possible_is_separate_from_negation():
    r = ctx("Possible pneumonia.", ("pneumonia", "PROBLEM"))["M1"]
    assert (r["assertion"], r["temporality"], r["experiencer"]) == ("possible", "unspecified", "patient")


def test_history_cue_gives_historical():
    r = ctx("History of asthma.", ("asthma", "PROBLEM"))["M1"]
    assert (r["assertion"], r["temporality"]) == ("present", "historical")


def test_family_experiencer_not_patient_finding():
    r = ctx("Mother has asthma.", ("asthma", "PROBLEM"))["M1"]
    assert (r["assertion"], r["temporality"], r["experiencer"]) == ("present", "unspecified", "family")


def test_family_history_heading_sets_experiencer():
    r = ctx("FAMILY HISTORY: Asthma, diabetes.", ("Asthma", "PROBLEM"), ("diabetes", "PROBLEM"))
    assert r["M1"]["experiencer"] == r["M2"]["experiencer"] == "family"


def test_past_history_heading_sets_historical():
    r = ctx("PAST HISTORY: Asthma.", ("Asthma", "PROBLEM"))["M1"]
    assert r["temporality"] == "historical"


def test_local_cue_beats_section_default():
    r = ctx("PAST HISTORY: No asthma.", ("asthma", "PROBLEM"))["M1"]
    assert r["assertion"] == "absent"


def test_planned_test_is_not_a_result():
    r = ctx("ECG planned tomorrow.", ("ECG", "TEST"))["M1"]
    assert (r["assertion"], r["temporality"]) == ("present", "planned")


def test_planned_applies_to_test_not_to_its_indication():
    r = ctx("ECG was ordered for chest pain.", ("ECG", "TEST"), ("chest pain", "SYMPTOM"))
    assert r["M1"]["temporality"] == "planned" and r["M2"]["temporality"] == "current"


def test_conflicting_cues_flagged_for_review():
    r = ctx("History of biopsy planned.", ("biopsy", "PROCEDURE"))["M1"]
    assert "conflicting_cues" in r["flags"]


def test_evidence_cue_offsets_are_recorded():
    text = "No fever."
    c = ctx(text, ("fever", "SYMPTOM"))["M1"]["cues"][0]
    assert text[c["start"]:c["end"]] == c["text"] == "No" and c["rule"] == "NEG_PRE"
