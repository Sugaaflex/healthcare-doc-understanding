"""Medical text preprocessing (report section 6.3): reversible token map, sentences, sections.

The canonical text is immutable. Tokens carry start-inclusive / end-exclusive character offsets
and raw_text[start:end] always equals the token text.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

# word (letters/digits with inner - ' .), or any single non-space punctuation character
TOKEN_RE = re.compile(r"[A-Za-z0-9]+(?:[-'.][A-Za-z0-9]+)*|[^\w\s]")
# "ASSESSMENT:" style inline heading, or an entirely upper-case standalone line
INLINE_HEADING_RE = re.compile(r"^[ \t]*([A-Z][A-Z &/\-]{1,40}?)[ \t]*:[ \t]*")
STANDALONE_HEADING_RE = re.compile(r"^[ \t]*([A-Z][A-Z &/\-]{2,40})[ \t]*$")
ABBREVIATIONS = {"dr", "mr", "mrs", "ms", "vs", "approx", "e.g", "i.e", "no.", "st"}
SENT_END = ".;!?"


@dataclass
class Token:
    text: str
    start: int
    end: int
    sent_id: int = 0
    section: str | None = None
    in_heading: bool = False
    line_id: int = 0
    first_in_line: bool = False


@dataclass
class Sentence:
    sent_id: int
    start: int
    end: int
    section: str | None


@dataclass
class Section:
    name: str
    heading_start: int
    heading_end: int
    body_start: int


@dataclass
class Prepared:
    text: str
    tokens: list[Token] = field(default_factory=list)
    sentences: list[Sentence] = field(default_factory=list)
    sections: list[Section] = field(default_factory=list)

    def sentence_of(self, pos: int) -> Sentence | None:
        for s in self.sentences:
            if s.start <= pos < s.end:
                return s
        return None

    def section_at(self, pos: int) -> str | None:
        name = None
        for sec in self.sections:
            if sec.heading_start <= pos:
                name = sec.name
        return name


def _lines(text: str):
    pos = 0
    for line in text.split("\n"):
        yield pos, line
        pos += len(line) + 1


def split_sections(text: str) -> list[Section]:
    """Section markers such as HISTORY / ASSESSMENT / PLAN. They are features, never entities."""
    sections: list[Section] = []
    for pos, line in _lines(text):
        m = INLINE_HEADING_RE.match(line)
        if m:
            colon_end = pos + m.group(0).index(":") + 1
            sections.append(Section(m.group(1).strip(), pos + m.start(1), colon_end, pos + m.end()))
            continue
        m = STANDALONE_HEADING_RE.match(line)
        if m and "." not in line:
            sections.append(Section(m.group(1).strip(), pos + m.start(1), pos + m.end(1), pos + len(line)))
    return sections


def preprocess(text: str) -> Prepared:
    prep = Prepared(text=text)
    prep.sections = split_sections(text)
    heading_spans = [(s.heading_start, s.heading_end) for s in prep.sections]

    line_starts = [p for p, _ in _lines(text)]

    def line_index(pos: int) -> int:
        idx = 0
        for i, ls in enumerate(line_starts):
            if ls <= pos:
                idx = i
        return idx

    prev_line = -1
    for m in TOKEN_RE.finditer(text):
        tok = Token(m.group(), m.start(), m.end())
        tok.in_heading = any(a <= tok.start < b for a, b in heading_spans)
        tok.line_id = line_index(tok.start)
        tok.first_in_line = tok.line_id != prev_line
        prev_line = tok.line_id
        tok.section = prep.section_at(tok.start)
        assert text[tok.start:tok.end] == tok.text  # reversibility invariant
        prep.tokens.append(tok)

    # sentence segmentation: punctuation end, a heading, or a blank/heading line boundary
    sent_id = 0
    sent_start = 0
    sentences: list[Sentence] = []
    n = len(prep.tokens)
    for i, tok in enumerate(prep.tokens):
        tok.sent_id = sent_id
        boundary = False
        if tok.text in SENT_END and not tok.in_heading:
            prev = prep.tokens[i - 1].text.lower() if i else ""
            nxt_start = prep.tokens[i + 1].start if i + 1 < n else len(text)
            gap = text[tok.end:nxt_start]
            if prev not in ABBREVIATIONS and (gap[:1].isspace() or i + 1 == n):
                boundary = True
        if i + 1 < n and tok.in_heading and (
            not prep.tokens[i + 1].in_heading or prep.tokens[i + 1].first_in_line
        ):
            boundary = True  # a heading is its own "sentence"
        if boundary or i + 1 == n:
            first_tok = next(t for t in prep.tokens if t.start >= sent_start)
            sentences.append(Sentence(sent_id, sent_start, tok.end, first_tok.section))
            sent_id += 1
            if i + 1 < n:
                sent_start = prep.tokens[i + 1].start
    prep.sentences = sentences
    # tokens in heading must not leak into following sentence ids: re-assign defensively
    for s in prep.sentences:
        for t in prep.tokens:
            if s.start <= t.start < s.end:
                t.sent_id = s.sent_id
    return prep
