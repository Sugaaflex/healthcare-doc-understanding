"""Evaluation metrics (report chapter 8): strict / relaxed span P-R-F1, context accuracy, complete-fact
correctness, directed-relation F1, CER / WER, coverage vs accepted-error-rate, error taxonomy.

All scorers take GOLD documents (from the generator) and PREDICTED documents (pipeline output) and match
by exact document id. Reference labels are never derived from the system under test.
"""
from __future__ import annotations

import random
from collections import Counter, defaultdict

from .schema import ASSERTIONS, ENTITY_TYPES

ATTRS = ("assertion", "temporality", "experiencer")


# ----------------------------------------------------------------------------- basic metrics -------
def strict_prf(tp: int, fp: int, fn: int) -> tuple[float, float, float]:
    """Eq. (9)/(10). Zero denominators give 0.0 here; callers that need 'n/a' handle it themselves."""
    p = tp / (tp + fp) if tp + fp else 0.0
    r = tp / (tp + fn) if tp + fn else 0.0
    f = 2 * tp / (2 * tp + fp + fn) if 2 * tp + fp + fn else 0.0
    return p, r, f


def levenshtein(a, b) -> int:
    """Edit distance between two sequences (characters or words): S + D + I."""
    if len(a) < len(b):
        a, b = b, a
    prev = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        cur = [i]
        for j, y in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (x != y)))
        prev = cur
    return prev[-1]


def cer(ref: str, hyp: str) -> float:
    """Eq. (12) character error rate: (S + D + I) / N_characters of the reference."""
    return levenshtein(ref, hyp) / len(ref) if ref else 0.0


def wer(ref: str, hyp: str) -> float:
    rw, hw = ref.split(), hyp.split()
    return levenshtein(rw, hw) / len(rw) if rw else 0.0


def squash(s: str) -> str:
    return " ".join(s.split())


# ----------------------------------------------------------------------------- entities ------------
def _g(doc, m):
    return (m["start"], m["end"], m["entity_type"])


def match_strict(gold: list[dict], pred: list[dict]):
    """Return (pairs, fp_list, fn_list) of mention dicts matched on exact start/end/class."""
    pidx: dict[tuple, dict] = {}
    for p in pred:
        pidx.setdefault(_g(None, p), p)
    pairs, fn = [], []
    used = set()
    for g in gold:
        k = _g(None, g)
        if k in pidx and k not in used:
            pairs.append((g, pidx[k]))
            used.add(k)
        else:
            fn.append(g)
    fp = [p for p in pred if _g(None, p) not in used]
    return pairs, fp, fn


def match_relaxed(gold: list[dict], pred: list[dict]):
    """Same class + >=1 overlapping character; greedy by overlap size, one-to-one."""
    cands = []
    for gi, g in enumerate(gold):
        for pi, p in enumerate(pred):
            if g["entity_type"] == p["entity_type"]:
                ov = min(g["end"], p["end"]) - max(g["start"], p["start"])
                if ov > 0:
                    cands.append((ov, gi, pi))
    cands.sort(reverse=True)
    ug, up, pairs = set(), set(), []
    for ov, gi, pi in cands:
        if gi in ug or pi in up:
            continue
        ug.add(gi)
        up.add(pi)
        pairs.append((gold[gi], pred[pi]))
    fn = [g for i, g in enumerate(gold) if i not in ug]
    fp = [p for i, p in enumerate(pred) if i not in up]
    return pairs, fp, fn


def score_entities(gold_docs: dict[str, dict], pred_docs: dict[str, dict], relaxed: bool = False) -> dict:
    per = {c: Counter() for c in ENTITY_TYPES}
    matcher = match_relaxed if relaxed else match_strict
    for did, g in gold_docs.items():
        pm = pred_docs[did]["mentions"]
        pairs, fp, fn = matcher(g["mentions"], pm)
        for a, _ in pairs:
            per[a["entity_type"]]["tp"] += 1
        for p in fp:
            per[p["entity_type"]]["fp"] += 1
        for a in fn:
            per[a["entity_type"]]["fn"] += 1
    return _finish_prf(per)


def _finish_prf(per: dict[str, Counter]) -> dict:
    rows = {}
    TP = FP = FN = 0
    for c, cnt in per.items():
        p, r, f = strict_prf(cnt["tp"], cnt["fp"], cnt["fn"])
        rows[c] = {"tp": cnt["tp"], "fp": cnt["fp"], "fn": cnt["fn"], "precision": p, "recall": r, "f1": f,
                   "support": cnt["tp"] + cnt["fn"]}
        TP += cnt["tp"]
        FP += cnt["fp"]
        FN += cnt["fn"]
    p, r, f = strict_prf(TP, FP, FN)
    supported = [v["f1"] for v in rows.values() if v["support"] > 0]  # macro over classes present in gold
    macro = sum(supported) / len(supported) if supported else 0.0
    return {"per_class": rows, "micro": {"tp": TP, "fp": FP, "fn": FN, "precision": p, "recall": r, "f1": f},
            "macro_f1": macro}


def bootstrap_micro_f1(gold_docs, pred_docs, n: int = 1000, seed: int = 0) -> tuple[float, float]:
    """Document-level bootstrap (resample whole documents, not correlated tokens)."""
    ids = list(gold_docs)
    stats = {}
    for did in ids:
        pairs, fp, fn = match_strict(gold_docs[did]["mentions"], pred_docs[did]["mentions"])
        stats[did] = (len(pairs), len(fp), len(fn))
    rng = random.Random(seed)
    vals = []
    for _ in range(n):
        tp = fp = fn = 0
        for did in (rng.choice(ids) for _ in ids):
            a, b, c = stats[did]
            tp, fp, fn = tp + a, fp + b, fn + c
        vals.append(strict_prf(tp, fp, fn)[2])
    vals.sort()
    return vals[int(0.025 * n)], vals[int(0.975 * n) - 1]


# ----------------------------------------------------------------------------- context / facts ------
def score_context(gold_docs, pred_docs) -> dict:
    """Context accuracy over strictly matched mentions; assertion confusion matrix; fact correctness."""
    acc = Counter()
    n_matched = 0
    n_fact_ok = 0
    conf = {a: Counter() for a in ASSERTIONS}
    false_aff = 0
    n_gold = n_pred = 0
    for did, g in gold_docs.items():
        pm = pred_docs[did]["mentions"]
        n_gold += len(g["mentions"])
        n_pred += len(pm)
        pairs, _, _ = match_strict(g["mentions"], pm)
        for a, b in pairs:
            n_matched += 1
            ok_all = True
            for attr in ATTRS:
                if a[attr] == b[attr]:
                    acc[attr] += 1
                else:
                    ok_all = False
            conf[a["assertion"]][b["assertion"]] += 1
            if a["assertion"] == "absent" and b["assertion"] == "present":
                false_aff += 1
            if ok_all:
                n_fact_ok += 1
    res = {"matched_mentions": n_matched,
           "accuracy": {k: (acc[k] / n_matched if n_matched else None) for k in ATTRS},
           "assertion_confusion": {a: dict(c) for a, c in conf.items() if c},
           "absent_to_present_errors": false_aff,
           "joint_context_accuracy": (n_fact_ok / n_matched if n_matched else None),
           "conditional_fact_correctness": (n_fact_ok / n_matched if n_matched else None),
           "end_to_end_fact_recall": n_fact_ok / n_gold if n_gold else None,
           "end_to_end_fact_precision": n_fact_ok / n_pred if n_pred else None,
           "facts_correct": n_fact_ok, "gold_facts": n_gold, "predicted_facts": n_pred}
    return res


# ----------------------------------------------------------------------------- relations -----------
def _rel_keys(doc: dict, gold: bool) -> set[tuple]:
    idmap: dict[str, tuple] = {}
    for m in doc["mentions"]:
        idmap[m["mention_id"]] = ("M", m["start"], m["end"], m["entity_type"])
    for r in doc.get("references", []):
        idmap[r["reference_id"]] = ("R", r["start"], r["end"], "REFERENCE")
    out = set()
    for rel in doc["relations"]:
        if rel["head"] in idmap and rel["tail"] in idmap:
            out.add((idmap[rel["head"]], rel["type"], idmap[rel["tail"]]))
    return out


def score_relations(gold_docs, pred_docs) -> dict:
    """Endpoint identity + relation type + direction must all match (inverse edge is wrong)."""
    per: dict[str, Counter] = defaultdict(Counter)
    for did, g in gold_docs.items():
        gk, pk = _rel_keys(g, True), _rel_keys(pred_docs[did], False)
        for k in gk & pk:
            per[k[1]]["tp"] += 1
        for k in pk - gk:
            per[k[1]]["fp"] += 1
        for k in gk - pk:
            per[k[1]]["fn"] += 1
    rows, TP, FP, FN = {}, 0, 0, 0
    for t, c in per.items():
        p, r, f = strict_prf(c["tp"], c["fp"], c["fn"])
        rows[t] = {**dict(c), "precision": p, "recall": r, "f1": f}
        TP, FP, FN = TP + c["tp"], FP + c["fp"], FN + c["fn"]
    p, r, f = strict_prf(TP, FP, FN)
    return {"per_type": rows, "micro": {"tp": TP, "fp": FP, "fn": FN, "precision": p, "recall": r, "f1": f}}


def score_coref_flags(gold_docs, pred_docs) -> dict:
    """Ambiguous references in gold (antecedent None) should be flagged / left unresolved."""
    n_amb = ok_amb = 0
    for did, g in gold_docs.items():
        pflags = {(r["start"], r["end"]): r for r in pred_docs[did].get("references", [])}
        for r in g.get("references", []):
            if r["antecedent"] is None:
                n_amb += 1
                pr = pflags.get((r["start"], r["end"]))
                if pr is not None and not pr["resolved"]:
                    ok_amb += 1
    return {"ambiguous_references_gold": n_amb, "abstained_correctly": ok_amb}


# ----------------------------------------------------------------------------- review / coverage ----
def score_review(gold_docs, pred_docs) -> dict:
    """Eq. (13): coverage = unflagged / all; accepted error rate = incorrect unflagged / unflagged."""
    total = unflagged = bad_unflagged = bad_all = 0
    for did, g in gold_docs.items():
        gidx = {(m["start"], m["end"], m["entity_type"]): m for m in g["mentions"]}
        for p in pred_docs[did]["mentions"]:
            total += 1
            gm = gidx.get((p["start"], p["end"], p["entity_type"]))
            correct = gm is not None and all(gm[a] == p[a] for a in ATTRS)
            if not correct:
                bad_all += 1
            if not p.get("review_flags"):
                unflagged += 1
                if not correct:
                    bad_unflagged += 1
    return {"predicted_mentions": total, "unflagged": unflagged,
            "coverage": unflagged / total if total else None,
            "error_rate_before_review_filter": bad_all / total if total else None,
            "accepted_error_rate": bad_unflagged / unflagged if unflagged else None,
            "errors_routed_to_review": bad_all - bad_unflagged, "errors_total": bad_all}


# ----------------------------------------------------------------------------- error taxonomy ------
def error_rows(gold_docs, pred_docs, mode: str) -> list[dict]:
    rows = []
    for did, g in gold_docs.items():
        text = g["text"]
        pm = pred_docs[did]["mentions"]
        pairs, fp, fn = match_strict(g["mentions"], pm)
        for a, b in pairs:
            for attr in ATTRS:
                if a[attr] != b[attr]:
                    rows.append({"system": mode, "document_id": did, "category": attr,
                                 "gold": f"{a['mention_text']}:{a[attr]}", "pred": f"{b['mention_text']}:{b[attr]}",
                                 "sentence": b.get("evidence", {}).get("sentence", "")})
        rpairs, _, _ = match_relaxed(fn, fp)
        boundary_g = {id(a) for a, _ in rpairs}
        boundary_p = {id(b) for _, b in rpairs}
        for a, b in rpairs:
            rows.append({"system": mode, "document_id": did, "category": "boundary",
                         "gold": a["mention_text"], "pred": b["mention_text"], "sentence": ""})
        gby = {(m["start"], m["end"]): m for m in g["mentions"]}
        for b in fp:
            if id(b) in boundary_p:
                continue
            gm = gby.get((b["start"], b["end"]))
            if gm is not None:
                rows.append({"system": mode, "document_id": did, "category": "class_confusion",
                             "gold": f"{gm['mention_text']}:{gm['entity_type']}",
                             "pred": f"{b['mention_text']}:{b['entity_type']}", "sentence": ""})
            else:
                rows.append({"system": mode, "document_id": did, "category": "spurious",
                             "gold": "", "pred": f"{b['mention_text']}:{b['entity_type']}", "sentence": ""})
        pby = {(m["start"], m["end"]) for m in pm}
        for a in fn:
            if id(a) in boundary_g or (a["start"], a["end"]) in pby:
                continue
            rows.append({"system": mode, "document_id": did, "category": "missed",
                         "gold": f"{a['mention_text']}:{a['entity_type']}", "pred": "", "sentence": ""})
        _ = text
    return rows


# ----------------------------------------------------------------------------- text-level (OCR) -----
def score_text_level(gold_docs: dict[str, dict], pred_docs: dict[str, dict]) -> dict:
    """Offset-independent scoring for OCR'd text: multiset match on (lower mention text, class)."""
    per = {c: Counter() for c in ENTITY_TYPES}
    for did, g in gold_docs.items():
        gc = Counter((m["mention_text"].lower(), m["entity_type"]) for m in g["mentions"])
        pc = Counter((m["mention_text"].lower(), m["entity_type"]) for m in pred_docs[did]["mentions"])
        for k in set(gc) | set(pc):
            tp = min(gc[k], pc[k])
            per[k[1]]["tp"] += tp
            per[k[1]]["fp"] += pc[k] - tp
            per[k[1]]["fn"] += gc[k] - tp
    return _finish_prf(per)
