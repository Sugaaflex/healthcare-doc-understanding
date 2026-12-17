"""Re-derive every worked example in report chapter 8 (and 6.x) so the scoring code is verified to match it."""
import math

import pytest

from hdu import evaluate as ev
from hdu.ingest import normalize_bbox
from hdu.normalize import jaccard
from hdu.viterbi import viterbi


def test_report_entity_table_and_micro_macro():              # section 8.1
    counts = {"SYMPTOM": (7, 2, 1), "PROBLEM": (4, 1, 2), "MEDICATION": (4, 0, 1), "TEST": (3, 1, 0),
              "TREATMENT": (1, 1, 1), "PROCEDURE": (2, 0, 1)}
    f1 = {k: ev.strict_prf(*v)[2] for k, v in counts.items()}
    assert f1["SYMPTOM"] == pytest.approx(0.8235, abs=1e-4)
    assert f1["PROBLEM"] == pytest.approx(0.7273, abs=1e-4)
    assert f1["MEDICATION"] == pytest.approx(0.8889, abs=1e-4)
    assert f1["TEST"] == pytest.approx(0.8571, abs=1e-4)
    TP, FP, FN = (sum(v[i] for v in counts.values()) for i in range(3))
    assert (TP, FP, FN) == (21, 5, 6)
    p, r, f = ev.strict_prf(TP, FP, FN)
    assert (p, r) == (pytest.approx(0.8077, abs=1e-4), pytest.approx(0.7778, abs=1e-4))
    assert f == pytest.approx(42 / 53) and f == pytest.approx(0.7925, abs=1e-4)
    assert sum(f1.values()) / 6 == pytest.approx(0.7661, abs=1e-4)


def test_report_assertion_accuracy():                          # section 8.2
    cm = [[5, 0, 1], [1, 2, 0], [1, 0, 2]]
    assert sum(cm[i][i] for i in range(3)) / 12 == pytest.approx(0.75)


def test_report_cer_wer_example():                             # section 8.3
    assert ev.cer("No fever", "No fevr") == pytest.approx(1 / 8)
    assert ev.wer("No fever", "No fevr") == pytest.approx(0.5)


def test_report_relation_example():                            # 3 exact, 1 extra, 2 missed
    p, r, f = ev.strict_prf(3, 1, 2)
    assert (p, r, f) == (pytest.approx(0.75), pytest.approx(0.6), pytest.approx(6 / 9))


def test_report_coverage_and_accepted_error_rate():            # eq. 13 / section 10.5
    total, errors, deferred_err, deferred_ok = 20, 5, 4, 2
    accepted = total - deferred_err - deferred_ok
    assert accepted == 14 and accepted / total == pytest.approx(0.70)
    assert (errors - deferred_err) / accepted == pytest.approx(1 / 14)
    assert errors / total == pytest.approx(0.25)


def test_report_jaccard_example():                              # eq. 8
    assert jaccard("acute chest pain", "chest pain") == pytest.approx(2 / 3)


def test_report_softmax_example():                              # eq. 7
    z = [2.0, 0.5, -0.5]
    assert math.exp(z[0]) / sum(math.exp(v) for v in z) == pytest.approx(0.766, abs=1e-3)


def test_report_bbox_normalisation_example():                  # eq. 1
    assert normalize_bbox((120, 240, 360, 300), 1200, 1600) == [100, 150, 300, 188]


def test_report_viterbi_worked_example():                      # section 6.5
    emis = [{"O": 0.1, "B": 1.2, "I": 0.4}, {"O": 0.0, "B": 0.5, "I": 1.4}]
    A = {("B", "I"): 0.8, ("B", "O"): 0.1, ("O", "B"): 0.2, ("O", "O"): 0.1, ("B", "B"): -0.2}
    path, score = viterbi(emis, A, ["O", "B", "I"], forbid_start=("I",))
    assert path == ["B", "I"] and score == pytest.approx(3.4)


def test_strict_boundary_mismatch_is_one_fp_and_one_fn():
    g = {"d": {"mentions": [{"start": 0, "end": 10, "entity_type": "SYMPTOM", "mention_text": "chest pain"}]}}
    p = {"d": {"mentions": [{"start": 6, "end": 10, "entity_type": "SYMPTOM", "mention_text": "pain"}]}}
    s = ev.score_entities(g, p)
    assert (s["micro"]["tp"], s["micro"]["fp"], s["micro"]["fn"]) == (0, 1, 1)
    assert ev.score_entities(g, p, relaxed=True)["micro"]["tp"] == 1


def test_macro_f1_ignores_classes_with_no_gold_support():
    g = {"d": {"mentions": [{"start": 0, "end": 3, "entity_type": "TEST", "mention_text": "ECG"}]}}
    p = {"d": {"mentions": [{"start": 0, "end": 3, "entity_type": "TEST", "mention_text": "ECG"}]}}
    assert ev.score_entities(g, p)["macro_f1"] == 1.0


def test_inverse_relation_edge_is_not_correct():
    mk = lambda h, t: {"mentions": [{"mention_id": "M1", "start": 0, "end": 3, "entity_type": "SYMPTOM"},
                                    {"mention_id": "M2", "start": 5, "end": 8, "entity_type": "TEST"}],
                       "relations": [{"type": "investigated_by", "head": h, "tail": t}]}
    s = ev.score_relations({"d": mk("M1", "M2")}, {"d": mk("M2", "M1")})
    assert s["micro"]["tp"] == 0 and s["micro"]["fp"] == 1 and s["micro"]["fn"] == 1
