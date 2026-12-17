// Build the 6-slide deck.  GITHUB_URL=https://github.com/<user>/<repo> node docs/build_deck.js
const pptxgen = require("pptxgenjs");
const path = require("path");
const { applyTheme } = require("/mnt/skills/public/pptx/scripts/apply_theme.js");

const GITHUB = process.env.GITHUB_URL || "https://github.com/<your-username>/healthcare-doc-understanding";
const OUT = path.join(__dirname, "Intelligent_Healthcare_Document_Understanding.pptx");
const IMG = path.join(__dirname, "img", "app_crop.png");

const THEME = { name: "Clinical NLP", headFontFace: "Calibri", bodyFontFace: "Calibri",
  colors: { dk1: "1E2A36", lt1: "FFFFFF", dk2: "123A5C", lt2: "EEF3F8", accent1: "2F6F9F", accent2: "2A9D8F",
            accent3: "D98E04", accent4: "C0392B", accent5: "7A8CA0", accent6: "5B8DB8", hlink: "2F6F9F", folHlink: "7A8CA0" } };
const NAVY = "123A5C", BLUE = "2F6F9F", TEAL = "2A9D8F", AMBER = "D98E04", INK = "1E2A36", MUTED = "5A6B7B",
      PALE = "EEF3F8", LINE = "CBD6E2", WHITE = "FFFFFF", RED = "C0392B";

const pres = new pptxgen();
pres.layout = "LAYOUT_16x9"; // 10 x 5.625 in
pres.title = "Intelligent Healthcare Document Understanding and Clinical Information Extraction System";
pres.author = "Chirag Mithilesh Varma";
pres.theme = { headFontFace: "Calibri", bodyFontFace: "Calibri" };

const F = "Calibri";
function header(s, title, kicker, n) {
  s.background = { color: WHITE };
  s.addShape(pres.shapes.RECTANGLE, { x: 0, y: 0, w: 10, h: 0.08, fill: { color: NAVY }, line: { color: NAVY, width: 0 } });
  s.addText(kicker.toUpperCase(), { x: 0.45, y: 0.2, w: 7, h: 0.22, fontFace: F, fontSize: 10, bold: true, color: TEAL, charSpacing: 2, margin: 0, isTextBox: true });
  s.addText(title, { x: 0.45, y: 0.42, w: 9.1, h: 0.5, fontFace: F, fontSize: 24, bold: true, color: NAVY, margin: 0, isTextBox: true });
  s.addText(`${n} / 6`, { x: 8.6, y: 5.3, w: 0.95, h: 0.22, fontFace: F, fontSize: 9, color: MUTED, align: "right", margin: 0, isTextBox: true });
  s.addText("Intelligent Healthcare Document Understanding · SLA Micro-Project · SAKEC", { x: 0.45, y: 5.3, w: 7, h: 0.22, fontFace: F, fontSize: 9, color: MUTED, margin: 0, isTextBox: true });
}
const hcell = (t) => ({ text: t, options: { bold: true, color: WHITE, fill: { color: NAVY }, fontFace: F, fontSize: 10, valign: "middle" } });
const cell = (t, o = {}) => ({ text: t, options: Object.assign({ fontFace: F, fontSize: 9.5, color: INK, valign: "middle" }, o) });

// ---------------------------------------------------------------- 1 Title
{
  const s = pres.addSlide();
  s.background = { color: NAVY };
  s.addShape(pres.shapes.RECTANGLE, { x: 0, y: 0, w: 0.18, h: 5.625, fill: { color: TEAL }, line: { color: TEAL, width: 0 } });
  s.addText("STATISTICAL NLP · SLA MICRO-PROJECT STAGE 3", { x: 0.6, y: 0.45, w: 5.2, h: 0.25, fontFace: F, fontSize: 10, bold: true, color: "8FD3CB", charSpacing: 2, margin: 0, isTextBox: true });
  s.addText("Intelligent Healthcare Document Understanding and Clinical Information Extraction System",
    { x: 0.6, y: 0.85, w: 5.2, h: 1.7, fontFace: F, fontSize: 28, bold: true, color: WHITE, margin: 0, valign: "top", isTextBox: true });
  s.addText([
    { text: "Chirag Mithilesh Varma", options: { bold: true, breakLine: true } },
    { text: "PRN 126MTCM1001 · First Year M.Tech, Semester I", options: { breakLine: true } },
    { text: "Guide: Dr. Shashikant Radke", options: { breakLine: true } },
    { text: "Dept. of Computer Engineering, Shah & Anchor Kutchhi Engineering College, Mumbai · 2026-27" } ],
    { x: 0.6, y: 2.85, w: 5.2, h: 1.1, fontFace: F, fontSize: 12, color: "DCE6F0", margin: 0, valign: "top", paraSpaceAfter: 3, isTextBox: true });
  // input -> output card
  s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x: 6.1, y: 0.85, w: 3.4, h: 3.1, rectRadius: 0.08, fill: { color: WHITE }, line: { color: WHITE, width: 0 } });
  s.addText("FROM TEXT TO EVIDENCE-LINKED FACTS", { x: 6.3, y: 0.98, w: 3.0, h: 0.22, fontFace: F, fontSize: 9, bold: true, color: TEAL, charSpacing: 1, margin: 0, isTextBox: true });
  s.addText("No fever. Cough persists.\nParacetamol was given for headache.", { x: 6.3, y: 1.25, w: 3.0, h: 0.62, fontFace: "Consolas", fontSize: 10.5, color: INK, fill: { color: PALE }, margin: 6, isTextBox: true });
  s.addText("▼", { x: 7.5, y: 1.88, w: 0.6, h: 0.22, fontFace: F, fontSize: 12, color: BLUE, align: "center", margin: 0, isTextBox: true });
  const rows = [["fever", "SYMPTOM", "absent"], ["Cough", "SYMPTOM", "present"], ["Paracetamol", "MEDICATION", "present"], ["headache", "SYMPTOM", "present"]];
  s.addTable([[hcell("Mention"), hcell("Class"), hcell("Assertion")]].concat(rows.map(r => r.map((t, i) => cell(t, { fontSize: 9.5, bold: i === 2 && t === "absent", color: i === 2 && t === "absent" ? RED : INK })))),
    { x: 6.3, y: 2.12, w: 3.0, colW: [1.0, 1.05, 0.95], rowH: 0.24, border: { type: "solid", pt: 0.5, color: LINE } });
  s.addText("treated_by(headache → Paracetamol) · every fact keeps page + character offsets", { x: 6.3, y: 3.5, w: 3.0, h: 0.34, fontFace: F, fontSize: 9, italic: true, color: MUTED, margin: 0, isTextBox: true });
  // github bar
  s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x: 0.6, y: 4.45, w: 8.9, h: 0.62, rectRadius: 0.06, fill: { color: "0D2B45" }, line: { color: TEAL, width: 1.25 } });
  s.addText("GitHub", { x: 0.8, y: 4.45, w: 0.9, h: 0.62, fontFace: F, fontSize: 13, bold: true, color: "8FD3CB", valign: "middle", margin: 0, isTextBox: true });
  s.addText(GITHUB, { x: 1.75, y: 4.45, w: 7.6, h: 0.62, fontFace: F, fontSize: 14, bold: true, color: WHITE, underline: { style: "sng", color: "8FD3CB" }, hyperlink: { url: GITHUB, tooltip: "Open the project repository" }, valign: "middle", margin: 0, isTextBox: true });
  s.addText("Working prototype · 88 automated tests · research use on fictional documents only — not a clinical tool", { x: 0.6, y: 5.15, w: 8.9, h: 0.25, fontFace: F, fontSize: 9, color: "9DB4C9", margin: 0, isTextBox: true });
  s.addNotes("Opening: the project turns unstructured clinical-style documents into structured candidate facts while preserving evidence. The example on the right is the report's own D01 worked example and is reproduced exactly by the code in the GitHub repository (offsets 3:8, 10:15, 26:37, 52:60). Emphasise: research prototype on synthetic documents, not a clinical product.");
}

// ---------------------------------------------------------------- 2 Problem / Objectives / Requirements
{
  const s = pres.addSlide();
  header(s, "Problem, objectives and requirements", "Problem identification", 2);
  const colY = 1.05, colH = 4.1;
  const col = (x, w, title, color) => {
    s.addShape(pres.shapes.RECTANGLE, { x, y: colY, w, h: colH, fill: { color: PALE }, line: { color: LINE, width: 0.75 } });
    s.addShape(pres.shapes.RECTANGLE, { x, y: colY, w, h: 0.06, fill: { color }, line: { color, width: 0 } });
    s.addText(title, { x: x + 0.15, y: colY + 0.14, w: w - 0.3, h: 0.28, fontFace: F, fontSize: 13, bold: true, color: NAVY, margin: 0, isTextBox: true });
  };
  col(0.45, 3.0, "Problem identified", RED);
  s.addText([
    { text: "A keyword hit is not a fact: ", options: { bold: true } }, { text: "“fever” in “No fever” means the opposite.", options: { breakLine: true } },
    { text: "Context is lost ", options: { bold: true } }, { text: "(negation, history, family, plan) when NER output is a flat term list.", options: { breakLine: true } },
    { text: "Scans & layouts corrupt text, ", options: { bold: true } }, { text: "so OCR error silently becomes extraction error.", options: { breakLine: true } },
    { text: "Annotated records are scarce and privacy-bound; ", options: { bold: true } }, { text: "heavy LLMs are costly and hard to audit.", options: { breakLine: true } },
    { text: "No provenance: ", options: { bold: true } }, { text: "outputs can’t be traced to a page and span." } ],
    { x: 0.6, y: 1.5, w: 2.75, h: 2.45, fontFace: F, fontSize: 10.5, color: INK, bullet: { indent: 12 }, paraSpaceAfter: 5, valign: "top", margin: 0, isTextBox: true });
  s.addShape(pres.shapes.RECTANGLE, { x: 0.6, y: 4.0, w: 2.75, h: 1.05, fill: { color: WHITE }, line: { color: BLUE, width: 1 } });
  s.addText([{ text: "Research question  ", options: { bold: true, color: BLUE } },
    { text: "Under grouped held-out evaluation, how does a context-aware statistical pipeline compare with a dictionary baseline and a context-free tagger in entity accuracy, assertion fidelity and complete-fact correctness?" }],
    { x: 0.68, y: 4.03, w: 2.6, h: 1.0, fontFace: F, fontSize: 8.5, color: INK, valign: "middle", margin: 0, isTextBox: true });

  col(3.6, 2.9, "Objectives & hypotheses", TEAL);
  const objs = [["O1", "Evidence-preserving ingestion — page, offsets, OCR boxes"], ["O2", "Statistical extraction — BIO/CRF + class-level scores"],
    ["O3", "Context & relations — scoped qualifiers, restricted coreference"], ["O4", "Structured export — versioned JSON/CSV + review flags"], ["O5", "Reproducible evaluation — frozen split, metrics, errors"]];
  objs.forEach((o, i) => {
    const y = 1.5 + i * 0.5;
    s.addShape(pres.shapes.OVAL, { x: 3.75, y: y + 0.04, w: 0.36, h: 0.36, fill: { color: TEAL }, line: { color: TEAL, width: 0 } });
    s.addText(o[0], { x: 3.75, y: y + 0.04, w: 0.36, h: 0.36, fontFace: F, fontSize: 9.5, bold: true, color: WHITE, align: "center", valign: "middle", margin: 0, isTextBox: true });
    s.addText(o[1], { x: 4.2, y, w: 2.2, h: 0.44, fontFace: F, fontSize: 9.8, color: INK, valign: "middle", margin: 0, isTextBox: true });
  });
  s.addText([{ text: "H1 ", options: { bold: true, color: TEAL } }, { text: "CRF improves boundaries over dictionary matching", options: { breakLine: true } },
    { text: "H2 ", options: { bold: true, color: TEAL } }, { text: "Context rules improve complete-fact correctness", options: { breakLine: true } },
    { text: "H3 ", options: { bold: true, color: TEAL } }, { text: "OCR degradation increases extraction errors" }],
    { x: 3.75, y: 4.1, w: 2.65, h: 0.95, fontFace: F, fontSize: 9.5, color: INK, paraSpaceAfter: 3, valign: "top", margin: 0, isTextBox: true });

  col(6.65, 2.9, "Requirements", AMBER);
  const req = [["Traceability", "raw offsets + page ID"], ["Context fidelity", "assertion · time · experiencer"], ["Structured reuse", "versioned JSON schema + CSV"],
    ["Resource-feasible", "CPU-first CRF + rules, 8 GB RAM"], ["Robustness", "separate OCR vs text tests"], ["Human review", "flag uncertainty, audit trail"], ["Privacy", "synthetic data, local only"]];
  s.addTable(req.map(r => [cell(r[0], { bold: true, fontSize: 9.3 }), cell(r[1], { fontSize: 9.3 })]),
    { x: 6.8, y: 1.5, w: 2.6, colW: [1.05, 1.55], rowH: 0.36, border: { type: "solid", pt: 0.5, color: LINE }, fill: { color: WHITE } });
  s.addText("Non-goals: diagnosis, treatment advice, real-patient deployment, autonomous record updates.", { x: 6.8, y: 4.22, w: 2.6, h: 0.8, fontFace: F, fontSize: 9, italic: true, color: MUTED, valign: "top", margin: 0, isTextBox: true });
  s.addNotes("Problem: entity recognition alone is insufficient. Objectives O1-O5 come directly from section 5.1 of the report; hypotheses H1-H3 are testable, not established. Requirements are derived from research needs (table 2.1). Non-goals keep the scope safe.");
}

// ---------------------------------------------------------------- 3 Literature survey
{
  const s = pres.addSlide();
  header(s, "Literature survey: recent work and what we take from it", "Literature survey", 3);
  const rows = [
    ["Hu et al., 2026\nJAMIA", "BERT vs instruction-tuned LLaMA for clinical entity & relation extraction (1,588 notes)", "Treat an encoder as a separate comparator on the same split, with documented compute"],
    ["Lopez et al. (CLEAR), 2025\nnpj Digit. Med.", "Clinical-entity-augmented retrieval of relevant passages for extraction", "Constrain evidence windows by sentence/section — inspectable, no generator"],
    ["Tu & Hsu, 2025\nDiagnostics", "Layout-aware multitask model: field recognition + relations in medical document images", "Keep page boxes; test label–value association independently of OCR"],
    ["Eryılmaz et al., 2026\nJ. Med. Internet Res.", "LLM extraction from synthetic discharge letters derived from FHIR data", "Pair generated text with known reference records; real-data claims need separate validation"],
    ["Lainsa et al. (MedDocSynth), 2026\nJMIR Med. Inform.", "Synthetic clinical documents generated to develop and validate OCR", "Render controlled pages from known text, then degrade — measurable CER/WER"]];
  s.addTable([[hcell("Recent study (2025–26)"), hcell("Method / contribution"), hcell("What this project adopts")]].concat(
    rows.map((r, i) => [cell(r[0], { bold: true, fontSize: 9, fill: { color: i % 2 ? WHITE : PALE } }), cell(r[1], { fontSize: 9, fill: { color: i % 2 ? WHITE : PALE } }), cell(r[2], { fontSize: 9, fill: { color: i % 2 ? WHITE : PALE } })])),
    { x: 0.45, y: 1.05, w: 9.1, colW: [2.2, 3.4, 3.5], rowH: [0.3, 0.55, 0.55, 0.55, 0.55, 0.55], border: { type: "solid", pt: 0.5, color: LINE } });
  s.addText("Foundational work that shaped the design", { x: 0.45, y: 4.2, w: 6, h: 0.25, fontFace: F, fontSize: 11, bold: true, color: NAVY, margin: 0, isTextBox: true });
  const chips = [["i2b2/VA 2010", "concept / assertion / relation split"], ["ConText", "trigger-based negation / experiencer / time"], ["CRF (Lafferty)", "joint sequence labelling"],
    ["BioBERT · ClinicalBERT", "optional encoder comparator"], ["LayoutLMv3", "layout-aware future work"], ["MedCAT", "versioned concept linking"]];
  chips.forEach((c, i) => {
    const x = 0.45 + (i % 3) * 3.05, y = 4.5 + Math.floor(i / 3) * 0.38;
    s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y, w: 2.95, h: 0.33, rectRadius: 0.05, fill: { color: PALE }, line: { color: LINE, width: 0.5 } });
    s.addText([{ text: c[0] + "  ", options: { bold: true, color: BLUE } }, { text: c[1], options: { color: INK } }], { x: x + 0.08, y, w: 2.8, h: 0.33, fontFace: F, fontSize: 8.3, valign: "middle", margin: 0, isTextBox: true });
  });
  s.addNotes("Five recent papers (2025-2026) plus foundational work. The review is selective, not exhaustive. Published scores motivate design choices only; none is transferred as a performance claim for our corpus. References [1]-[25] are in the Stage 3 report.");
}

// ---------------------------------------------------------------- 4 Comparison and gap
{
  const s = pres.addSlide();
  header(s, "Comparison of approaches and the research gap", "Comparative synthesis", 4);
  const rows = [
    ["Hu et al. 2026", "BERT / LLaMA", "Common benchmark, compute reporting", "LLM superiority"],
    ["CLEAR 2025", "Entity-guided retrieval", "Evidence window", "Retrieval accuracy"],
    ["Tu & Hsu 2025", "OCR + KIE + relations", "Geometry & field links", "Transfer to our forms"],
    ["Eryılmaz 2026", "FHIR-derived supervision", "Paired reference data", "Clinical readiness"],
    ["MedDocSynth 2026", "Synthetic document images", "Controlled OCR cases", "Language transfer"],
    ["LayoutLMv3 2022", "Multimodal encoder", "Optional layout comparator", "Clinical accuracy"],
    ["MedCAT 2021", "Concept recognition / linking", "Versioned candidate mapping", "Verified clinical codes"]];
  const body = rows.map((r, i) => r.map((t, j) => cell(t, { fontSize: 9, bold: j === 0, fill: { color: i % 2 ? WHITE : PALE } })));
  body.push(["This project (B0–B3)", "CRF + scoped context + relations + validation, CPU-only", "Integrates all adopted ideas; each component isolated and measured", "Any clinical claim; real-record generalisation"].map((t, j) => cell(t, { fontSize: 9, bold: true, color: WHITE, fill: { color: TEAL } })));
  s.addTable([[hcell("Study"), hcell("Primary method"), hcell("Adopted idea"), hcell("Deliberately not assumed")]].concat(body),
    { x: 0.45, y: 1.05, w: 9.1, colW: [1.7, 2.6, 2.7, 2.1], rowH: [0.3, 0.3, 0.3, 0.3, 0.3, 0.3, 0.3, 0.3, 0.46], border: { type: "solid", pt: 0.5, color: LINE } });
  s.addShape(pres.shapes.RECTANGLE, { x: 0.45, y: 4.2, w: 0.07, h: 0.95, fill: { color: AMBER }, line: { color: AMBER, width: 0 } });
  s.addText([{ text: "Research gap  ", options: { bold: true, color: AMBER } },
    { text: "The literature supports each component separately, but not their joint behaviour in a constrained, auditable system. The contribution is an integration and evaluation exercise: ", options: { color: INK } },
    { text: "isolate every component (B0 → B3) and measure how it changes extraction errors under fixed, grouped held-out conditions.", options: { bold: true, color: INK } }],
    { x: 0.65, y: 4.2, w: 8.9, h: 0.95, fontFace: F, fontSize: 11, valign: "middle", margin: 0, isTextBox: true });
  s.addNotes("This reproduces the comparative table from section 3.6 and adds a final row for this project. Point out the 'not assumed' column: we adopt ideas, not published numbers. The gap is integration + measurement, not a new model.");
}

// ---------------------------------------------------------------- 5 Architecture & workflow
{
  const s = pres.addSlide();
  header(s, "System architecture and workflow", "Architecture", 5);
  const stages = [
    ["1 Authorized input", "TXT · digital PDF · printed scan"], ["2 Ingestion + OCR", "PyMuPDF / Tesseract · page boxes · quality gate"],
    ["3 Preprocess", "reversible token offsets · sections · sentences"], ["4 Entity tagger", "BIO linear-chain CRF · Viterbi (13 labels)"],
    ["5 Context", "assertion · temporality · experiencer (scoped cues)"], ["6 Relations + coref", "treated_by · investigated_by · reveals · corefers_to"],
    ["7 Terminology + validation", "DEMO concepts · span / schema / type checks"], ["8 Review + export", "accept / reject / correct · audit · JSON / CSV"]];
  const bw = 2.05, bh = 0.78, gx = 0.3, x0 = 0.45;
  stages.forEach((st, i) => {
    const r = Math.floor(i / 4), c = i % 4;
    const x = x0 + (r === 0 ? c : 3 - c) * (bw + gx), y = 1.1 + r * 1.2;
    s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y, w: bw, h: bh, rectRadius: 0.06, fill: { color: i === 3 ? NAVY : PALE }, line: { color: i === 3 ? NAVY : BLUE, width: 1 } });
    s.addText([{ text: st[0], options: { bold: true, fontSize: 10.5, color: i === 3 ? WHITE : NAVY, breakLine: true } }, { text: st[1], options: { fontSize: 8.5, color: i === 3 ? "DCE6F0" : INK } }],
      { x: x + 0.06, y, w: bw - 0.12, h: bh, fontFace: F, valign: "middle", align: "center", margin: 0, isTextBox: true });
    if (r === 0 && c < 3) s.addShape(pres.shapes.LINE, { x: x + bw, y: y + bh / 2, w: gx, h: 0, line: { color: BLUE, width: 1.75, endArrowType: "triangle" } });
    if (r === 1 && c < 3) s.addShape(pres.shapes.LINE, { x: x, y: y + bh / 2, w: -gx, h: 0, line: { color: BLUE, width: 1.75, endArrowType: "triangle" }, flipH: true });
  });
  s.addShape(pres.shapes.LINE, { x: x0 + 3 * (bw + gx) + bw / 2, y: 1.1 + bh, w: 0, h: 0.42, line: { color: BLUE, width: 1.75, endArrowType: "triangle" } });
  // evaluation workflow
  s.addText("Experimental workflow (grouped held-out evaluation)", { x: 0.45, y: 3.5, w: 6, h: 0.25, fontFace: F, fontSize: 11, bold: true, color: NAVY, margin: 0, isTextBox: true });
  const wf = ["120 synthetic docs\n4 genres × 6 families × 5", "Split by family\n80 / 20 / 20", "Tune on dev\nfreeze rules + CRF", "Score test once\nB0 · B1 · B2 · B3", "Error analysis\nCER/WER · review"];
  wf.forEach((t, i) => {
    const x = 0.45 + i * 1.84;
    s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y: 3.82, w: 1.6, h: 0.62, rectRadius: 0.05, fill: { color: i === 3 ? TEAL : WHITE }, line: { color: TEAL, width: 1 } });
    s.addText(t, { x, y: 3.82, w: 1.6, h: 0.62, fontFace: F, fontSize: 8.8, color: i === 3 ? WHITE : INK, bold: i === 3, align: "center", valign: "middle", margin: 2, isTextBox: true });
    if (i < 4) s.addShape(pres.shapes.LINE, { x: x + 1.6, y: 4.13, w: 0.24, h: 0, line: { color: TEAL, width: 1.5, endArrowType: "triangle" } });
  });
  s.addText([{ text: "Variants  ", options: { bold: true, color: NAVY } },
    { text: "B0 exact dictionary · B1 CRF · B2 CRF + context · B3 + relations/coreference/validation  —  same gold labels, same split, oracle mode (gold mentions) separates upstream from downstream errors.", options: { color: INK } }],
    { x: 0.45, y: 4.62, w: 9.1, h: 0.55, fontFace: F, fontSize: 10, valign: "top", margin: 0, isTextBox: true });
  s.addNotes("Top: end-to-end architecture from Fig. 1 of the report, with the CRF highlighted. Bottom: the grouped evaluation protocol (Fig. 4). Each module takes a versioned input and returns an explicit output or error, so the harness can swap an upstream component for gold annotations (oracle mode) and measure downstream performance independently.");
}

// ---------------------------------------------------------------- 6 Implementation, results, GitHub
{
  const s = pres.addSlide();
  header(s, "Working implementation and measured results", "Implementation · results", 6);
  const labels = ["Entity F1 (strict)", "Context accuracy", "End-to-end fact recall"];
  const series = [["B0 dictionary", [94.2, 53.5, 47.6]], ["B1 CRF", [91.4, 52.9, 48.1]], ["B2 + context", [91.4, 92.7, 84.3]], ["B3 + relations", [91.4, 92.7, 84.3]]];
  s.addChart(pres.charts.BAR, series.map(x => ({ name: x[0], labels, values: x[1] })), {
    x: 0.35, y: 1.0, w: 5.5, h: 2.95, barDir: "col", barGrouping: "clustered", chartColors: ["9AA5B1", "5B8DB8", "2A9D8F", NAVY],
    showValue: true, dataLabelFontSize: 7.5, dataLabelFormatCode: "0", dataLabelColor: INK, dataLabelPosition: "outEnd",
    catAxisLabelFontSize: 9, catAxisLabelColor: INK, valAxisLabelFontSize: 8, valAxisLabelColor: MUTED, valAxisMaxVal: 110, valAxisMinVal: 0, valAxisMajorUnit: 25,
    valGridLine: { color: "E3EAF1", size: 0.5 }, catGridLine: { style: "none" }, showLegend: true, legendPos: "b", legendFontSize: 8.5, legendColor: INK,
    showTitle: true, title: "Frozen test split, 20 synthetic documents (%)", titleFontSize: 10, titleColor: NAVY, catAxisLabelFontFace: "+mn-lt", valAxisLabelFontFace: "+mn-lt" });
  s.addText([
    { text: "Context rules lift complete-fact recall 48 → 84 %", options: { bold: true, breakLine: true } },
    { text: "and remove all 14 meaning-reversing absent→present errors.", options: { breakLine: true } },
    { text: "H1 not supported: ", options: { bold: true } }, { text: "CRF (91.4 %) trails dictionary (94.2 %) — one unseen phrase (“is ongoing”) caused 15 of 17 false positives.", options: { breakLine: true } },
    { text: "Relations: 100 % precision, 64 % recall (oracle) — a missing cue verb, i.e. rule-maintenance cost.", options: {} } ],
    { x: 0.45, y: 4.0, w: 5.4, h: 1.2, fontFace: F, fontSize: 9.3, color: INK, valign: "top", margin: 0, paraSpaceAfter: 2, isTextBox: true });

  s.addImage({ path: IMG, x: 6.05, y: 1.05, w: 3.5, h: 1.13, sizing: { type: "contain", w: 3.5, h: 1.13 } });
  s.addShape(pres.shapes.RECTANGLE, { x: 6.05, y: 1.05, w: 3.5, h: 1.13, fill: { color: WHITE, transparency: 100 }, line: { color: LINE, width: 0.75 } });
  s.addText("Streamlit review workspace: evidence highlighting, flags, audit trail, export", { x: 6.05, y: 2.22, w: 3.5, h: 0.3, fontFace: F, fontSize: 8, italic: true, color: MUTED, margin: 0, isTextBox: true });
  const stats = [["120", "synthetic docs"], ["88", "tests passing"], ["~3 ms", "per doc, CPU"], ["0", "invalid exports"]];
  stats.forEach((st, i) => {
    const x = 6.05 + i * 0.88;
    s.addText([{ text: st[0], options: { bold: true, fontSize: 14, color: NAVY, breakLine: true } }, { text: st[1], options: { fontSize: 7.5, color: MUTED } }],
      { x, y: 2.6, w: 0.84, h: 0.55, fontFace: F, align: "center", valign: "middle", margin: 0, fill: { color: PALE }, isTextBox: true });
  });
  s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x: 6.05, y: 3.35, w: 3.5, h: 1.82, rectRadius: 0.06, fill: { color: NAVY }, line: { color: NAVY, width: 0 } });
  s.addText("CODE · DATA · MODELS · TESTS · CI", { x: 6.2, y: 3.42, w: 3.2, h: 0.2, fontFace: F, fontSize: 8, bold: true, color: "8FD3CB", charSpacing: 1.5, margin: 0, isTextBox: true });
  s.addText(GITHUB.replace("https://", ""), { x: 6.2, y: 3.64, w: 3.25, h: 0.5, fontFace: F, fontSize: 9.5, bold: true, color: WHITE, underline: { style: "sng", color: "8FD3CB" }, hyperlink: { url: GITHUB, tooltip: "Open the project repository" }, valign: "middle", margin: 0, isTextBox: true });
  s.addText("python scripts/generate_data.py\npython scripts/train.py\npython scripts/evaluate.py --split test\nstreamlit run app.py", { x: 6.2, y: 4.2, w: 3.25, h: 0.88, fontFace: "Consolas", fontSize: 8.5, color: "DCE6F0", valign: "middle", margin: 0, isTextBox: true });
  s.addNotes("The numbers are measured by scripts/evaluate.py in the repository on a frozen 20-document test split of synthetic, project-authored labels with whole template families held out. They are NOT clinical performance. Be upfront: the CRF did not beat the dictionary on strict F1 (H1 not supported); context rules clearly help (H2 supported); OCR degradation had a small effect (CER 2.8 % on degraded scans, entity F1 90.0 -> 87.9, H3 weakly supported). Full tables: results/test/summary.md. Reproduce with: pip install -r requirements.txt; python scripts/generate_data.py; python scripts/train.py; python scripts/evaluate.py --split test.");
}

(async () => {
  await pres.writeFile({ fileName: OUT });
  await applyTheme(OUT, THEME);
  console.log("wrote", OUT, "| link:", GITHUB);
})();
