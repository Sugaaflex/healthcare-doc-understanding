import copy

from hdu.schema import validate_document


def _doc():
    text = "No fever. Paracetamol given."
    ev = lambda s, e: {"page_id": "1", "start": s, "end": e}
    return {
        "schema_version": "1.0.0", "document_id": "D", "pages": [{"page_id": "1", "text": text}],
        "mentions": [
            {"document_id": "D", "page_id": "1", "mention_id": "M1", "mention_text": "fever", "start": 3, "end": 8,
             "entity_type": "SYMPTOM", "assertion": "absent", "temporality": "current", "experiencer": "patient",
             "concept_id": None, "terminology_version": None, "evidence": ev(3, 8), "review_status": "pending"},
            {"document_id": "D", "page_id": "1", "mention_id": "M2", "mention_text": "Paracetamol", "start": 10,
             "end": 21, "entity_type": "MEDICATION", "assertion": "present", "temporality": "current",
             "experiencer": "patient", "concept_id": None, "terminology_version": None, "evidence": ev(10, 21),
             "review_status": "pending"},
        ],
        "relations": [{"relation_id": "L1", "type": "treated_by", "head": "M1", "tail": "M2", "evidence": ev(3, 21)}],
    }


def test_valid_document_passes():
    assert validate_document(_doc()) == []


def test_span_must_equal_source_slice():
    d = _doc(); d["mentions"][0]["start"] = 4
    d["mentions"][0]["evidence"]["start"] = 4
    assert any("source slice" in p for p in validate_document(d))


def test_duplicate_mention_id_rejected():
    d = _doc(); d["mentions"][1]["mention_id"] = "M1"
    assert any("duplicate mention_id" in p for p in validate_document(d))


def test_unknown_entity_label_rejected():
    d = _doc(); d["mentions"][0]["entity_type"] = "DIAGNOSIS"
    assert validate_document(d)


def test_dangling_relation_endpoint_rejected():
    d = _doc(); d["relations"][0]["tail"] = "M9"
    assert any("dangling" in p for p in validate_document(d))


def test_relation_type_constraint_enforced():
    d = _doc()
    d["relations"][0] = {"relation_id": "L1", "type": "treated_by", "head": "M2", "tail": "M1",
                         "evidence": {"page_id": "1", "start": 3, "end": 21}}  # inverse edge
    assert any("not allowed" in p for p in validate_document(d))


def test_wrong_schema_version_rejected():
    d = copy.deepcopy(_doc()); d["schema_version"] = "9.9.9"
    assert validate_document(d)
