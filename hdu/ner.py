"""Entity recognition: exact-dictionary baseline (B0) and linear-chain CRF over BIO tags (B1+).

BIO vocabulary has 2K+1 = 13 labels for K = 6 classes (section 6.3.1). The CRF scores whole tag
sequences (eqs. 2-5) and is decoded with Viterbi (eq. 6, done inside CRFsuite). Illegal transitions such as
O -> I-SYMPTOM are *counted* and then repaired by a documented rule (treated as B-).
"""
from __future__ import annotations

import pickle
import random
from collections import Counter
from pathlib import Path

from .preprocess import Prepared, Token
from .schema import ENTITY_TYPES

LABELS = ["O"] + [f"{p}-{c}" for c in ENTITY_TYPES for p in ("B", "I")]
assert len(LABELS) == 2 * len(ENTITY_TYPES) + 1 == 13

Span = tuple[int, int, str]  # start, end, entity_type


# ---------------------------------------------------------------- gold -> BIO ------------------
def spans_to_bio(prep: Prepared, spans: list[Span]) -> list[str]:
    """Tag tokens that lie wholly inside a gold span. Contiguous, non-overlapping spans only."""
    tags = ["O"] * len(prep.tokens)
    for s, e, c in sorted(spans):
        first = True
        for i, t in enumerate(prep.tokens):
            if t.start >= s and t.end <= e:
                tags[i] = f"{'B' if first else 'I'}-{c}"
                first = False
    return tags


def bio_to_spans(prep: Prepared, tags: list[str]) -> tuple[list[Span], int]:
    """Decode BIO to char spans. Returns (spans, n_illegal_transitions_repaired).

    Repair rule: an I-X not preceded by B-X/I-X in the same sentence starts a new span (counted illegal).
    """
    spans: list[Span] = []
    illegal = 0
    cur: list[Token] | None = None
    cur_c = ""

    def close():
        nonlocal cur
        if cur:
            spans.append((cur[0].start, cur[-1].end, cur_c))
        cur = None

    for tok, tag in zip(prep.tokens, tags):
        if tag == "O" or tok.in_heading:
            close()
            continue
        pre, c = tag.split("-", 1)
        continuing = (
            cur is not None and pre == "I" and c == cur_c and tok.sent_id == cur[-1].sent_id
        )
        if pre == "I" and not continuing:
            illegal += 1
        if continuing:
            cur.append(tok)
        else:
            close()
            cur, cur_c = [tok], c
    close()
    return spans, illegal


# ---------------------------------------------------------------- dictionary B0 ----------------
class DictionaryNER:
    """Case-insensitive longest-match over token sequences; lexicon built from TRAIN annotations only."""

    def __init__(self, lexicon: dict[tuple[str, ...], str]):
        self.lexicon = lexicon
        self.max_len = max((len(k) for k in lexicon), default=1)

    @classmethod
    def from_gold(cls, docs: list[dict]) -> "DictionaryNER":
        from .preprocess import preprocess

        votes: dict[tuple[str, ...], Counter] = {}
        for d in docs:
            prep = preprocess(d["text"])
            for m in d["mentions"]:
                toks = tuple(t.text.lower() for t in prep.tokens if t.start >= m["start"] and t.end <= m["end"])
                votes.setdefault(toks, Counter())[m["entity_type"]] += 1
        return cls({k: v.most_common(1)[0][0] for k, v in votes.items()})

    def match_tokens(self, tokens: list[Token], lexicon=None) -> list[tuple[int, int, str]]:
        """Return (first_token_idx, last_token_idx_inclusive, class) longest matches within a sentence."""
        lex = self.lexicon if lexicon is None else lexicon
        out = []
        i = 0
        n = len(tokens)
        while i < n:
            hit = None
            for L in range(min(self.max_len, n - i), 0, -1):
                seg = tokens[i:i + L]
                if any(t.in_heading for t in seg) or len({t.sent_id for t in seg}) > 1:
                    continue
                key = tuple(t.text.lower() for t in seg)
                if key in lex:
                    hit = (i, i + L - 1, lex[key])
                    break
            if hit:
                out.append(hit)
                i = hit[1] + 1
            else:
                i += 1
        return out

    def predict(self, prep: Prepared) -> tuple[list[Span], int]:
        spans = [(prep.tokens[a].start, prep.tokens[b].end, c) for a, b, c in self.match_tokens(prep.tokens)]
        return spans, 0

    def to_json(self) -> dict:
        return {" ".join(k): v for k, v in self.lexicon.items()}

    @classmethod
    def from_json(cls, d: dict) -> "DictionaryNER":
        return cls({tuple(k.split(" ")): v for k, v in d.items()})


# ---------------------------------------------------------------- CRF features ------------------
def _shape(w: str) -> str:
    out = []
    for ch in w:
        c = "X" if ch.isupper() else "x" if ch.islower() else "d" if ch.isdigit() else ch
        if not out or out[-1] != c:
            out.append(c)
    return "".join(out)


def sentence_features(tokens: list[Token], dict_ner: DictionaryNER, lexicon=None) -> list[dict]:
    """Feature families from section 6.4: token, context, section, lexicon."""
    lex = dict_ner.lexicon if lexicon is None else lexicon
    lex_tags = ["O"] * len(tokens)
    for a, b, c in dict_ner.match_tokens(tokens, lex):
        lex_tags[a] = f"B-{c}"
        for k in range(a + 1, b + 1):
            lex_tags[k] = f"I-{c}"
    feats = []
    n = len(tokens)
    for i, t in enumerate(tokens):
        w = t.text
        lw = w.lower()
        f = {
            "bias": 1.0, "w": lw, "suf3": lw[-3:], "suf2": lw[-2:], "pre3": lw[:3], "shape": _shape(w),
            "title": w.istitle(), "upper": w.isupper() and len(w) > 1, "digit": any(ch.isdigit() for ch in w),
            "heading": t.in_heading, "section": t.section or "NONE", "first_in_line": t.first_in_line,
            "sent_first": i == 0, "sent_last": i == n - 1, "lex": lex_tags[i],
        }
        for off in (-2, -1, 1, 2):
            j = i + off
            if 0 <= j < n:
                nw = tokens[j].text
                f[f"{off}:w"] = nw.lower()
                f[f"{off}:shape"] = _shape(nw)
                f[f"{off}:lex"] = lex_tags[j]
            else:
                f[f"{off}:pad"] = True
        if i > 0:
            f["bigram-1"] = tokens[i - 1].text.lower() + "|" + lw
        if i + 1 < n:
            f["bigram+1"] = lw + "|" + tokens[i + 1].text.lower()
        feats.append(f)
    return feats


def prep_sentences(prep: Prepared) -> list[tuple[list[int], list[Token]]]:
    """Group tokens by sentence -> [(token_indices, tokens)]."""
    groups: dict[int, list[int]] = {}
    for i, t in enumerate(prep.tokens):
        groups.setdefault(t.sent_id, []).append(i)
    return [(idx, [prep.tokens[i] for i in idx]) for _, idx in sorted(groups.items())]


def _pruned_lexicon(dict_ner: DictionaryNER, seed: str, drop: float) -> dict:
    """Gazetteer dropout during training so the CRF also learns from *context*, not just lookup."""
    rng = random.Random(seed)
    return {k: v for k, v in sorted(dict_ner.lexicon.items()) if rng.random() >= drop}


class CRFNER:
    def __init__(self, dict_ner: DictionaryNER, crf=None, config: dict | None = None):
        self.dict_ner = dict_ner
        self.crf = crf
        self.config = config or {}

    # -- training
    @classmethod
    def train(cls, docs: list[dict], dict_ner: DictionaryNER, c1: float = 0.05, c2: float = 0.05,
              max_iter: int = 150, gaz_dropout: float = 0.25, seed: int = 42) -> "CRFNER":
        import sklearn_crfsuite
        from .preprocess import preprocess

        X, y = [], []
        for d in docs:
            prep = preprocess(d["text"])
            tags = spans_to_bio(prep, [(m["start"], m["end"], m["entity_type"]) for m in d["mentions"]])
            lex = _pruned_lexicon(dict_ner, f"{seed}|{d['document_id']}", gaz_dropout)
            for idx, toks in prep_sentences(prep):
                X.append(sentence_features(toks, dict_ner, lex))
                y.append([tags[i] for i in idx])
        crf = sklearn_crfsuite.CRF(algorithm="lbfgs", c1=c1, c2=c2, max_iterations=max_iter,
                                   all_possible_transitions=True)
        crf.fit(X, y)
        cfg = {"c1": c1, "c2": c2, "max_iter": max_iter, "gaz_dropout": gaz_dropout, "seed": seed,
               "algorithm": "lbfgs", "n_train_sentences": len(X)}
        return cls(dict_ner, crf, cfg)

    # -- inference
    def predict(self, prep: Prepared) -> tuple[list[Span], int]:
        tags = ["O"] * len(prep.tokens)
        for idx, toks in prep_sentences(prep):
            pred = self.crf.predict_single(sentence_features(toks, self.dict_ner))
            for i, p in zip(idx, pred):
                tags[i] = p
        return bio_to_spans(prep, tags)

    # -- persistence
    def save(self, path: str | Path) -> None:
        with open(path, "wb") as fh:
            pickle.dump({"crf": self.crf, "lexicon": self.dict_ner.to_json(), "config": self.config}, fh)

    @classmethod
    def load(cls, path: str | Path) -> "CRFNER":
        with open(path, "rb") as fh:  # local, self-produced model file only
            blob = pickle.load(fh)  # noqa: S301
        return cls(DictionaryNER.from_json(blob["lexicon"]), blob["crf"], blob["config"])
