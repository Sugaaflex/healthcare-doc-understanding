from hdu.preprocess import preprocess
from hdu.relations import extract_relations


def rel(text, *terms):
    prep = preprocess(text)
    ms, pos = [], 0
    for i, (surf, et) in enumerate(terms, 1):
        s = text.index(surf, pos)
        ms.append({"mention_id": f"M{i}", "start": s, "end": s + len(surf), "entity_type": et})
        pos = s + len(surf)
    return extract_relations(prep, ms)


def test_treated_by_direction_head_is_symptom_tail_is_medication():
    r, _, _ = rel("Paracetamol was given for headache.", ("Paracetamol", "MEDICATION"), ("headache", "SYMPTOM"))
    assert [(x["type"], x["head"], x["tail"]) for x in r] == [("treated_by", "M2", "M1")]


def test_investigated_by():
    r, _, _ = rel("ECG was ordered for chest pain.", ("ECG", "TEST"), ("chest pain", "SYMPTOM"))
    assert [(x["type"], x["head"], x["tail"]) for x in r] == [("investigated_by", "M2", "M1")]


def test_reveals():
    r, _, _ = rel("X-ray showed pneumonia.", ("X-ray", "TEST"), ("pneumonia", "PROBLEM"))
    assert [(x["type"], x["head"], x["tail"]) for x in r] == [("reveals", "M1", "M2")]


def test_ambiguous_link_emits_no_relation():           # T4
    r, _, _ = rel("Paracetamol and rest and cough.", ("Paracetamol", "MEDICATION"), ("rest", "TREATMENT"),
                  ("cough", "SYMPTOM"))
    assert r == []


def test_no_relation_without_supporting_wording():     # T4
    r, _, _ = rel("Paracetamol. Headache.", ("Paracetamol", "MEDICATION"), ("Headache", "SYMPTOM"))
    assert r == []


def test_entity_type_constraint_blocks_wrong_pair():
    r, _, _ = rel("Biopsy was given for ECG.", ("Biopsy", "PROCEDURE"), ("ECG", "TEST"))
    assert r == []


def test_unique_coreference_resolved():
    r, refs, flags = rel("Headache was recorded. This symptom persisted.", ("Headache", "SYMPTOM"))
    assert [(x["type"], x["head"], x["tail"]) for x in r] == [("corefers_to", "REF1", "M1")]
    assert refs[0]["resolved"] and not flags


def test_two_antecedents_abstain_and_flag():
    r, refs, flags = rel("Cough and headache were reported. This symptom persisted.",
                         ("Cough", "SYMPTOM"), ("headache", "SYMPTOM"))
    assert r == [] and not refs[0]["resolved"]
    assert flags[0]["type"] == "ambiguous_reference"


def test_reference_without_antecedent_is_flagged_not_guessed():
    r, refs, flags = rel("This symptom persisted.")
    assert r == [] and flags[0]["type"] == "unresolved_reference"


def test_form_label_value_association_with_bullet():
    r, _, _ = rel("- Test: ECG. Indication: chest pain. Result: not documented.", ("ECG", "TEST"),
                  ("chest pain", "SYMPTOM"))
    assert [(x["type"], x["head"], x["tail"]) for x in r] == [("investigated_by", "M2", "M1")]
