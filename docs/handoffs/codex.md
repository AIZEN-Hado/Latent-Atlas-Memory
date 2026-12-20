# Codex handoff

- Lane: `codex/memory-core`; main and the evaluation lane are unchanged.
- Implemented: typed `Evidence`, `Query`, `Recall`, and `State` in `atlas/`.
- Contract: trusted ingest supplies verification and exact input provenance. Read policy checks the workspace and each evidence scope on every recall. Inaccessible evidence is not surfaced by ID or stale-state hints.
- Verified with `python3 -m unittest discover -s tests/unit -v` and `python3 -m unittest test_memory -v`.
- Limits: exact caller-provided inputs only; no inferred conditions, semantic retrieval, permission store, or model benchmark. Authorization changes during a single in-flight read are the adapter's responsibility.
- Next: agree on the evaluator adapter, then implement candidate-condition inference with a chronological held-out split.
