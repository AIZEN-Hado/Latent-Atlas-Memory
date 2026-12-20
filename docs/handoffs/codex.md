# Codex handoff

- Lane: `codex/memory-core`; main and independent evaluation lane unchanged.
- Exact verified recall: `atlas/store.py`. Advisory learning: `atlas/conditions.py`. Snapshot-bound local check adapter: `atlas/verify.py`. No production integration.
- [Restart pilot](../../tools/RESTART_RECOVERY_PILOT.md) specifies the planned paired same-model trial on real tasks, with budgets, holdout, and an applicability ablation.
- [CPU smoke](../../tools/RESTART_SMOKE_RESULTS.md): 12 toy cases, three arms, 36 trials per runner. Exact scope scored 12/12 with a scripted chooser but 6/12 with Qwen Coder 0.5B, tied with no memory and lexical. The model chose identity in all scored trials; positive controls returned all four instructed actions. Not a real-repo or learning result.
- Verify: `python3 -m unittest discover -s tests/unit` (22 passed); `python3 -m unittest test_memory` (1 passed); `python3 -m tools.restart_dry_run`.
- Next: use actual benign repair tasks across pinned repositories and verified prior failure evidence, without embedding the answer. Test whether a model that can solve controls translates memory into decisions before any spend.
