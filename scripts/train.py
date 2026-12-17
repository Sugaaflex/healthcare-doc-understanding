#!/usr/bin/env python
"""Train the dictionary baseline + CRF on the TRAIN split; pick hyper-parameters on DEV; freeze to models/."""
from __future__ import annotations

import argparse
import hashlib
import json
import platform
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import sklearn
import importlib.metadata as md
import sklearn_crfsuite  # noqa: F401

from hdu import __version__
from hdu.evaluate import strict_prf
from hdu.ner import CRFNER, DictionaryNER
from hdu.preprocess import preprocess
from hdu.synth import load_gold

GRID = [(0.05, 0.05), (0.1, 0.1), (0.01, 0.1), (0.1, 0.01)]


def dev_f1(model: CRFNER, dev: list[dict]) -> float:
    tp = fp = fn = 0
    for d in dev:
        prep = preprocess(d["text"])
        pred, _ = model.predict(prep)
        gold = {(m["start"], m["end"], m["entity_type"]) for m in d["mentions"]}
        pset = set(pred)
        tp += len(gold & pset)
        fp += len(pset - gold)
        fn += len(gold - pset)
    return strict_prf(tp, fp, fn)[2]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default=str(ROOT / "data/synthetic"))
    ap.add_argument("--out", default=str(ROOT / "models"))
    ap.add_argument("--seed", type=int, default=42)
    args = ap.parse_args()

    docs = load_gold(Path(args.data) / "gold.jsonl")
    train = [d for d in docs if d["split"] == "train"]
    dev = [d for d in docs if d["split"] == "dev"]
    dict_ner = DictionaryNER.from_gold(train)  # train annotations only
    t0 = time.time()
    best = None
    log = []
    for c1, c2 in GRID:
        m = CRFNER.train(train, dict_ner, c1=c1, c2=c2, seed=args.seed)
        f1 = dev_f1(m, dev)
        log.append({"c1": c1, "c2": c2, "dev_strict_micro_f1": round(f1, 4)})
        print(f"c1={c1} c2={c2} dev strict micro-F1={f1:.4f}")
        if best is None or f1 > best[0]:
            best = (f1, m)
    model = best[1]
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    model.save(out / "crf.pkl")
    (out / "dictionary.json").write_text(json.dumps(dict_ner.to_json(), indent=1))
    manifest = json.loads((Path(args.data) / "split_manifest.json").read_text())
    run = {
        "software_version": __version__, "python": platform.python_version(), "platform": platform.platform(),
        "sklearn": sklearn.__version__, "sklearn_crfsuite": md.version('sklearn-crfsuite'),
        "seed": args.seed, "split_manifest_hash": manifest["split_hash_sha256"],
        "model_sha256": hashlib.sha256((out / "crf.pkl").read_bytes()).hexdigest(),
        "chosen_hyperparameters": model.config, "dev_grid": log,
        "n_train_docs": len(train), "n_dev_docs": len(dev), "dictionary_terms": len(dict_ner.lexicon),
        "training_wall_seconds": round(time.time() - t0, 1),
    }
    (out / "run_manifest.json").write_text(json.dumps(run, indent=2))
    print("saved", out, "| chosen", model.config)


if __name__ == "__main__":
    main()
