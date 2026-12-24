# Codex handoff

- State: contract v3. `Atlas.record` stores each event's footprint and notices. `Atlas.recall` sets aside successes whose footprint fails in the current process. It then returns another working action, or `stale` with `missing` names and the library's `hints`. Version 2 journals are upgraded in place.
- Files: `atlas/contract.py`, `atlas/engine.py`, `atlas/footprint.py`, `tests/unit/test_footprint_recall.py`.
- Verification: `python3 -m unittest` (36 tests). Synthetic results in `benchmarks/results/dev.json` are unchanged.
- Open: behavior changes (same names, different results) are invisible to footprints.
- Open: branch `codex/memory-core` has its own `atlas/` package and is not merged with this one.
- Next: reconcile the two `atlas/` packages before either branch reaches main.
