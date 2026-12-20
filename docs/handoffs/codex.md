# Codex handoff

- Lane: `codex/memory-core`. Main and independent evaluation lane unchanged.
- Exact verified recall: `atlas/store.py`. Advisory learning: `atlas/conditions.py`. Snapshot-bound local check adapter: `atlas/verify.py`. No production integration.
- Latest engine probe: [check ordering on pinned real repos](../../tools/CHECK_ORDER_PROBE.md); 10 public repositories, 5 grammar targets, entire owners held out of training.
- Reproduce: `python3 -W ignore::SyntaxWarning -m tools.probe_check_order`; add `--library-only` for sensitivity. [Per-trial counts](../../tools/check_order_results.csv).
- All orderings preserved parse verdicts. On broad scope, smallest-first used 52.82 MB versus 53.53 MB for contextual history; library-only tied on bytes. Keep learned ordering out of the default path.
- Tests: `python3 -m unittest discover -s tests/unit` (19 passed); `python3 -m unittest test_memory` (1 passed).
- Next: freeze the adapter contract and evaluate cold-start versus recovered agents on tasks that require prior incidents or exceptions; fixed per-call budget, sealed holdout, measure success and repeated work. No model benchmark or GPU spend yet.
