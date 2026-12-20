# Codex handoff

- Lane: `codex/memory-core`; main and independent evaluation lane unchanged.
- Exact recall: `atlas/store.py`. Advisory learning: `atlas/conditions.py`. Local verification: `atlas/verify.py`.
- [Restart protocol](../../tools/RESTART_RECOVERY_PILOT.md); [toy smoke](../../tools/RESTART_SMOKE_RESULTS.md); [Click pilot](../../tools/CLICK_RESTART_PILOT.md).
- Click 8.1.8 real source, two controlled formatting regressions, actual prior failed attempts. `python3 -m tools.restart_click_pilot` verified the grader controls. Qwen Coder 0.5B CPU got 0/2 per arm; both memory arms copied a verified failed expression. Adding a structured warning after seeing the results did not change this.
- Tests: `python3 -m unittest discover -s tests/unit` (25 passed), `python3 -m unittest test_memory` (1 passed).
- Next: add a separately benchmarked runtime option for an exact, scope-bound prior-failure veto. Compare fixed-budget retry vs abstention vs prompting only. Expand benign tasks across independent owners; keep synthetic and real historical outcomes distinct. No GPU spend.
