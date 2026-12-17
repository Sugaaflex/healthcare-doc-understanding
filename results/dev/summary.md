# Evaluation results (dev split, 20 documents)

> Synthetic, project-authored reference labels. These numbers describe behaviour on *fictional* template-held-out documents only — **not** clinical performance.

## Entity extraction (strict span + class)

| System | Micro P | Micro R | Micro F1 | 95% CI (doc bootstrap) | Macro F1 | Relaxed F1 | Illegal BIO repaired |
|---|---|---|---|---|---|---|---|
| B0 | 100.0% | 91.8% | 95.7% | 94.0%–97.5% | 94.4% | 95.7% | 0 |
| B1 | 98.6% | 92.7% | 95.6% | 93.5%–97.6% | 93.1% | 96.0% | 0 |
| B2 | 98.6% | 92.7% | 95.6% | 93.5%–97.6% | 93.1% | 96.0% | 0 |
| B3 | 98.6% | 92.7% | 95.6% | 93.5%–97.6% | 93.1% | 96.0% | 0 |

## Per-class strict F1

| System | SYMPTOM | PROBLEM | MEDICATION | TEST | TREATMENT | PROCEDURE |
|---|---|---|---|---|---|---|
| B0 | 97.9% (n=72) | 95.0% (n=73) | 96.6% (n=15) | 94.7% (n=40) | 100.0% (n=10) | 82.4% (n=10) |
| B1 | 97.9% (n=72) | 95.8% (n=73) | 93.3% (n=15) | 94.7% (n=40) | 94.7% (n=10) | 82.4% (n=10) |
| B2 | 97.9% (n=72) | 95.8% (n=73) | 93.3% (n=15) | 94.7% (n=40) | 94.7% (n=10) | 82.4% (n=10) |
| B3 | 97.9% (n=72) | 95.8% (n=73) | 93.3% (n=15) | 94.7% (n=40) | 94.7% (n=10) | 82.4% (n=10) |

## Context and complete facts (over strictly matched mentions)

| System | Assertion | Temporality | Experiencer | Joint | Absent→present errors | End-to-end fact recall |
|---|---|---|---|---|---|---|
| B0 | 95.0% | 67.8% | 93.1% | 65.3% | 5 | 60.0% |
| B1 | 95.1% | 68.1% | 92.6% | 65.7% | 5 | 60.9% |
| B2 | 100.0% | 100.0% | 100.0% | 100.0% | 0 | 92.7% |
| B3 | 100.0% | 100.0% | 100.0% | 100.0% | 0 | 92.7% |

## Oracle mode (gold mentions → downstream modules)

- Context joint accuracy: **100.0%** over 220 mentions (assertion 100.0%, temporality 100.0%, experiencer 100.0%)
- Relations micro P/R/F1: 100.0% / 100.0% / **100.0%** (TP 60, FP 0, FN 0)
- Ambiguous references abstained correctly: 5/5

## B3 end-to-end relations

| Relation | TP | FP | FN | P | R | F1 |
|---|---|---|---|---|---|---|
| treated_by | 13 | 0 | 2 | 100.0% | 86.7% | 92.9% |
| corefers_to | 10 | 0 | 0 | 100.0% | 100.0% | 100.0% |
| investigated_by | 11 | 0 | 4 | 100.0% | 73.3% | 84.6% |
| reveals | 19 | 0 | 1 | 100.0% | 95.0% | 97.4% |
| **micro** | 53 | 0 | 7 | 100.0% | 88.3% | 93.8% |

## Review workload (B3, eq. 13)

- Predicted mentions: 207; unflagged (coverage): **98.6%**
- Error rate before review filter: 1.4%; accepted-candidate error rate: **0.0%**; errors routed to review: 3/3
- Invalid exports (schema/offset/endpoint invariants): **0**

## OCR / scan robustness (B3 on rendered test documents)

| Input | CER | WER | Low-quality pages | Entity F1 (text-level) |
|---|---|---|---|---|
| digital_pdf | 0.0% | 0.0% | 0/20 | 95.6% |
| scan_clean | 0.0% | 0.0% | 0/20 | 95.6% |
| scan_degraded | 4.3% | 22.4% | 0/20 | 94.1% |

## Runtime and environment

| System | median ms/doc | p95 ms/doc |
|---|---|---|
| B0 | 1.5 | 1.8 |
| B1 | 2.3 | 2.8 |
| B2 | 2.7 | 3.2 |
| B3 | 3.0 | 3.2 |

Peak RSS: 182 MB. Linux-6.18.44-fc-v2771-x86_64-with-glibc2.39, Python 3.13.18.

## Error taxonomy (B3)

| Category | Count |
|---|---|
| boundary | 1 |
| class_confusion | 2 |
| missed | 13 |
