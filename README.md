# Intelligent Healthcare Document Understanding & Clinical Information Extraction

> **Research prototype — not a clinical tool.** It runs on *fictional / authorised* text and produces
> evidence-linked **candidate** facts for human review. It does not diagnose, recommend treatment, or update records.

Repository: https://github.com/Sugaaflex/healthcare-doc-understanding

Statistical-NLP micro-project (M.Tech Sem I, Shah & Anchor Kutchhi Engineering College). Author: Chirag Mithilesh Varma
(126MTCM1001) · Guide: Dr. Shashikant Radke.
This repository implements the design from the Stage-3 report and **measures** what the report left as pending.

![app](docs/img/app_evidence.png)

## What it does

`TXT / digital PDF / scanned image` → **ingest + OCR** → **preprocess** (reversible token offsets, sections) →
**CRF entity tagger (BIO)** → **context** (assertion · temporality · experiencer) → **relations + restricted coreference** →
**terminology + validation** → **review queue** → versioned **JSON / CSV** export.

```
No fever. Cough persists. Paracetamol was given for headache.
  fever[3:8]  SYMPTOM  absent/current/patient
  Cough[10:15] SYMPTOM present/current/patient
  Paracetamol[26:37] MEDICATION     headache[52:60] SYMPTOM
  treated_by(headache -> Paracetamol)      # exactly the worked example of report §7.5
```

| Variant | Entity recognition | Context | Relations / validation |
|---|---|---|---|
| B0 | exact dictionary (built from **train** annotations only) | default | – |
| B1 | linear-chain CRF | default | – |
| B2 | CRF | scoped rules | – |
| B3 | CRF | scoped rules | relations, coreference, DEMO terminology, schema validation, review flags |

## Quick start

```bash
pip install -r requirements.txt            # + `apt install tesseract-ocr` for scans
python scripts/generate_data.py            # 120 synthetic docs, gold labels, frozen split manifest
python scripts/train.py                    # train on TRAIN, choose c1/c2 on DEV, save models/
python scripts/evaluate.py --split test    # writes results/ (metrics.json, summary.md, errors.csv, charts)
python -m pytest -q                        # 88 tests incl. every worked example from report ch. 6-8
streamlit run app.py                       # review workspace
python scripts/extract.py note.txt --json out.json --csv out.csv
```

## Layout

| Path | Role (report module) |
|---|---|
| `hdu/ingest.py`, `ocr.py` | ingestion, page boxes, quality gate (`ingest.py` / `ocr.py`) |
| `hdu/preprocess.py` | reversible token map, sentences, sections |
| `hdu/ner.py`, `scripts/train.py` | dictionary baseline, CRF, BIO decode (`ner.py` / `train.py`) |
| `hdu/context.py`, `hdu/relations.py` | scoped context, coreference, typed relations |
| `hdu/normalize.py`, `hdu/schema.py` | DEMO terminology, JSON Schema + invariants |
| `hdu/pipeline.py`, `hdu/review.py`, `app.py` | B0–B3 pipeline, audit trail, Streamlit UI |
| `hdu/evaluate.py`, `scripts/evaluate.py` | metrics, oracle mode, OCR, runtime, error taxonomy |
| `hdu/synth.py`, `hdu/scansim.py` | corpus generator, PDF/scan renderer |
| `data/` , `models/`, `results/` | corpus + manifest, frozen model + run manifest, measured outputs |

## Measured results (frozen test split, 20 documents)

Reference labels are **project-authored synthetic labels**, and the test split holds out *whole template families*
(new phrasing, headings, layout) plus ~35 % never-seen vocabulary. Numbers describe fictional documents only.
Full tables: [`results/test/summary.md`](results/test/summary.md) · dev: [`results/dev/summary.md`](results/dev/summary.md).

| System | Strict micro-F1 (95 % doc-bootstrap CI) | Context accuracy | End-to-end fact recall |
|---|---|---|---|
| B0 dictionary | 94.2 % (92.4–95.9) | 53.5 % | 47.6 % |
| B1 CRF | 91.4 % (89.1–93.4) | 52.9 % | 48.1 % |
| B2 CRF + context | 91.4 % | **92.7 %** | **84.3 %** |
| B3 + relations/validation | 91.4 % | 92.7 % | 84.3 % |

Honest reading of the hypotheses:

* **H1 (CRF beats dictionary on held-out phrasing) — not supported here.** The CRF recovers more novel terms
  (recall 91.0 vs 89.0 %) but 15 of its 17 false positives are one unseen phrase ("This symptom *is ongoing*" → `ongoing`
  tagged SYMPTOM). The dictionary never over-fires but cannot see unseen terms. CIs overlap-adjacent; n = 20 documents.
* **H2 (context rules improve complete facts) — supported on this corpus.** Context accuracy 53 → 93 %, end-to-end fact
  recall 48 → 84 %, absent→present (meaning-reversing) errors 14 → 0.
* **H3 (OCR degradation increases errors) — weakly supported.** Digital PDF / clean scan: CER 0 %, text-level entity F1
  90.0 / 91.3 %; degraded scan: CER 2.8 %, WER 9.5 %, F1 87.9 %.
* **Relations:** 100 % precision in oracle mode but 63.6 % recall on test: every test-family `reveals` sentence uses the verb
  *identified*, which is not in the hand-written verb lexicon (0/15). The rules were written from train/dev phrasing and the test
  split was scored once, **not** patched afterwards — this is the report's "maintenance burden" limitation made measurable.
* Structural validity: **0** invalid exports (offset, endpoint, type-constraint invariants). Latency ≈ 3 ms/doc on CPU, 181 MB peak RSS.
* Review: B3 flags route 17 of 31 errors to a reviewer while accepted-candidate error rate falls 14.9 % → 7.3 % at 91.8 % coverage.

## Honest limitations

Synthetic, template-generated notes (some clinically silly pairings, e.g. a drug for an unrelated symptom — irrelevant to the NLP
task); labels are not clinician-adjudicated; DEMO concept ids are fictional (not SNOMED/ICD); English printed text only; 20-document test
set ⇒ wide intervals; rule cue lexicons were written by the author who also designed the templates, so the test split is held-out for the CRF
but not blind for the rules; the optional B4 transformer comparator is **not** implemented. The earliest corpus draft lacked MEDICATION and
coreference cases in the test split; the generator was then stratified so every split covers every class and relation type (a design fix made
before the reported run). Real-world use would require expert annotation, licensed terminologies, and clinical validation.

## Reproducibility

Seeded generator, SHA-256 split hash in `data/synthetic/split_manifest.json`, model hash + library versions in `models/run_manifest.json`,
CI (`.github/workflows/ci.yml`) regenerates, retrains and tests from scratch. License: MIT.
