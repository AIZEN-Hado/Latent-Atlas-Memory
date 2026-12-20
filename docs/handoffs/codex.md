# Codex handoff

- Lane: `codex/memory-core`; main and Claude's evaluation files unchanged.
- Goal: learn behavior from verified outcomes across resets and unfamiliar work. One-shot retention and behavioral transfer are different requirements.
- [Outcome-state wedge](../../tools/FRAMEWORK_FIRST_WEDGE.md) predicts identifiable effects but fails under invisible reversal.
- [Fixed-budget check selection](../../tools/CHECK_SELECTION_RESULTS.md): stable 48/48 detected vs cheapest 32/48 and exact retrieval 44/48. Equivalent full replay tied on every choice. Under hidden reversal compact state detected 16/48 vs cheapest 32/48. Synthetic only.
- Test: `python3 -m tools.check_selection_probe`; `python3 -m unittest discover -s tests/unit` (50 passed), `python3 -m unittest test_memory` (1 passed).
- Next: fixed-budget two-step adaptive check selection. First choose a check that can distinguish plausible causes, then update and choose a check to catch the problem. Benchmark against cheapest/probability-first and finite lookahead; use an independent grader. No paid compute.
