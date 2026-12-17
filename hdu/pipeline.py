"""End-to-end pipeline and the four system variants from the experimental protocol (section 7.7).

  B0  exact dictionary NER                    + default context
  B1  CRF NER                                 + default context
  B2  CRF NER + scoped context rules
  B3  B2 + relations / restricted coreference + terminology linking + validation + review flags
"""
from __future__ import annotations

import json
from pathlib import Path

from . import SCHEMA_VERSION, __version__
from .context import assign_context
from .ingest import PageText, ingest_bytes, ingest_text, normalize_bbox
from .ner import CRFNER, DictionaryNER
from .normalize import TERMINOLOGY_VERSION, link
from .preprocess import preprocess
from .relations import extract_relations
from .schema import validate_document

MODES = ("B0", "B1", "B2", "B3")
DEFAULT_CONTEXT = {"assertion": "present", "temporality": "current", "experiencer": "patient"}
ROOT = Path(__file__).resolve().parent.parent
MODEL_DIR = ROOT / "models"


def _bbox_for(page: PageText, start: int, end: int):
    boxes = [w.bbox for w in page.words if w.end > start and w.start < end]
    if not boxes or not page.width or not page.height:
        return None, None
    x0 = min(b[0] for b in boxes)
    y0 = min(b[1] for b in boxes)
    x1 = max(b[2] for b in boxes)
    y1 = max(b[3] for b in boxes)
    box = [round(x0, 1), round(y0, 1), round(x1, 1), round(y1, 1)]
    return box, normalize_bbox(box, page.width, page.height)


class Pipeline:
    def __init__(self, mode: str = "B3", crf: CRFNER | None = None, dictionary: DictionaryNER | None = None):
        if mode not in MODES:
            raise ValueError(f"mode must be one of {MODES}")
        self.mode = mode
        self.crf = crf
        self.dictionary = dictionary or (crf.dict_ner if crf else None)
        if mode == "B0" and self.dictionary is None:
            raise ValueError("B0 requires a dictionary")
        if mode != "B0" and self.crf is None:
            raise ValueError(f"{mode} requires a trained CRF model")

    @classmethod
    def from_models(cls, mode: str = "B3", model_dir: str | Path = MODEL_DIR) -> "Pipeline":
        crf = CRFNER.load(Path(model_dir) / "crf.pkl")
        return cls(mode, crf=crf, dictionary=crf.dict_ner)

    # ------------------------------------------------------------------ public API
    def process_text(self, text: str, document_id: str = "DOC", gold_spans=None) -> dict:
        return self.process_pages(ingest_text(text), document_id, gold_spans=gold_spans)

    def process_bytes(self, data: bytes, filename: str, document_id: str | None = None) -> dict:
        return self.process_pages(ingest_bytes(data, filename), document_id or Path(filename).stem)

    def process_pages(self, pages: list[PageText], document_id: str, gold_spans=None) -> dict:
        """gold_spans: optional {page_id: [(start,end,type)]} -> oracle mode (skips NER)."""
        mentions: list[dict] = []
        references: list[dict] = []
        relations: list[dict] = []
        doc_flags: list[dict] = []
        illegal = 0
        for page in pages:
            prep = preprocess(page.text)
            if gold_spans is not None:
                spans = list(gold_spans.get(page.page_id, []))
            elif self.mode == "B0":
                spans, ill = self.dictionary.predict(prep)
                illegal += ill
            else:
                spans, ill = self.crf.predict(prep)
                illegal += ill
            spans = sorted(set(spans))
            page_mentions = []
            for s, e, c in spans:
                page_mentions.append({"mention_id": f"M{len(mentions) + len(page_mentions) + 1}",
                                      "start": s, "end": e, "entity_type": c})
            ctx = assign_context(prep, page_mentions) if self.mode in ("B2", "B3") else {}

            for pm in page_mentions:
                c = ctx.get(pm["mention_id"], {"cues": [], "flags": [], **DEFAULT_CONTEXT})
                sent = prep.sentence_of(pm["start"])
                bbox, bbox_n = _bbox_for(page, pm["start"], pm["end"])
                flags = list(c["flags"])
                concept_id, cands = None, []
                if self.mode == "B3":
                    lk = link(page.text[pm["start"]:pm["end"]], pm["entity_type"])
                    concept_id, cands = lk["concept_id"], lk["candidates"]
                    flags += lk["flags"]
                    if not page.quality.get("ok", True):
                        flags.append("low_quality_page")
                mentions.append({
                    "document_id": document_id, "page_id": page.page_id, "mention_id": pm["mention_id"],
                    "mention_text": page.text[pm["start"]:pm["end"]], "start": pm["start"], "end": pm["end"],
                    "entity_type": pm["entity_type"], "assertion": c["assertion"],
                    "temporality": c["temporality"], "experiencer": c["experiencer"],
                    "concept_id": concept_id,
                    "terminology_version": TERMINOLOGY_VERSION if concept_id else None,
                    "evidence": {
                        "page_id": page.page_id, "start": pm["start"], "end": pm["end"],
                        "sentence": page.text[sent.start:sent.end] if sent else "",
                        "section": sent.section if sent else None, "cues": c["cues"],
                        "bbox": bbox, "bbox_norm": bbox_n,
                    },
                    "review_status": "pending", "review_flags": sorted(set(flags)),
                    **({"concept_candidates": cands} if cands else {}),
                })
            if self.mode == "B3":
                rels, refs, fl = extract_relations(prep, page_mentions, page.page_id)
                # globally unique ids across pages
                rmap = {r["reference_id"]: f"REF{len(references) + i + 1}" for i, r in enumerate(refs)}
                for r in refs:
                    r["reference_id"] = rmap[r["reference_id"]]
                for rel in rels:
                    rel["head"] = rmap.get(rel["head"], rel["head"])
                    rel["tail"] = rmap.get(rel["tail"], rel["tail"])
                    rel["relation_id"] = f"L{len(relations) + 1}"
                    relations.append(rel)
                for f in fl:
                    f["target"] = rmap.get(f["target"], f["target"])
                doc_flags += fl
                references += refs
                if not page.quality.get("ok", True):
                    doc_flags.append({"type": "low_quality_page", "target": page.page_id,
                                      "detail": page.quality.get("reason", "")})
        doc = {
            "schema_version": SCHEMA_VERSION, "document_id": document_id,
            "config": {"mode": self.mode, "software_version": __version__,
                       "ner": "dictionary" if self.mode == "B0" else "crf",
                       "oracle_mentions": gold_spans is not None,
                       "crf": (self.crf.config if self.crf and self.mode != "B0" else None),
                       "terminology_version": TERMINOLOGY_VERSION if self.mode == "B3" else None,
                       "illegal_bio_transitions_repaired": illegal},
            "pages": [{"page_id": p.page_id, "text": p.text, "width": p.width, "height": p.height,
                       "source": p.source, "quality": p.quality} for p in pages],
            "mentions": mentions, "references": references, "relations": relations,
            "review_flags": doc_flags,
        }
        problems = validate_document(doc)
        doc["validation"] = {"valid": not problems, "problems": problems}
        return doc


def to_flat_rows(doc: dict) -> list[dict]:
    """Flat CSV-friendly rows (one per mention)."""
    rel_by_head: dict[str, list[str]] = {}
    for r in doc["relations"]:
        rel_by_head.setdefault(r["head"], []).append(f"{r['type']}->{r['tail']}")
    rows = []
    for m in doc["mentions"]:
        rows.append({
            "document_id": m["document_id"], "page_id": m["page_id"], "mention_id": m["mention_id"],
            "mention_text": m["mention_text"], "start": m["start"], "end": m["end"],
            "entity_type": m["entity_type"], "assertion": m["assertion"], "temporality": m["temporality"],
            "experiencer": m["experiencer"], "concept_id": m["concept_id"] or "",
            "relations": ";".join(rel_by_head.get(m["mention_id"], [])),
            "review_status": m["review_status"], "review_flags": ";".join(m.get("review_flags", [])),
            "sentence": m["evidence"].get("sentence", ""),
        })
    return rows


def dump_json(doc: dict, path: str | Path) -> None:
    Path(path).write_text(json.dumps(doc, indent=2, ensure_ascii=False), encoding="utf-8")
