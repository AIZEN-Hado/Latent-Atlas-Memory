# Codex handoff

- Lane: `codex/memory-core`; main and Claude's evaluation files unchanged.
- Fixed goal: learn transferable behavior from verified outcomes, with one-shot evidence and bounded context. Do not equate new rankings with intelligence.
- [Live-evidence gate](../../tools/LIVE_EVIDENCE_GATE_RESULTS.md): preview tied fixed order at higher cost on controlled Rich inputs.
- [Diagnostic value](../../tools/DIAGNOSTIC_VALUE_RESULTS.md): paired benefit gate handles weak calibration, excess cost and visible regime change in simulation; still fails invisible reversal. Assumptions and theoretical limit are explicit. Not a production confidence guarantee.
- Reproduce: `python3 -m tools.diagnostic_value_probe`. Tests: `python3 -m unittest discover -s tests/unit` (71 passed), `python3 -m unittest test_memory` (1 passed).
- Next: independently verified sentinel for cue drift, chronological held-out periods, and whole-repo/incident grouping; score downstream decisions, total cost and misses. Preserve exact verified receipt authority. No paid compute.
