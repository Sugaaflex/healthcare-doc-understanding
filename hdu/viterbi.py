"""Dense Viterbi decoding (report eq. 6) -- O(n m^2) time, O(n m) back-pointers.

delta_i(k) = e_i(k) + max_j [ delta_{i-1}(j) + A(j, k) ]

CRFsuite performs this internally for the real model; this standalone version exists to reproduce and
test the report's worked "chest pain" example (best path B -> I with score 3.4).
"""
from __future__ import annotations

NEG_INF = float("-inf")


def viterbi(emissions: list[dict[str, float]], transitions: dict[tuple[str, str], float],
            labels: list[str], forbid_start: tuple[str, ...] = ()) -> tuple[list[str], float]:
    """Return (best label path, score). Missing transitions are prohibited (-inf)."""
    delta = [{k: (NEG_INF if k in forbid_start else emissions[0][k]) for k in labels}]
    back: list[dict[str, str]] = []
    for i in range(1, len(emissions)):
        row, ptr = {}, {}
        for k in labels:
            best_j, best = None, NEG_INF
            for j in labels:
                s = delta[i - 1][j] + transitions.get((j, k), NEG_INF)
                if s > best:
                    best_j, best = j, s
            row[k] = best + emissions[i][k] if best > NEG_INF else NEG_INF
            ptr[k] = best_j
        delta.append(row)
        back.append(ptr)
    last = max(labels, key=lambda k: delta[-1][k])
    path = [last]
    for ptr in reversed(back):
        path.append(ptr[path[-1]])
    return list(reversed(path)), delta[-1][last]
