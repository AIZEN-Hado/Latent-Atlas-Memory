# Codex handoff

- Lane: `codex/memory-core`; main and Claude's evaluation files unchanged.
- Fixed goal: one-shot evidence capture plus reusable behavior after context resets. Current classification/ranking wins are not a breakthrough.
- [Restartable check loop](../../tools/CHECK_LOOP_RESULTS.md): verification owns the pass decision; state can only prioritize an approved live check.
- [Live-evidence gate](../../tools/LIVE_EVIDENCE_GATE_RESULTS.md): fixed 4/6 at 12 assigned units, history 3/6 at 12, current-only and current+history 4/6 at 19, zero stale passes. Raw preview missed a change through interpolation. Keep preview ranking out of the default path.
- Run `python3 -m tools.live_evidence_gate_probe`. Tests: `python3 -m unittest discover -s tests/unit` (68 passed); `python3 -m unittest test_memory` (1 passed).
- Next: freeze independently calibrated diagnostic signals and held-out task families with cost in measured time, not fixture units. Compare strongest fixed/replay and conservative fallback. No spending.
