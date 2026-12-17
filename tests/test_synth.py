import hashlib
import json
from collections import Counter

from hdu.synth import generate_corpus, novel_terms, VOCAB


def test_corpus_shape_and_splits(gold_docs):
    assert len(gold_docs) == 120
    assert Counter(d["split"] for d in gold_docs) == {"train": 80, "dev": 20, "test": 20}
    assert Counter(d["genre"] for d in gold_docs) == {g: 30 for g in ("progress", "discharge", "laboratory", "referral")}


def test_families_never_straddle_splits(gold_docs):
    seen = {}
    for d in gold_docs:
        seen.setdefault((d["genre"], d["family"]), set()).add(d["split"])
    assert all(len(v) == 1 for v in seen.values())
    assert len(seen) == 24                       # 4 genres x 6 families, 5 variants each
    assert Counter(d["family"] for d in gold_docs)[0] == 20


def test_gold_offsets_match_text(gold_docs):
    for d in gold_docs:
        for m in d["mentions"]:
            assert d["text"][m["start"]:m["end"]] == m["mention_text"]
        for r in d["references"]:
            assert d["text"][r["start"]:r["end"]] == r["text"]


def test_gold_relations_reference_existing_endpoints(gold_docs):
    for d in gold_docs:
        ids = {m["mention_id"] for m in d["mentions"]} | {r["reference_id"] for r in d["references"]}
        assert all(r["head"] in ids and r["tail"] in ids for r in d["relations"])


def test_every_split_covers_every_class_and_relation_type(gold_docs):
    for split in ("train", "dev", "test"):
        docs = [d for d in gold_docs if d["split"] == split]
        assert {m["entity_type"] for d in docs for m in d["mentions"]} == set(VOCAB)
        assert {r["type"] for d in docs for r in d["relations"]} == {"treated_by", "investigated_by", "reveals",
                                                                     "corefers_to"}


def test_novel_terms_never_in_train(gold_docs):
    novel = {t.lower() for k in VOCAB for t in novel_terms(k)}
    train_terms = {m["mention_text"].lower() for d in gold_docs if d["split"] == "train" for m in d["mentions"]}
    assert not (novel & train_terms)


def test_generation_is_deterministic():
    a = hashlib.sha256(json.dumps(generate_corpus(42), sort_keys=True).encode()).hexdigest()
    b = hashlib.sha256(json.dumps(generate_corpus(42), sort_keys=True).encode()).hexdigest()
    assert a == b


def test_committed_manifest_hash_matches(gold_docs):
    from pathlib import Path
    man = json.loads((Path(__file__).resolve().parent.parent / "data/synthetic/split_manifest.json").read_text())
    payload = json.dumps({s: [d["document_id"] for d in gold_docs if d["split"] == s]
                          for s in ("train", "dev", "test")}, sort_keys=True).encode()
    assert hashlib.sha256(payload).hexdigest() == man["split_hash_sha256"]
