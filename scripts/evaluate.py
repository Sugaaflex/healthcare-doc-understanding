#!/usr/bin/env python
"""Frozen-split evaluation of B0-B3 (+ oracle modes, OCR, runtime). Writes results/."""
from __future__ import annotations

import argparse
import csv
import json
import resource
import statistics
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from hdu import evaluate as ev
from hdu.ingest import ingest_bytes
from hdu.ocr import ocr_available
from hdu.pipeline import MODES, Pipeline
from hdu.scansim import image_to_png, make_image, make_pdf
from hdu.synth import load_gold


def run_system(mode: str, gold: dict[str, dict]) -> tuple[dict, list[float]]:
    pipe = Pipeline.from_models(mode)
    preds, times = {}, []
    for did, g in gold.items():
        t0 = time.perf_counter()
        preds[did] = pipe.process_text(g["text"], did)
        times.append((time.perf_counter() - t0) * 1000)
    return preds, times


def summarise(mode: str, gold, preds, times) -> dict:
    strict = ev.score_entities(gold, preds)
    relaxed = ev.score_entities(gold, preds, relaxed=True)
    lo, hi = ev.bootstrap_micro_f1(gold, preds)
    out = {
        "entities_strict": strict, "entities_relaxed": relaxed,
        "micro_f1_ci95_doc_bootstrap": [lo, hi],
        "context": ev.score_context(gold, preds),
        "review": ev.score_review(gold, preds),
        "invalid_exports": sum(1 for p in preds.values() if not p["validation"]["valid"]),
        "illegal_bio_transitions_repaired": sum(p["config"]["illegal_bio_transitions_repaired"] for p in preds.values()),
        "runtime_ms_per_doc": {"median": statistics.median(times), "p95": sorted(times)[int(0.95 * len(times)) - 1],
                               "mean": statistics.mean(times)},
    }
    if mode == "B3":
        out["relations"] = ev.score_relations(gold, preds)
        out["coref"] = ev.score_coref_flags(gold, preds)
    return out


def oracle_runs(gold) -> dict:
    """Gold mentions fed to downstream modules: isolates context / relation errors from NER errors."""
    pipe = Pipeline.from_models("B3")
    preds = {}
    for did, g in gold.items():
        spans = {"1": [(m["start"], m["end"], m["entity_type"]) for m in g["mentions"]]}
        preds[did] = pipe.process_text(g["text"], did, gold_spans=spans)
    return {"context": ev.score_context(gold, preds), "relations": ev.score_relations(gold, preds),
            "coref": ev.score_coref_flags(gold, preds), "invalid_exports": sum(
                1 for p in preds.values() if not p["validation"]["valid"])}


def ocr_runs(gold) -> dict:
    if not ocr_available():
        return {"skipped": "tesseract binary not installed"}
    pipe = Pipeline.from_models("B3")
    res = {}
    variants = {
        "digital_pdf": lambda t, i: (make_pdf(t), "x.pdf"),
        "scan_clean": lambda t, i: (image_to_png(make_image(t, "clean")), "x.png"),
        "scan_degraded": lambda t, i: (image_to_png(make_image(t, "noisy", seed=i, size=17)), "x.png"),
    }
    for name, mk in variants.items():
        cers, wers, preds = [], [], {}
        flagged = 0
        for i, (did, g) in enumerate(gold.items()):
            data, fname = mk(g["text"], i)
            pages = ingest_bytes(data, fname)
            text = "\n".join(p.text for p in pages)
            cers.append(ev.cer(ev.squash(g["text"]), ev.squash(text)))
            wers.append(ev.wer(ev.squash(g["text"]), ev.squash(text)))
            flagged += sum(1 for p in pages if not p.quality.get("ok", True))
            preds[did] = pipe.process_pages(pages, did)
        res[name] = {"CER_mean": statistics.mean(cers), "WER_mean": statistics.mean(wers),
                     "pages_flagged_low_quality": flagged, "n_docs": len(gold),
                     "text_level_entities": ev.score_text_level(gold, preds)}
    return res


def fmt(x, pct=True):
    return "n/a" if x is None else (f"{100 * x:.1f}%" if pct else f"{x:.3f}")


def write_markdown(r: dict, path: Path) -> None:
    L = [f"# Evaluation results ({r['split']} split, {r['n_docs']} documents)\n",
         "> Synthetic, project-authored reference labels. These numbers describe behaviour on *fictional* "
         "template-held-out documents only — **not** clinical performance.\n",
         "## Entity extraction (strict span + class)\n",
         "| System | Micro P | Micro R | Micro F1 | 95% CI (doc bootstrap) | Macro F1 | Relaxed F1 | Illegal BIO repaired |",
         "|---|---|---|---|---|---|---|---|"]
    for m in MODES:
        s = r["systems"][m]
        L.append(f"| {m} | {fmt(s['entities_strict']['micro']['precision'])} | {fmt(s['entities_strict']['micro']['recall'])} | "
                 f"{fmt(s['entities_strict']['micro']['f1'])} | {fmt(s['micro_f1_ci95_doc_bootstrap'][0])}–"
                 f"{fmt(s['micro_f1_ci95_doc_bootstrap'][1])} | {fmt(s['entities_strict']['macro_f1'])} | "
                 f"{fmt(s['entities_relaxed']['micro']['f1'])} | {s['illegal_bio_transitions_repaired']} |")
    L += ["", "## Per-class strict F1\n", "| System | " + " | ".join(r["classes"]) + " |",
          "|---|" + "---|" * len(r["classes"])]
    for m in MODES:
        pc = r["systems"][m]["entities_strict"]["per_class"]
        L.append(f"| {m} | " + " | ".join(f"{fmt(pc[c]['f1'])} (n={pc[c]['support']})" for c in r["classes"]) + " |")
    L += ["", "## Context and complete facts (over strictly matched mentions)\n",
          "| System | Assertion | Temporality | Experiencer | Joint | Absent→present errors | End-to-end fact recall |",
          "|---|---|---|---|---|---|---|"]
    for m in MODES:
        c = r["systems"][m]["context"]
        L.append(f"| {m} | {fmt(c['accuracy']['assertion'])} | {fmt(c['accuracy']['temporality'])} | "
                 f"{fmt(c['accuracy']['experiencer'])} | {fmt(c['joint_context_accuracy'])} | "
                 f"{c['absent_to_present_errors']} | {fmt(c['end_to_end_fact_recall'])} |")
    o = r["oracle"]
    L += ["", "## Oracle mode (gold mentions → downstream modules)\n",
          f"- Context joint accuracy: **{fmt(o['context']['joint_context_accuracy'])}** over "
          f"{o['context']['matched_mentions']} mentions "
          f"(assertion {fmt(o['context']['accuracy']['assertion'])}, temporality {fmt(o['context']['accuracy']['temporality'])}, "
          f"experiencer {fmt(o['context']['accuracy']['experiencer'])})",
          f"- Relations micro P/R/F1: {fmt(o['relations']['micro']['precision'])} / {fmt(o['relations']['micro']['recall'])} / "
          f"**{fmt(o['relations']['micro']['f1'])}** (TP {o['relations']['micro']['tp']}, FP {o['relations']['micro']['fp']}, "
          f"FN {o['relations']['micro']['fn']})",
          f"- Ambiguous references abstained correctly: {o['coref']['abstained_correctly']}/{o['coref']['ambiguous_references_gold']}"]
    b3 = r["systems"]["B3"]
    L += ["", "## B3 end-to-end relations\n", "| Relation | TP | FP | FN | P | R | F1 |", "|---|---|---|---|---|---|---|"]
    for t, v in b3["relations"]["per_type"].items():
        L.append(f"| {t} | {v.get('tp', 0)} | {v.get('fp', 0)} | {v.get('fn', 0)} | {fmt(v['precision'])} | {fmt(v['recall'])} | {fmt(v['f1'])} |")
    mm = b3["relations"]["micro"]
    L.append(f"| **micro** | {mm['tp']} | {mm['fp']} | {mm['fn']} | {fmt(mm['precision'])} | {fmt(mm['recall'])} | {fmt(mm['f1'])} |")
    rv = b3["review"]
    L += ["", "## Review workload (B3, eq. 13)\n",
          f"- Predicted mentions: {rv['predicted_mentions']}; unflagged (coverage): **{fmt(rv['coverage'])}**",
          f"- Error rate before review filter: {fmt(rv['error_rate_before_review_filter'])}; "
          f"accepted-candidate error rate: **{fmt(rv['accepted_error_rate'])}**; "
          f"errors routed to review: {rv['errors_routed_to_review']}/{rv['errors_total']}",
          f"- Invalid exports (schema/offset/endpoint invariants): **{b3['invalid_exports']}**"]
    L += ["", "## OCR / scan robustness (B3 on rendered test documents)\n"]
    if "skipped" in r["ocr"]:
        L.append(f"Skipped: {r['ocr']['skipped']}")
    else:
        L += ["| Input | CER | WER | Low-quality pages | Entity F1 (text-level) |", "|---|---|---|---|---|"]
        for k, v in r["ocr"].items():
            L.append(f"| {k} | {fmt(v['CER_mean'])} | {fmt(v['WER_mean'])} | {v['pages_flagged_low_quality']}/{v['n_docs']} | "
                     f"{fmt(v['text_level_entities']['micro']['f1'])} |")
    rt = r["runtime"]
    L += ["", "## Runtime and environment\n",
          "| System | median ms/doc | p95 ms/doc |", "|---|---|---|"]
    for m in MODES:
        t = r["systems"][m]["runtime_ms_per_doc"]
        L.append(f"| {m} | {t['median']:.1f} | {t['p95']:.1f} |")
    L.append(f"\nPeak RSS: {rt['peak_rss_mb']:.0f} MB. {rt['platform']}, Python {rt['python']}.")
    L.append("\n## Error taxonomy (B3)\n")
    L += ["| Category | Count |", "|---|---|"] + [f"| {k} | {v} |" for k, v in sorted(r["error_counts_B3"].items())]
    path.write_text("\n".join(L) + "\n", encoding="utf-8")


def make_charts(r: dict, out: Path) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    colors = {"B0": "#9aa5b1", "B1": "#5b8db8", "B2": "#2f6f9f", "B3": "#123a5c"}
    classes = r["classes"]
    fig, ax = plt.subplots(figsize=(8, 3.6))
    w = 0.2
    for i, m in enumerate(MODES):
        vals = [100 * r["systems"][m]["entities_strict"]["per_class"][c]["f1"] for c in classes]
        ax.bar([x + (i - 1.5) * w for x in range(len(classes))], vals, w, label=m, color=colors[m])
    ax.set_xticks(range(len(classes)))
    ax.set_xticklabels(classes, fontsize=8)
    ax.set_ylabel("Strict F1 (%)")
    ax.set_ylim(0, 105)
    ax.legend(ncol=4, fontsize=8, frameon=False, loc="lower center")
    ax.spines[["top", "right"]].set_visible(False)
    ax.set_title("Per-class strict F1 on held-out synthetic templates", fontsize=10)
    fig.tight_layout()
    fig.savefig(out / "f1_by_class.png", dpi=200)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(6, 3.4))
    labels = ["Entity F1\n(strict)", "Context acc.\n(matched)", "End-to-end\nfact recall"]
    for i, m in enumerate(MODES):
        s = r["systems"][m]
        vals = [100 * s["entities_strict"]["micro"]["f1"], 100 * (s["context"]["joint_context_accuracy"] or 0),
                100 * (s["context"]["end_to_end_fact_recall"] or 0)]
        ax.bar([x + (i - 1.5) * w for x in range(3)], vals, w, label=m, color=colors[m])
    ax.set_xticks(range(3))
    ax.set_xticklabels(labels, fontsize=8)
    ax.set_ylim(0, 105)
    ax.set_ylabel("%")
    ax.legend(ncol=4, fontsize=8, frameon=False, loc="lower center")
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(out / "system_comparison.png", dpi=200)
    plt.close(fig)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", default="test", choices=["dev", "test"])
    ap.add_argument("--data", default=str(ROOT / "data/synthetic"))
    ap.add_argument("--out", default=str(ROOT / "results"))
    ap.add_argument("--no-ocr", action="store_true")
    args = ap.parse_args()

    docs = load_gold(Path(args.data) / "gold.jsonl")
    gold = {d["document_id"]: d for d in docs if d["split"] == args.split}
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    result: dict = {"split": args.split, "n_docs": len(gold), "classes": ["SYMPTOM", "PROBLEM", "MEDICATION", "TEST", "TREATMENT", "PROCEDURE"],
                    "systems": {}}
    all_errors = []
    for mode in MODES:
        preds, times = run_system(mode, gold)
        result["systems"][mode] = summarise(mode, gold, preds, times)
        all_errors += ev.error_rows(gold, preds, mode)
        m = result["systems"][mode]["entities_strict"]["micro"]
        print(f"{mode}: strict micro-F1 {m['f1']:.4f}  (TP {m['tp']} FP {m['fp']} FN {m['fn']})")
    result["oracle"] = oracle_runs(gold)
    result["ocr"] = {"skipped": "disabled (--no-ocr)"} if args.no_ocr else ocr_runs(gold)
    import platform
    result["runtime"] = {"peak_rss_mb": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024,
                         "platform": platform.platform(), "python": platform.python_version()}
    from collections import Counter
    result["error_counts_B3"] = dict(Counter(e["category"] for e in all_errors if e["system"] == "B3"))
    (out / "metrics.json").write_text(json.dumps(result, indent=2))
    with open(out / "errors.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=["system", "document_id", "category", "gold", "pred", "sentence"])
        w.writeheader()
        w.writerows(all_errors)
    write_markdown(result, out / "summary.md")
    make_charts(result, out)
    print("wrote", out)


if __name__ == "__main__":
    main()
