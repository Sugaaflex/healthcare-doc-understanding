"""Scoped assertion / temporality / experiencer assignment (report section 6.6).

Rule-based by design: no statistical probability is claimed for a rule-based label. Cue lexicons below
are hand-written. They were written against the phrasing of the train template families and extended after reading
errors on the DEV split; the TEST split was scored once, after freezing, and never used to tune a rule. A cue
that occurs only in test-family phrasing is therefore an expected gap and is reported as an error, not patched.

Precedence (section 6.6): a local cue beats a default section label; contradictory cues route the mention
to review instead of being silently resolved.
"""
from __future__ import annotations

from .preprocess import Prepared, Token

CONTRAST = {"but", "however", "although", "though", "yet", "except"}
TERMINATORS = {".", ";", ":", "?", "!"} | CONTRAST

NEG_PRE = [("no",), ("denies",), ("denied",), ("denying",), ("without",), ("negative", "for"),
           ("absent",), ("not",), ("never",)]
NEG_POST = [("absent",), ("negative",), ("ruled", "out")]
POSSIBLE_PRE = [("possible",), ("possibly",), ("suspected",), ("probable",), ("probably",), ("likely",),
                ("suspicious", "for"), ("may",), ("query",)]
COND_PRE = [("if",), ("should",), ("unless",)]
HIST_PRE = [("history", "of"), ("past", "history"), ("previously",), ("previous",), ("prior",), ("past",)]
FAMILY_PRE = [("mother",), ("father",), ("sister",), ("brother",), ("grandmother",), ("grandfather",),
              ("aunt",), ("uncle",), ("maternal",), ("paternal",), ("parent",), ("parents",), ("sibling",),
              ("siblings",), ("family",)]
PLANNED = [("planned",), ("plan",), ("scheduled",), ("ordered",), ("advised",), ("recommended",),
           ("suggested",), ("request",), ("requested",), ("arranged",), ("continue",), ("to", "be", "done"),
           ("will", "undergo")]
PLANNED_TYPES = {"TEST", "PROCEDURE", "TREATMENT"}
HISTORICAL_SECTIONS = {"PAST HISTORY", "PAST MEDICAL HISTORY", "PREVIOUS HISTORY", "HISTORY", "PMH"}
FAMILY_SECTIONS = {"FAMILY HISTORY"}


def _find_cues(tokens: list[Token], cues: list[tuple[str, ...]], rule: str) -> list[dict]:
    out = []
    low = [t.text.lower() for t in tokens]
    for cue in cues:
        L = len(cue)
        for i in range(len(tokens) - L + 1):
            if tuple(low[i:i + L]) == cue and not any(t.in_heading for t in tokens[i:i + L]):
                out.append({"text": " ".join(t.text for t in tokens[i:i + L]), "start": tokens[i].start,
                            "end": tokens[i + L - 1].end, "rule": rule})
    return out


def _blocked(tokens: list[Token], a: int, b: int) -> bool:
    """True if a terminator token lies in the char range [a, b)."""
    return any(a <= t.start < b and t.text.lower() in TERMINATORS for t in tokens)


def assign_context(prep: Prepared, mentions: list[dict]) -> dict[str, dict]:
    """mentions: dicts with mention_id/start/end/entity_type. Returns id -> context dict."""
    out: dict[str, dict] = {}
    by_sent: dict[int, list[Token]] = {}
    for t in prep.tokens:
        by_sent.setdefault(t.sent_id, []).append(t)
    cache: dict[int, dict] = {}

    for m in mentions:
        sent = prep.sentence_of(m["start"])
        toks = by_sent.get(sent.sent_id, []) if sent else []
        if sent and sent.sent_id not in cache:
            cache[sent.sent_id] = {
                "neg": _find_cues(toks, NEG_PRE, "NEG_PRE"),
                "neg_post": _find_cues(toks, NEG_POST, "NEG_POST"),
                "poss": _find_cues(toks, POSSIBLE_PRE, "POSSIBLE_PRE"),
                "cond": _find_cues(toks, COND_PRE, "COND_PRE"),
                "hist": _find_cues(toks, HIST_PRE, "HIST_PRE"),
                "fam": _find_cues(toks, FAMILY_PRE, "FAMILY_PRE"),
                "plan": _find_cues(toks, PLANNED, "PLANNED"),
            }
        cues = cache.get(sent.sent_id, {}) if sent else {}

        def scoped_pre(kind: str) -> list[dict]:
            return [c for c in cues.get(kind, []) if c["end"] <= m["start"]
                    and not _blocked(toks, c["end"], m["start"])]

        def scoped_post(kind: str) -> list[dict]:
            return [c for c in cues.get(kind, []) if c["start"] >= m["end"]
                    and not _blocked(toks, m["end"], c["start"])]

        used: list[dict] = []
        flags: list[str] = []

        # ---- assertion: nearest applicable cue wins; disagreement is flagged
        cand = [("absent", c) for c in scoped_pre("neg")] + [("absent", c) for c in scoped_post("neg_post")]
        cand += [("possible", c) for c in scoped_pre("poss")] + [("conditional", c) for c in scoped_pre("cond")]
        assertion = "present"
        if cand:
            def dist(item):
                c = item[1]
                return m["start"] - c["end"] if c["end"] <= m["start"] else c["start"] - m["end"]

            cand.sort(key=dist)
            assertion = cand[0][0]
            used.append(cand[0][1])
            if len({a for a, _ in cand}) > 1:
                flags.append("conflicting_cues")

        # ---- experiencer
        fam = scoped_pre("fam")
        experiencer = "patient"
        if fam:
            experiencer = "family"
            used.append(fam[0])
        elif (sent.section if sent else None) in FAMILY_SECTIONS:
            experiencer = "family"

        # ---- temporality (local cue > section default)
        hist = scoped_pre("hist")
        plan = [c for c in cues.get("plan", [])] if m["entity_type"] in PLANNED_TYPES else []
        if hist and plan:
            temporality = "unspecified"
            flags.append("conflicting_cues")
            used += [hist[0], plan[0]]
        elif hist:
            temporality = "historical"
            used.append(hist[0])
        elif plan:
            temporality = "planned"
            used.append(plan[0])
        elif assertion == "possible" or experiencer == "family":
            temporality = "unspecified"
        elif (sent.section if sent else None) in HISTORICAL_SECTIONS:
            temporality = "historical"
        else:
            temporality = "current"

        out[m["mention_id"]] = {
            "assertion": assertion, "temporality": temporality, "experiencer": experiencer,
            "cues": used, "flags": flags,
        }
    return out
