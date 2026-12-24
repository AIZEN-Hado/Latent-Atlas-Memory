# What to take from Interizon

Read at commit c5bcd00 (24 December 2026). Goal here: memory inside a model, with a fixed working
size. Interizon has no neural network and no vector memory. Its results are about text, code and
small simulations, so each rule below is a starting point to test, not a proven part.

| Part of the memory | Rule | Evidence there | Source |
|---|---|---|---|
| Merge or create (consolidation) | New item X joins group C by evidence L(C+X) - L(C) - L(X), against 0 for a new group. L is the Dirichlet-multinomial log evidence. | Predicts unseen outcomes 72.8% against 52.7% for copying the nearest case, simulated. The number of groups is found, not given. With heavy noise precision is 45.6%, so merges must be reversible. | WORLD.md |
| Write, read or wait | Take the action with the lowest expected loss. Read only if it lowers that loss by more than the read costs. | 20.2% lower simulated loss, but more wrong writes. Loss rises when reliability shifts unnoticed. | DECISION.md, ROBUST_DECISION.md |
| Keep or drop | Fading use count (half-life 400 commits) x size x activity of its file^0.3 | Meets 38.0% of later needs with room for 10%; most recent 23.5%, chance 9.9%, learned rule 39.5%, perfect foresight 74.0%. Seven unseen projects. | WORTH.md |
| Doubt old memories | doubt(m) = sum of 1 / (number of memories that share this changed cause) | Rechecking 2 of 20 avoids 65% of stale answers, dependency tracking 55%. Fifteen unseen libraries. The lead is fragile at 1 of 20. | LIFETIME.md |
| Correct without erasing | Two clocks: when it was true, and when it was learned | 3,200 of 3,200 replayed states match. | README.md |
| Find | Filter by address first, then cut to the size limit | 40 of 40 found, against 22 of 40 when cut first. | SELECT.md |

## Tests to reuse
- LONG.md (212): 335 records, 48 things only the history tells. Summary 33, memory 48, searching
  the raw log 47. So the rival to beat is searching the raw log, not a summary.
- WORLD.md simulator: recurring, near-identical and noisy patterns, with a known right answer.

## Do not repeat
- Memories vouching for each other: +1.9 points, interval includes zero (206).
- Expiring a memory because its source changed: only about 2% of statements became false (204).
- A write policy without labels cannot see a hidden shift, by construction (104).
- Speed tuning of SQL reads (107 to 113): mostly no gain, and no use here.
