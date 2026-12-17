"""Streamlit review workspace (report section 7.6.1).  Run:  streamlit run app.py

Upload a TXT / digital PDF / printed-scan image (synthetic or authorised text only), inspect the evidence-linked
candidates, record corrections and export. All processing is local; no external API is called.
"""
from __future__ import annotations

import html
import json
from pathlib import Path

import pandas as pd
import streamlit as st

from hdu.ingest import IngestError
from hdu.ocr import ocr_available
from hdu.pipeline import MODES, Pipeline, to_flat_rows
from hdu.review import DECISIONS, EDITABLE, apply_decision, export_reviewed, queue

ROOT = Path(__file__).resolve().parent
COLORS = {"SYMPTOM": "#f4b6b6", "PROBLEM": "#f7d08a", "MEDICATION": "#a9d8b8", "TEST": "#a8c8f0",
          "TREATMENT": "#d3bdf0", "PROCEDURE": "#f2a7d6"}
TAG = {"absent": "abs", "possible": "poss", "conditional": "cond"}

st.set_page_config(page_title="Healthcare Document Understanding", layout="wide")


@st.cache_resource
def get_pipeline(mode: str) -> Pipeline:
    return Pipeline.from_models(mode)


@st.cache_data
def samples() -> dict[str, str]:
    out: dict[str, str] = {}
    fx = ROOT / "data/fixtures/report_examples.json"
    if fx.exists():
        for d in json.loads(fx.read_text()):
            out[f"{d['id']} (report example) — {d['text'][:40]}"] = d["text"]
    for p in sorted((ROOT / "data/synthetic/docs").glob("D0[2-9]*.txt"))[:3] + \
            sorted((ROOT / "data/synthetic/docs").glob("D09*.txt"))[:2]:
        out[f"{p.stem} (synthetic corpus)"] = p.read_text()
    return out


def highlight(page: dict, mentions: list[dict]) -> str:
    text = page["text"]
    ms = sorted([m for m in mentions if m["page_id"] == page["page_id"]], key=lambda m: m["start"])
    out, pos = [], 0
    for m in ms:
        if m["start"] < pos:
            continue
        out.append(html.escape(text[pos:m["start"]]))
        tip = (f"{m['entity_type']} · {m['assertion']} / {m['temporality']} / {m['experiencer']}"
               f" · concept {m['concept_id'] or '—'} · {m['review_status']}")
        if m.get("review_flags"):
            tip += " · FLAGS: " + ", ".join(m["review_flags"])
        style = f"background:{COLORS[m['entity_type']]};padding:1px 3px;border-radius:3px;"
        if m["assertion"] == "absent":
            style += "text-decoration:line-through;"
        if m.get("review_flags"):
            style += "outline:2px dashed #c0392b;"
        tag = TAG.get(m["assertion"], "")
        if m["temporality"] in ("historical", "planned"):
            tag = (tag + " " + m["temporality"][:4]).strip()
        if m["experiencer"] != "patient":
            tag = (tag + " " + m["experiencer"][:3]).strip()
        sup = f"<sup style='font-size:.65em;color:#444'> {tag}</sup>" if tag else ""
        out.append(f"<span title='{html.escape(tip, quote=True)}' style='{style}'>"
                   f"{html.escape(text[m['start']:m['end']])}</span>{sup}")
        pos = m["end"]
    out.append(html.escape(text[pos:]))
    return "<div style='font-family:ui-monospace,monospace;white-space:pre-wrap;line-height:1.9'>" + "".join(out) + "</div>"


# --------------------------------------------------------------------------------------------- UI
st.title("Intelligent Healthcare Document Understanding")
st.caption("Research prototype — evidence-linked CANDIDATE facts for human review. "
           "Synthetic / authorised text only. Not a diagnostic or clinical decision tool.")

with st.sidebar:
    st.header("Input")
    mode = st.selectbox("System variant", MODES, index=3,
                        help="B0 dictionary · B1 CRF · B2 CRF+context · B3 CRF+context+relations+validation")
    up = st.file_uploader("Upload TXT / PDF / image", type=["txt", "pdf", "png", "jpg", "jpeg", "tif", "tiff", "bmp"])
    samp = samples()
    choice = st.selectbox("…or pick a fictional sample", list(samp)) if samp else None
    st.caption(f"OCR engine available: {'yes' if ocr_available() else 'no (digital PDF / TXT only)'}")

doc = None
try:
    pipe = get_pipeline(mode)
    if up is not None:
        key = ("upload", up.name, up.size, mode)
        if st.session_state.get("key") != key:
            st.session_state["doc"] = pipe.process_bytes(up.getvalue(), up.name)
            st.session_state["key"] = key
    elif choice:
        key = ("sample", choice, mode)
        if st.session_state.get("key") != key:
            st.session_state["doc"] = pipe.process_text(samp[choice], choice.split(" ")[0])
            st.session_state["key"] = key
    doc = st.session_state.get("doc")
except IngestError as exc:
    st.error(f"Ingest failed (no text was substituted): {exc}")
except FileNotFoundError:
    st.error("Model files not found. Run `python scripts/generate_data.py && python scripts/train.py` first.")

if doc:
    st.markdown("**Legend:** " + " ".join(
        f"<span style='background:{c};padding:1px 6px;border-radius:3px'>{k}</span>" for k, c in COLORS.items())
        + " &nbsp; <s>struck</s> = absent · dashed outline = flagged for review", unsafe_allow_html=True)
    t_ev, t_m, t_r, t_rev, t_x, t_q = st.tabs(["Evidence", "Mentions", "Relations", "Review", "Export", "Page quality"])

    with t_ev:
        for p in doc["pages"]:
            st.markdown(f"**Page {p['page_id']}** · source: `{p.get('source', 'txt')}`")
            st.markdown(highlight(p, doc["mentions"]), unsafe_allow_html=True)
        if not doc["validation"]["valid"]:
            st.error("Validation problems: " + "; ".join(doc["validation"]["problems"]))
        else:
            st.success("Record passes schema + evidence-offset invariants (structural validity, not clinical correctness).")

    with t_m:
        rows = to_flat_rows(doc)
        st.dataframe(pd.DataFrame(rows).drop(columns=["document_id"], errors="ignore"), width="stretch")

    with t_r:
        mm = {m["mention_id"]: m["mention_text"] for m in doc["mentions"]}
        mm.update({r["reference_id"]: f"“{r['text']}”" for r in doc.get("references", [])})
        if doc["relations"]:
            st.dataframe(pd.DataFrame([{"relation": r["type"], "head": mm.get(r["head"], r["head"]),
                                        "tail": mm.get(r["tail"], r["tail"]),
                                        "evidence": doc["pages"][0]["text"][r["evidence"]["start"]:r["evidence"]["end"]]}
                                       for r in doc["relations"]]), width="stretch")
        else:
            st.info("No supported relations (B3 only; the module abstains when evidence is missing).")
        for f in doc["review_flags"]:
            st.warning(f"{f['type']} → {f['target']}: {f['detail']}")

    with t_rev:
        pending = queue(doc)
        st.write(f"{len(pending)} flagged candidate(s) pending · {sum(m['review_status'] != 'pending' for m in doc['mentions'])} reviewed")
        ids = [m["mention_id"] for m in doc["mentions"]]
        if ids:
            sel = st.selectbox("Mention", ids, format_func=lambda i: next(
                f"{m['mention_id']} · {m['mention_text']} ({m['entity_type']}) {m['review_flags'] or ''}"
                for m in doc["mentions"] if m["mention_id"] == i))
            m = next(x for x in doc["mentions"] if x["mention_id"] == sel)
            st.caption(f"Sentence: {m['evidence']['sentence']}  |  cues: {[c['text'] for c in m['evidence']['cues']] or '—'}")
            decision = st.radio("Decision", DECISIONS, horizontal=True)
            corr = {}
            if decision == "correct":
                for k, opts in EDITABLE.items():
                    v = st.selectbox(k, opts, index=opts.index(m[k]), key=f"c_{sel}_{k}")
                    if v != m[k]:
                        corr[k] = v
            if st.button("Record decision"):
                try:
                    apply_decision(doc, sel, decision, corr)
                    st.success("Recorded with audit event.")
                except ValueError as exc:
                    st.error(str(exc))
        if doc.get("audit"):
            st.subheader("Audit trail")
            st.dataframe(pd.DataFrame(doc["audit"]), width="stretch")

    with t_x:
        st.download_button("Download structured JSON", json.dumps(export_reviewed(doc), indent=2),
                           file_name=f"{doc['document_id']}.json", mime="application/json")
        st.download_button("Download flat CSV", pd.DataFrame(to_flat_rows(doc)).to_csv(index=False),
                           file_name=f"{doc['document_id']}.csv", mime="text/csv")

    with t_q:
        for p in doc["pages"]:
            st.json({"page": p["page_id"], "source": p.get("source"), "quality": p.get("quality")})
else:
    st.info("Pick a sample or upload a document in the sidebar.")
