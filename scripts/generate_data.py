#!/usr/bin/env python
"""Regenerate the 120-document synthetic corpus, gold labels and frozen split manifest."""
import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from hdu.synth import write_corpus

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(ROOT / "data/synthetic"))
    ap.add_argument("--seed", type=int, default=42)
    a = ap.parse_args()
    m = write_corpus(a.out, a.seed)
    print({k: len(v) for k, v in m["splits"].items()}, "hash", m["split_hash_sha256"][:12])
