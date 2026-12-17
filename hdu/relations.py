"""Restricted coreference and directed relation extraction (report section 6.7).

Relations are (head, type, tail) tuples that must satisfy entity-type constraints and be supported by
explicit linking evidence. When evidence is missing or ambiguous the module ABSTAINS (and may flag the
item for review) rather than guess.
"""
from __future__ import annotations

import re

from .preprocess import Prepared, Token
from .schema import RELATION_CONSTRAINTS

TREAT_VERBS = {"given", "prescribed", "started", "continued", "administered", "treated", "managed", "advised",
               "use", "used"}
INVEST_VERBS = {"ordered", "planned", "requested", "scheduled", "arranged", "advised", "done"}
REVEAL_VERBS = {"showed", "shows", "revealed", "reveals", "demonstrated", "demonstrates", "confirmed",
                "confirms", "indicated", "indicates"}
HEAD_TYPES = {"SYMPTOM", "PROBLEM"}
TREAT_TAILS = {"MEDICATION", "TREATMENT", "PROCEDURE"}
TEST_LABELS = [("test",), ("investigation",), ("order",), ("test", "name"), ("study",)]
INDICATION_LABELS = [("indication",), ("reason",), ("clinical", "question")]
MAX_GAP = 6  # tokens between endpoints

REF_RE = re.compile(r"\b(?:This|this) (symptom|problem|condition|medication|test|procedure|treatment)\b")
REF_COMPAT = {
    "symptom": {"SYMPTOM"}, "problem": {"PROBLEM"}, "condition": {"PROBLEM", "SYMPTOM"},
    "medication": {"MEDICATION"}, "test": {"TEST"}, "procedure": {"PROCEDURE"}, "treatment": {"TREATMENT"},
}


def _between(tokens: list[Token], a: int, b: int) -> list[str]:
    return [t.text.lower() for t in tokens if t.start >= a and t.end <= b and not t.in_heading]


def _allowed(rtype: str, head_type: str, tail_type: str) -> bool:
    heads, tails = RELATION_CONSTRAINTS[rtype]
    return head_type in heads and tail_type in tails


def _starts_with(toks: list[Token], label: tuple[str, ...]) -> bool:
    toks = [t for t in toks if not t.in_heading]
    while toks and toks[0].text in {"-", "*", "•"}:  # skip list-bullet tokens
        toks = toks[1:]
    low = [t.text.lower() for t in toks[: len(label) + 1]]
    return tuple(low[: len(label)]) == label and len(low) > len(label) and low[len(label)] == ":"


def extract_relations(prep: Prepared, mentions: list[dict], page_id: str = "1"):
    """Return (relations, references, flags). mentions need mention_id/start/end/entity_type."""
    rels: list[dict] = []
    refs: list[dict] = []
    flags: list[dict] = []
    by_sent: dict[int, list[Token]] = {}
    for t in prep.tokens:
        by_sent.setdefault(t.sent_id, []).append(t)
    m_by_sent: dict[int, list[dict]] = {}
    for m in sorted(mentions, key=lambda x: x["start"]):
        s = prep.sentence_of(m["start"])
        if s:
            m_by_sent.setdefault(s.sent_id, []).append(m)

    def add(rtype: str, head: str, tail: str, start: int, end: int) -> None:
        if any(r["type"] == rtype and r["head"] == head and r["tail"] == tail for r in rels):
            return
        rels.append({"relation_id": f"L{len(rels) + 1}", "type": rtype, "head": head, "tail": tail,
                     "evidence": {"page_id": page_id, "start": start, "end": end}})

    # ---- same-sentence explicit patterns
    for sid, ms in m_by_sent.items():
        toks = by_sent[sid]
        for i, a in enumerate(ms):
            for b in ms[i + 1:]:
                mid = _between(toks, a["end"], b["start"])
                if len(mid) > MAX_GAP:
                    continue
                if any(x["start"] >= a["end"] and x["end"] <= b["start"] for x in ms):
                    continue  # another mention in between -> ambiguous, abstain
                sent_low = {t.text.lower() for t in toks}
                at, bt = a["entity_type"], b["entity_type"]
                # treated_by: "<M> was given for <H>"
                if at in TREAT_TAILS and bt in HEAD_TYPES and "for" in mid and sent_low & TREAT_VERBS \
                        and _allowed("treated_by", bt, at):
                    add("treated_by", b["mention_id"], a["mention_id"], a["start"], b["end"])
                # treated_by: "<H> treated with <M>"
                elif at in HEAD_TYPES and bt in TREAT_TAILS and (
                        {"treated", "managed"} & set(mid) and "with" in mid) and _allowed("treated_by", at, bt):
                    add("treated_by", a["mention_id"], b["mention_id"], a["start"], b["end"])
                # investigated_by: "<T> was ordered for <H>"
                elif at == "TEST" and bt in HEAD_TYPES and "for" in mid and sent_low & INVEST_VERBS \
                        and _allowed("investigated_by", bt, at):
                    add("investigated_by", b["mention_id"], a["mention_id"], a["start"], b["end"])
                # reveals: "<T> showed <P>"
                elif at == "TEST" and bt in HEAD_TYPES and set(mid) & REVEAL_VERBS \
                        and _allowed("reveals", at, bt):
                    add("reveals", a["mention_id"], b["mention_id"], a["start"], b["end"])

    # ---- form pattern across consecutive sentences: "Test: ECG. Indication: chest pain."
    sids = sorted(by_sent)
    for k, sid in enumerate(sids[:-1]):
        nxt = sids[k + 1]
        toks, ntoks = by_sent[sid], by_sent[nxt]
        if any(_starts_with(toks, lab) for lab in TEST_LABELS) and \
                any(_starts_with(ntoks, lab) for lab in INDICATION_LABELS):
            tests = [m for m in m_by_sent.get(sid, []) if m["entity_type"] == "TEST"]
            heads = [m for m in m_by_sent.get(nxt, []) if m["entity_type"] in HEAD_TYPES]
            if len(tests) == 1 and len(heads) == 1:
                add("investigated_by", heads[0]["mention_id"], tests[0]["mention_id"],
                    tests[0]["start"], heads[0]["end"])

    # ---- restricted coreference: only a *unique* compatible antecedent in the previous sentence
    text = prep.text
    for m in REF_RE.finditer(text):
        s = prep.sentence_of(m.start())
        if s is None:
            continue
        rid = f"REF{len(refs) + 1}"
        compat = REF_COMPAT[m.group(1)]
        prev = [x for x in m_by_sent.get(s.sent_id - 1, []) if x["entity_type"] in compat]
        ref = {"reference_id": rid, "page_id": page_id, "text": m.group(), "start": m.start(), "end": m.end(),
               "resolved": False, "flags": []}
        if len(prev) == 1:
            ref["resolved"] = True
            add("corefers_to", rid, prev[0]["mention_id"], prev[0]["start"], m.end())
        elif len(prev) > 1:
            ref["flags"].append("ambiguous_reference")
            flags.append({"type": "ambiguous_reference", "target": rid,
                          "detail": f"{len(prev)} compatible antecedents; abstained"})
        else:
            ref["flags"].append("unresolved_reference")
            flags.append({"type": "unresolved_reference", "target": rid, "detail": "no antecedent found"})
        refs.append(ref)
    return rels, refs, flags
