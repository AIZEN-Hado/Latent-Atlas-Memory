# Codex handoff

- Lane: `codex/memory-core`; main and Claude's evaluation files unchanged.
- Goal: durable one-shot evidence plus behavioral transfer on unfamiliar tasks after resets. No consciousness or literal unlimited context claim.
- [Neural ranker](../../tools/NEURAL_RECALL_RESULTS.md): tied a count table, both failed invisible reversal; not a deployment candidate.
- [Outcome-state wedge](../../tools/FRAMEWORK_FIRST_WEDGE.md): numeric state predicted related additive outcomes and abstained on unidentifiable actions, but failed invisible reversal. Six accumulators, fixed given feature basis, no persistence or live integration yet.
- Reproduce: `python3 -m tools.transition_memory_probe`. Tests: `python3 -m unittest discover -s tests/unit` (48 passed), `python3 -m unittest test_memory` (1 passed).
- Next: compare one-step check selection at equal budgets with full evidence replay and strongest simple controls; hold out entire task families. Keep evidence, permissions, and learned forecasts separate. No paid compute.
