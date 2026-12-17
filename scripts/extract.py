#!/usr/bin/env python
"""CLI: extract structured candidate facts from a TXT / PDF / image file.

  python scripts/extract.py note.txt --mode B3 --json out.json --csv out.csv
"""
from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from hdu.ingest import IngestError
from hdu.pipeline import MODES, Pipeline, dump_json, to_flat_rows


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("file")
    ap.add_argument("--mode", default="B3", choices=MODES)
    ap.add_argument("--json", help="write full structured record here")
    ap.add_argument("--csv", help="write flat mention rows here")
    args = ap.parse_args()
    try:
        doc = Pipeline.from_models(args.mode).process_bytes(Path(args.file).read_bytes(), Path(args.file).name)
    except IngestError as exc:
        print(f"ingest failed: {exc}", file=sys.stderr)
        return 2
    for m in doc["mentions"]:
        flags = f"  [review: {', '.join(m['review_flags'])}]" if m["review_flags"] else ""
        print(f"{m['mention_id']:>4} {m['entity_type']:<10} {m['mention_text']!r:<24} "
              f"{m['assertion']}/{m['temporality']}/{m['experiencer']}{flags}")
    for r in doc["relations"]:
        print(f"{r['relation_id']:>4} {r['type']}({r['head']} -> {r['tail']})")
    for f in doc["review_flags"]:
        print(f"FLAG {f['type']} {f['target']}: {f['detail']}")
    if args.json:
        dump_json(doc, args.json)
    if args.csv:
        rows = to_flat_rows(doc)
        with open(args.csv, "w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=list(rows[0]) if rows else ["document_id"])
            w.writeheader()
            w.writerows(rows)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
