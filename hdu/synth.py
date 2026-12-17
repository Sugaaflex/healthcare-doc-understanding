"""Synthetic corpus generator (report section 7.2).

120 fictional documents = 4 genres x 6 template families x 5 variants.
Within each genre families 0-3 -> train, 4 -> dev, 5 -> test, so a whole family (its phrasing,
headings and layout) is held out together and variants of one template never straddle a split.

Gold labels come from the *generator metadata* (what each sentence type means), never from the
dictionary or the rules used by the system, so reference labels stay independent (section 7.3.1).
These are project-authored synthetic references, not clinician-validated labels.
"""
from __future__ import annotations

import hashlib
import json
import random
from dataclasses import dataclass, field
from pathlib import Path

GENRES = ["progress", "discharge", "laboratory", "referral"]
GENRE_TITLE = {
    "progress": "PROGRESS NOTE",
    "discharge": "DISCHARGE SUMMARY",
    "laboratory": "LABORATORY REPORT",
    "referral": "REFERRAL LETTER",
}
N_FAMILIES, N_VARIANTS = 6, 5
SPLIT_OF_FAMILY = {0: "train", 1: "train", 2: "train", 3: "train", 4: "dev", 5: "test"}

# Fictional vocabulary. The last ~25 % of each class is "novel": never used in train documents,
# so a dictionary built from training data cannot know it (tests H1: boundary/generalisation).
VOCAB = {
    "SYMPTOM": ["fever", "cough", "headache", "dizziness", "nausea", "chest pain", "shortness of breath",
                "fatigue", "vomiting", "sore throat", "abdominal pain", "back pain", "rash", "wheezing",
                "palpitations", "swelling", "joint pain", "chills", "loss of appetite", "blurred vision"],
    "PROBLEM": ["asthma", "diabetes", "hypertension", "pneumonia", "anemia", "migraine", "gastritis",
                "bronchitis", "arthritis", "hypothyroidism", "tuberculosis", "depression", "kidney stones",
                "appendicitis", "anxiety"],
    "MEDICATION": ["paracetamol", "metformin", "amoxicillin", "ibuprofen", "salbutamol", "omeprazole",
                   "atorvastatin", "aspirin", "insulin", "cetirizine", "amlodipine", "azithromycin",
                   "prednisolone", "levothyroxine", "losartan"],
    "TEST": ["ECG", "chest X-ray", "CT scan", "MRI", "blood test", "urinalysis", "ultrasound",
             "echocardiogram", "HbA1c", "sputum culture", "lipid panel", "spirometry"],
    "TREATMENT": ["rest", "physiotherapy", "oxygen therapy", "hydration", "dietary changes", "bed rest",
                  "counselling", "nebulisation"],
    "PROCEDURE": ["biopsy", "endoscopy", "appendectomy", "colonoscopy", "angiography", "lumbar puncture",
                  "dressing change", "cataract surgery"],
}
NOVEL_FRACTION = 0.25
P_NOVEL_IN_EVAL = 0.35


def novel_terms(etype: str) -> list[str]:
    terms = VOCAB[etype]
    k = max(1, round(len(terms) * NOVEL_FRACTION))
    return terms[-k:]


# ---- phrasing pools: index == template family id (0-3 train, 4 dev, 5 test) --------------------
POOLS = {
    "NEG": ["No {S}.", "Denies {S}.", "Patient denies {S}.", "Negative for {S}.", "Without {S}.",
            "No evidence of {S}."],
    "POS": ["{S} persists.", "Reports {S}.", "Patient complains of {S}.", "Presenting with {S}.",
            "{S} noted.", "{S} was recorded."],
    "NEG_BUT": ["No {S1}, but {S2} persists.", "Denies {S1}, but reports {S2}.",
                "No {S1}; however, {S2} persists.", "Negative for {S1}, but {S2} is present.",
                "Without {S1}, although {S2} persists.", "No evidence of {S1}, but {S2} was noted."],
    "POSSIBLE": ["Possible {P}.", "Suspected {P}.", "Probable {P}.", "Likely {P}.", "Query {P}.",
                 "Cannot exclude {P}."],
    "HISTORY": ["History of {P}.", "Past history of {P}.", "Previously diagnosed with {P}.",
                "Prior {P}.", "Previous {P}.", "Has a history of {P}."],
    "FAMILY": ["Mother has {P}.", "Father has {P}.", "Sister has {P}.", "Brother has {P}.",
               "Maternal grandmother has {P}.", "Paternal uncle had {P}."],
    "TREAT_FOR": ["{M} was given for {H}.", "{M} prescribed for {H}.", "Started on {M} for {H}.",
                  "{M} was continued for {H}.", "Given {M} for {H}.", "{M} administered for {H}."],
    "TEST_PLANNED": ["{T} was ordered.", "{T} planned tomorrow.", "{T} scheduled.", "{T} to be done.",
                     "Request {T}.", "{T} advised."],
    "TEST_FOR": ["{T} was ordered for {H}.", "{T} planned for {H}.", "{T} requested for {H}.",
                 "{T} scheduled for {H}.", "{T} arranged for {H}.", "{T} advised for {H}."],
    "TEST_RESULT": ["{T} showed {P}.", "{T} revealed {P}.", "{T} demonstrated {P}.", "{T} confirmed {P}.",
                    "{T} indicated {P}.", "{T} identified {P}."],
    "FORM_TEST": ["Test: {T}. Indication: {S}. Result: not documented.",
                  "Investigation: {T}. Reason: {S}. Result: pending.",
                  "Test name: {T}. Indication: {S}.",
                  "Order: {T}. Clinical question: {S}.",
                  "Study: {T}. Indication: {S}.",
                  "Exam: {T}. Reason for test: {S}."],
    "PROC": ["{Pr} planned.", "{Pr} scheduled.", "Plan for {Pr}.", "{Pr} to be done.", "{Pr} advised.",
             "{Pr} arranged."],
    "TREAT_ADV": ["{Tr} advised.", "Advised {Tr}.", "{Tr} recommended.", "Continue {Tr}.",
                  "{Tr} was suggested.", "Patient to receive {Tr}."],
    "COREF": ["{S} was recorded. {REF} persisted.", "Reports {S}. {REF} has worsened.",
              "Complains of {S}. {REF} persisted.", "Noted {S}. {REF} continued.",
              "{S} was reported. {REF} persisted.", "{S} observed. {REF} is ongoing."],
    "AMBIG": ["{S1} and {S2} were reported. {REF} persisted.", "Reports {S1} and {S2}. {REF} has worsened.",
              "Complains of {S1} and {S2}. {REF} persisted.", "Noted {S1} and {S2}. {REF} continued.",
              "{S1} and {S2} were observed. {REF} persisted.", "{S1} and {S2} observed. {REF} is ongoing."],
    "HIST_LIST": ["{P1}, {P2}.", "{P1} and {P2}.", "{P1}; {P2}.", "{P1}, {P2}.", "{P1}, {P2}.",
                  "{P1} and {P2}."],
    "FAMHX_LIST": ["{P1}, {P2}.", "{P1} and {P2}.", "{P1}; {P2}.", "{P1}, {P2}.", "{P1}, {P2}.",
                   "{P1} and {P2}."],
}

# genre -> ordered slots: (heading pool by family, allowed sentence types, (min, max) sentences, optional)
SKELETON = {
    "progress": [
        (["SUBJECTIVE", "SUBJECTIVE", "COMPLAINTS", "SYMPTOMS", "INTERVAL HISTORY", "PRESENTING COMPLAINT"],
         ["NEG", "POS", "NEG_BUT", "COREF", "AMBIG"], (3, 4), False),
        (["ASSESSMENT", "IMPRESSION", "ASSESSMENT", "DIAGNOSIS", "IMPRESSION", "ASSESSMENT"],
         ["POSSIBLE", "TEST_RESULT", "TREAT_FOR"], (1, 2), False),
        (["PLAN", "PLAN", "MANAGEMENT", "PLAN", "PLAN", "ACTION"],
         ["TEST_PLANNED", "TEST_FOR", "TREAT_ADV", "PROC", "TREAT_FOR"], (2, 3), False),
    ],
    "discharge": [
        (["PAST HISTORY", "HISTORY", "PAST MEDICAL HISTORY", "PREVIOUS HISTORY", "PAST HISTORY", "HISTORY"],
         ["HIST_LIST", "HISTORY"], (1, 2), False),
        (["FAMILY HISTORY"] * 6, ["FAMHX_LIST", "FAMILY"], (1, 1), True),
        (["HOSPITAL COURSE", "COURSE IN HOSPITAL", "HOSPITAL COURSE", "CLINICAL COURSE", "HOSPITAL STAY",
          "HOSPITAL COURSE"], ["TREAT_FOR", "NEG", "POS", "TEST_RESULT"], (3, 4), False),
        (["DISCHARGE PLAN", "DISCHARGE ADVICE", "PLAN ON DISCHARGE", "FOLLOW-UP", "DISCHARGE PLAN", "ADVICE"],
         ["TREAT_ADV", "PROC", "TEST_PLANNED"], (2, 3), False),
    ],
    "laboratory": [
        (["LAB REQUEST", "TEST REQUEST", "INVESTIGATIONS", "ORDERS", "LAB REQUEST", "INVESTIGATION"],
         ["FORM_TEST", "TEST_PLANNED", "TEST_FOR"], (2, 3), False),
        (["FINDINGS", "RESULTS", "LAB FINDINGS", "REPORT", "FINDINGS", "INTERPRETATION"],
         ["TEST_RESULT", "NEG", "POSSIBLE"], (3, 4), False),
    ],
    "referral": [
        (["REASON FOR REFERRAL", "REFERRAL REASON", "PRESENTING PROBLEM", "REASON FOR VISIT", "REFERRAL REASON",
          "REASON FOR REFERRAL"], ["POS", "POSSIBLE", "NEG_BUT", "COREF"], (2, 3), False),
        (["BACKGROUND", "BACKGROUND", "CLINICAL BACKGROUND", "SUMMARY", "BACKGROUND", "CONTEXT"],
         ["HISTORY", "FAMILY", "POS"], (2, 3), False),
        (["REQUEST", "REQUESTED ACTION", "REQUEST", "ACTION REQUESTED", "REQUEST", "REQUEST"],
         ["TEST_PLANNED", "PROC", "TREAT_ADV"], (2, 2), False),
    ],
}


@dataclass
class M:
    """A mention in a sentence under construction."""
    key: str
    text: str
    etype: str
    assertion: str = "present"
    temporality: str = "current"
    experiencer: str = "patient"


@dataclass
class Ref:
    key: str
    text: str
    antecedent: str | None  # mention key, or None when deliberately ambiguous


@dataclass
class Builder:
    text: str = ""
    mentions: list[dict] = field(default_factory=list)
    references: list[dict] = field(default_factory=list)
    keymap: dict[str, str] = field(default_factory=dict)

    def emit(self, s: str) -> None:
        self.text += s

    def emit_parts(self, parts: list) -> None:
        first = True
        for p in parts:
            if isinstance(p, str):
                self.text += p
            elif isinstance(p, M):
                txt = p.text
                if first and txt[:1].islower():
                    txt = txt[0].upper() + txt[1:]
                start = len(self.text)
                self.text += txt
                mid = f"M{len(self.mentions) + 1}"
                self.keymap[p.key] = mid
                self.mentions.append({"mention_id": mid, "mention_text": txt, "start": start,
                                      "end": len(self.text), "entity_type": p.etype, "assertion": p.assertion,
                                      "temporality": p.temporality, "experiencer": p.experiencer})
            elif isinstance(p, Ref):
                start = len(self.text)
                self.text += p.text
                rid = f"R{len(self.references) + 1}"
                self.keymap[p.key] = rid
                self.references.append({"reference_id": rid, "text": p.text, "start": start,
                                        "end": len(self.text), "antecedent_key": p.antecedent})
            first = False


def _split_template(tpl: str, slots: dict) -> list:
    """Turn 'No {S}.' into ['No ', M, '.']."""
    parts: list = []
    i = 0
    while i < len(tpl):
        if tpl[i] == "{":
            j = tpl.index("}", i)
            parts.append(slots[tpl[i + 1:j]])
            i = j + 1
        else:
            j = tpl.find("{", i)
            j = len(tpl) if j == -1 else j
            parts.append(tpl[i:j])
            i = j
    return parts


class DocGen:
    def __init__(self, rng: random.Random, family: int, split: str):
        self.rng, self.family, self.split = rng, family, split
        self.counter = 0
        self.used: set[str] = set()

    def term(self, etype: str, allow_repeat: bool = False) -> str:
        terms = VOCAB[etype]
        nov = set(novel_terms(etype))
        pool = [t for t in terms if t not in nov] if self.split == "train" else list(terms)
        if self.split != "train" and self.rng.random() > P_NOVEL_IN_EVAL:
            pool = [t for t in pool if t not in nov] or pool
        fresh = [t for t in pool if t not in self.used] or pool
        if allow_repeat and self.used and self.rng.random() < 0.1:
            reuse = [t for t in pool if t in self.used]
            if reuse:
                return self.rng.choice(reuse)
        t = self.rng.choice(fresh)
        self.used.add(t)
        return t

    def m(self, etype: str, **attrs) -> M:
        self.counter += 1
        return M(f"k{self.counter}", self.term(etype, allow_repeat=True), etype, **attrs)

    def sentence(self, stype: str) -> tuple[list, list[tuple[str, str, str]]]:
        """Return (parts, relations[(type, head_key, tail_key)])."""
        f = self.family
        tpl = POOLS[stype][f]
        rels: list[tuple[str, str, str]] = []
        sym = lambda **a: self.m("SYMPTOM", **a)
        prob = lambda **a: self.m("PROBLEM", **a)
        if stype == "NEG":
            slots = {"S": sym(assertion="absent")}
        elif stype == "POS":
            slots = {"S": sym()}
        elif stype == "NEG_BUT":
            slots = {"S1": sym(assertion="absent"), "S2": sym()}
        elif stype == "POSSIBLE":
            slots = {"P": prob(assertion="possible", temporality="unspecified")}
        elif stype == "HISTORY":
            slots = {"P": prob(temporality="historical")}
        elif stype == "FAMILY":
            slots = {"P": prob(temporality="unspecified", experiencer="family")}
        elif stype == "HIST_LIST":
            slots = {"P1": prob(temporality="historical"), "P2": prob(temporality="historical")}
            while slots["P2"].text == slots["P1"].text:
                slots["P2"] = prob(temporality="historical")
        elif stype == "FAMHX_LIST":
            slots = {"P1": prob(temporality="unspecified", experiencer="family"),
                     "P2": prob(temporality="unspecified", experiencer="family")}
            while slots["P2"].text == slots["P1"].text:
                slots["P2"] = prob(temporality="unspecified", experiencer="family")
        elif stype == "TREAT_FOR":
            h = sym() if self.rng.random() < 0.5 else prob()
            slots = {"M": self.m("MEDICATION"), "H": h}
            rels.append(("treated_by", h.key, slots["M"].key))
        elif stype == "TEST_PLANNED":
            slots = {"T": self.m("TEST", temporality="planned")}
        elif stype == "TEST_FOR":
            h = sym() if self.rng.random() < 0.5 else prob()
            slots = {"T": self.m("TEST", temporality="planned"), "H": h}
            rels.append(("investigated_by", h.key, slots["T"].key))
        elif stype == "TEST_RESULT":
            slots = {"T": self.m("TEST"), "P": prob()}
            rels.append(("reveals", slots["T"].key, slots["P"].key))
        elif stype == "FORM_TEST":
            slots = {"T": self.m("TEST"), "S": sym()}
            rels.append(("investigated_by", slots["S"].key, slots["T"].key))
        elif stype == "PROC":
            slots = {"Pr": self.m("PROCEDURE", temporality="planned")}
        elif stype == "TREAT_ADV":
            slots = {"Tr": self.m("TREATMENT", temporality="planned")}
        elif stype == "COREF":
            s = sym()
            ref = Ref(f"r{self.counter}", "This symptom", s.key)
            slots = {"S": s, "REF": ref}
            rels.append(("corefers_to", ref.key, s.key))
        elif stype == "AMBIG":
            s1, s2 = sym(), sym()
            while s2.text == s1.text:
                s2 = sym()
            ref = Ref(f"r{self.counter}", "This symptom", None)
            slots = {"S1": s1, "S2": s2, "REF": ref}
        else:  # pragma: no cover
            raise KeyError(stype)
        return _split_template(tpl, slots), rels


# Stratification: every template family must contain these sentence types so that every split
# (train/dev/test) covers all six entity classes and all four relation types. Set by corpus design,
# not by looking at model results.
MANDATORY = {
    "progress": {0: "COREF", 1: "TREAT_FOR", 2: "TEST_FOR"},
    "discharge": {2: "TREAT_FOR", 3: "TREAT_ADV"},
    "laboratory": {0: "FORM_TEST", 1: "TEST_RESULT"},
    "referral": {0: "COREF", 1: "HISTORY", 2: "PROC"},
}


def family_skeleton(genre: str, family: int) -> list[tuple[str, list[str]]]:
    """Fixed per (genre, family): heading + the sentence-type sequence. Variants only change fillers."""
    rng = random.Random(f"skeleton|{genre}|{family}")
    out = []
    for headings, types, (lo, hi), optional in SKELETON[genre]:
        if optional and rng.random() < 0.5 and genre != "discharge":
            continue
        n = rng.randint(lo, hi)
        seq = [rng.choice(types) for _ in range(n)]
        need = MANDATORY.get(genre, {}).get(len(out))
        if need and need not in seq:
            seq[0] = need
        out.append((headings[family], seq))
    return out


def generate_document(doc_no: int, genre: str, family: int, variant: int, seed: int) -> dict:
    split = SPLIT_OF_FAMILY[family]
    rng = random.Random(f"{seed}|{genre}|{family}|{variant}")
    gen = DocGen(rng, family, split)
    b = Builder()
    rels_all: list[tuple[str, str, str]] = []
    layout = family % 3  # 0 inline, 1 block with bullets, 2 inline with blank lines
    b.emit(GENRE_TITLE[genre] + "\n")
    b.emit(f"Patient ID: SYN-{doc_no:03d}\n")
    for heading, seq in family_skeleton(genre, family):
        if layout == 1:
            b.emit(heading + "\n")
            for stype in seq:
                parts, rels = gen.sentence(stype)
                b.emit("- ")
                b.emit_parts(parts)
                b.emit("\n")
                rels_all += rels
        else:
            b.emit(heading + ": ")
            for i, stype in enumerate(seq):
                parts, rels = gen.sentence(stype)
                if i:
                    b.emit(" ")
                b.emit_parts(parts)
                rels_all += rels
            b.emit("\n" + ("\n" if layout == 2 else ""))
    text = b.text.rstrip("\n") + "\n"

    refs = []
    for r in b.references:
        refs.append({"reference_id": r["reference_id"], "text": r["text"], "start": r["start"], "end": r["end"],
                     "antecedent": b.keymap.get(r["antecedent_key"]) if r["antecedent_key"] else None})
    relations = [{"type": t, "head": b.keymap[h], "tail": b.keymap[tl]} for t, h, tl in rels_all]
    return {
        "document_id": f"D{doc_no:03d}", "genre": genre, "family": family, "variant": variant, "split": split,
        "text": text, "mentions": b.mentions, "references": refs, "relations": relations,
    }


def generate_corpus(seed: int = 42) -> list[dict]:
    docs = []
    no = 0
    for genre in GENRES:
        for family in range(N_FAMILIES):
            for variant in range(N_VARIANTS):
                no += 1
                docs.append(generate_document(no, genre, family, variant, seed))
    return docs


def write_corpus(out_dir: str | Path, seed: int = 42) -> dict:
    out = Path(out_dir)
    (out / "docs").mkdir(parents=True, exist_ok=True)
    docs = generate_corpus(seed)
    with open(out / "gold.jsonl", "w", encoding="utf-8") as fh:
        for d in docs:
            (out / "docs" / f"{d['document_id']}.txt").write_text(d["text"], encoding="utf-8")
            fh.write(json.dumps(d, ensure_ascii=False) + "\n")
    manifest = {
        "corpus": "synthetic-healthcare-docs", "seed": seed, "n_documents": len(docs),
        "split_rule": "per genre: template families 0-3 train, 4 dev, 5 test (whole families held out)",
        "splits": {s: [d["document_id"] for d in docs if d["split"] == s] for s in ("train", "dev", "test")},
        "families": {d["document_id"]: f"{d['genre']}/f{d['family']}/v{d['variant']}" for d in docs},
        "novel_terms_never_in_train": {k: novel_terms(k) for k in VOCAB},
    }
    payload = json.dumps(manifest["splits"], sort_keys=True).encode()
    manifest["split_hash_sha256"] = hashlib.sha256(payload).hexdigest()
    (out / "split_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return manifest


def load_gold(path: str | Path) -> list[dict]:
    with open(path, encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]
