import json
from pathlib import Path

import pytest

from hdu.ingest import IngestError
from hdu.pipeline import Pipeline, to_flat_rows
from hdu.schema import validate_document

ROOT = Path(__file__).resolve().parent.parent


def facts(doc):
    return {m["mention_text"].lower(): (m["entity_type"], m["assertion"], m["temporality"], m["experiencer"])
            for m in doc["mentions"]}


def test_report_worked_example_D01_exact_offsets(b3):      # report section 7.5
    text = "No fever. Cough persists. Paracetamol was given for headache."
    doc = b3.process_text(text, "D01")
    got = [(m["mention_text"], m["start"], m["end"], m["entity_type"], m["assertion"]) for m in doc["mentions"]]
    assert got == [("fever", 3, 8, "SYMPTOM", "absent"), ("Cough", 10, 15, "SYMPTOM", "present"),
                   ("Paracetamol", 26, 37, "MEDICATION", "present"), ("headache", 52, 60, "SYMPTOM", "present")]
    assert [(r["type"], r["head"], r["tail"]) for r in doc["relations"]] == [("treated_by", "M4", "M3")]
    assert doc["validation"]["valid"]


def test_report_examples_key_facts(b3):
    ex = {d["id"]: d for d in json.loads((ROOT / "data/fixtures/report_examples.json").read_text())}
    f = facts(b3.process_text(ex["D02"]["text"], "D02"))
    assert f["asthma"][1:] == ("present", "unspecified", "family")
    assert f["pneumonia"][1] == "possible" and f["chest x-ray"][2] == "planned"
    f = facts(b3.process_text(ex["D07"]["text"], "D07"))
    assert f["fever"][1] == "absent" and f["chest pain"][1] == "present"
    f = facts(b3.process_text(ex["D08"]["text"], "D08"))
    assert f["biopsy"][:3] == ("PROCEDURE", "present", "planned") and f["rest"][0] == "TREATMENT"
    d06 = b3.process_text(ex["D06"]["text"], "D06")
    assert not d06["relations"] and d06["review_flags"][0]["type"] == "ambiguous_reference"
    d04 = b3.process_text(ex["D04"]["text"], "D04")
    assert [r["type"] for r in d04["relations"]] == ["investigated_by"]


def test_T1_clean_input_exact_spans_and_valid_record(b3):
    doc = b3.process_text("Reports cough and wheezing.", "T1")
    for m in doc["mentions"]:
        assert doc["pages"][0]["text"][m["start"]:m["end"]] == m["mention_text"]
    assert validate_document(doc) == []


def test_T2_context_contrast(b3):
    f = facts(b3.process_text("No fever, but chest pain persists. Mother has asthma. Possible anemia.", "T2"))
    assert f["fever"][1] == "absent" and f["chest pain"][1] == "present"
    assert f["asthma"][3] == "family" and f["anemia"][1] == "possible"


def test_no_entity_text_yields_empty_valid_record(b3):
    doc = b3.process_text("The weather was pleasant and the clinic was quiet.", "E")
    assert doc["mentions"] == [] and doc["validation"]["valid"]


def test_T5_invalid_input_rejected_with_reason(b3):
    with pytest.raises(IngestError, match="unsupported"):
        b3.process_bytes(b"x", "notes.docx")
    with pytest.raises(IngestError, match="empty"):
        b3.process_bytes(b"   \n ", "blank.txt")
    with pytest.raises(IngestError, match="UTF-8"):
        b3.process_bytes(b"\xff\xfe\x00bad", "bad.txt")


def test_every_mode_exports_schema_valid_records():
    for mode in ("B0", "B1", "B2", "B3"):
        doc = Pipeline.from_models(mode).process_text("No fever. ECG planned. Aspirin was given for headache.", "X")
        assert doc["validation"]["valid"], (mode, doc["validation"])
        assert doc["config"]["mode"] == mode


def test_b0_b1_use_default_context_b2_uses_rules():
    t = "No fever."
    for mode in ("B0", "B1"):
        m = Pipeline.from_models(mode).process_text(t, "X")["mentions"][0]
        assert m["assertion"] == "present"          # context-free baselines
    assert Pipeline.from_models("B2").process_text(t, "X")["mentions"][0]["assertion"] == "absent"


def test_flat_rows_round_trip(b3):
    doc = b3.process_text("Paracetamol was given for headache.", "X")
    rows = to_flat_rows(doc)
    assert len(rows) == len(doc["mentions"]) and "treated_by" in "".join(r["relations"] for r in rows)


def test_oracle_mode_uses_supplied_spans(b3):
    doc = b3.process_text("No fever.", "X", gold_spans={"1": [(3, 8, "SYMPTOM")]})
    assert doc["config"]["oracle_mentions"] and doc["mentions"][0]["mention_text"] == "fever"


def test_ambiguous_abbreviation_not_linked_and_flagged():
    from hdu.normalize import link
    r = link("SOB", "SYMPTOM")
    assert r["concept_id"] is None and "ambiguous_abbreviation" in r["flags"]
