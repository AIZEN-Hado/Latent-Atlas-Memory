# Codex handoff

- Lane: `codex/memory-core`; main and Claude's evaluation files unchanged.
- Goal: durable one-shot evidence plus transferable behavior across tasks; same context/check budget, no unsupported breakthrough claim.
- [Integrated restart loop](../../tools/CHECK_LOOP_RESULTS.md): receipts verify skips; learned state orders only authorized checks. Fixed and learned each found 2 failures in 5 controlled Rich cases, 0 stale passes. Learner caught earlier-regime failure and missed reversal. No net gain.
- Reproduce: `python3 -m tools.check_loop_restart_probe`. Tests: `python3 -m unittest discover -s tests/unit` (66 passed), `python3 -m unittest test_memory` (1 passed).
- Next: use live regime evidence before ranking, add equal-budget diagnostic and stateless/full-replay controls, hold out task families, and verify no stale acceptance. No GPU or paid compute.
