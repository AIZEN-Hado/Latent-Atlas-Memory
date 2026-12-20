# Codex handoff

- Lane: `codex/memory-core`. Evaluation lane and main are unchanged.
- Exact engine: `atlas/store.py` persists verified, input-bound evidence and rechecks source access at recall.
- Experimental interface for evaluation: `atlas.conditions.fit(outcomes, fields)`; each `Outcome(workspace, fields, passed)` describes a verified attempt for one lesson. `model.predict(fields)` returns advisory `True`, `False`, or `None` (abstain). It is not wired into Store or allowed to replace verification.
- Commands: `python3 -m unittest discover -s tests/unit -v` (11 passed); `python3 -m unittest test_memory -v` (1 passed); `python3 -m tools.probe_conditions`.
- Results: see [condition probe](../../tools/CONDITION_PROBE.md). Rules tied exact-feature nearest recall on stable fixtures; disagreed or abstained on ambiguous clues; failed under an invisible shift. No real model, semantic feature extraction, or GPU.
- Next: independently freeze features and hold out entire repos and later timelines; compare matched-budget learning and retrieval baselines. On the engine side, prototype rechecking a proposed transfer locally and dropping the advisory rule on counterevidence.
