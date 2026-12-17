# Evaluation results (test split, 20 documents)

> Synthetic, project-authored reference labels. These numbers describe behaviour on *fictional* template-held-out documents only — **not** clinical performance.

## Entity extraction (strict span + class)

| System | Micro P | Micro R | Micro F1 | 95% CI (doc bootstrap) | Macro F1 | Relaxed F1 | Illegal BIO repaired |
|---|---|---|---|---|---|---|---|
| B0 | 100.0% | 89.0% | 94.2% | 92.4%–95.9% | 95.9% | 94.2% | 0 |
| B1 | 91.8% | 91.0% | 91.4% | 89.1%–93.4% | 94.5% | 91.9% | 0 |
| B2 | 91.8% | 91.0% | 91.4% | 89.1%–93.4% | 94.5% | 91.9% | 0 |
| B3 | 91.8% | 91.0% | 91.4% | 89.1%–93.4% | 94.5% | 91.9% | 0 |

## Per-class strict F1

| System | SYMPTOM | PROBLEM | MEDICATION | TEST | TREATMENT | PROCEDURE |
|---|---|---|---|---|---|---|
| B0 | 97.6% (n=64) | 90.8% (n=71) | 100.0% (n=10) | 92.5% (n=50) | 94.7% (n=10) | 100.0% (n=5) |
| B1 | 86.5% (n=64) | 93.3% (n=71) | 100.0% (n=10) | 92.5% (n=50) | 94.7% (n=10) | 100.0% (n=5) |
| B2 | 86.5% (n=64) | 93.3% (n=71) | 100.0% (n=10) | 92.5% (n=50) | 94.7% (n=10) | 100.0% (n=5) |
| B3 | 86.5% (n=64) | 93.3% (n=71) | 100.0% (n=10) | 92.5% (n=50) | 94.7% (n=10) | 100.0% (n=5) |

## Context and complete facts (over strictly matched mentions)

| System | Assertion | Temporality | Experiencer | Joint | Absent→present errors | End-to-end fact recall |
|---|---|---|---|---|---|---|
| B0 | 90.4% | 61.0% | 95.7% | 53.5% | 14 | 47.6% |
| B1 | 90.1% | 60.2% | 95.8% | 52.9% | 14 | 48.1% |
| B2 | 97.4% | 92.7% | 100.0% | 92.7% | 0 | 84.3% |
| B3 | 97.4% | 92.7% | 100.0% | 92.7% | 0 | 84.3% |

## Oracle mode (gold mentions → downstream modules)

- Context joint accuracy: **92.9%** over 210 mentions (assertion 97.6%, temporality 92.9%, experiencer 100.0%)
- Relations micro P/R/F1: 100.0% / 63.6% / **77.8%** (TP 35, FP 0, FN 20)
- Ambiguous references abstained correctly: 5/5

## B3 end-to-end relations

| Relation | TP | FP | FN | P | R | F1 |
|---|---|---|---|---|---|---|
| treated_by | 9 | 1 | 1 | 90.0% | 90.0% | 90.0% |
| investigated_by | 12 | 0 | 8 | 100.0% | 60.0% | 75.0% |
| corefers_to | 10 | 2 | 0 | 83.3% | 100.0% | 90.9% |
| reveals | 0 | 0 | 15 | 0.0% | 0.0% | 0.0% |
| **micro** | 31 | 3 | 24 | 91.2% | 56.4% | 69.7% |

## Review workload (B3, eq. 13)

- Predicted mentions: 208; unflagged (coverage): **91.8%**
- Error rate before review filter: 14.9%; accepted-candidate error rate: **7.3%**; errors routed to review: 17/31
- Invalid exports (schema/offset/endpoint invariants): **0**

## OCR / scan robustness (B3 on rendered test documents)

| Input | CER | WER | Low-quality pages | Entity F1 (text-level) |
|---|---|---|---|---|
| digital_pdf | 0.0% | 0.0% | 0/20 | 90.0% |
| scan_clean | 0.0% | 0.1% | 0/20 | 91.3% |
| scan_degraded | 2.8% | 9.5% | 0/20 | 87.9% |

## Runtime and environment

| System | median ms/doc | p95 ms/doc |
|---|---|---|
| B0 | 1.6 | 2.1 |
| B1 | 2.2 | 3.5 |
| B2 | 3.2 | 3.9 |
| B3 | 2.7 | 3.9 |

Peak RSS: 181 MB. Linux-6.18.44-fc-v2771-x86_64-with-glibc2.39, Python 3.13.18.

## Error taxonomy (B3)

| Category | Count |
|---|---|
| assertion | 5 |
| boundary | 1 |
| class_confusion | 1 |
| missed | 17 |
| spurious | 15 |
| temporality | 14 |
