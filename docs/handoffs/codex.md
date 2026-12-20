# Codex handoff

- Lane: `codex/memory-core`; main and independent evaluation lane unchanged.
- Stack: exact verified recall (`atlas/store.py`), advisory learning (`atlas/conditions.py`), local checks (`atlas/verify.py`), scoped failure veto (`atlas/rejections.py`).
- [Scoped retry](../../tools/SCOPED_RETRY_RESULTS.md) blocked both repeat Click executions but did not improve task pass rate.
- [Archive pressure](../../tools/ARCHIVE_PRESSURE_RESULTS.md) verifies bounded old exact recall and faster miss under few scopes; many scopes remain slower.
- Latest [cross-repo pilot](../../tools/CROSS_REPO_RESTART_RESULTS.md): added pinned Rich/attrs repairs. Qwen Coder 0.5B got 0/2 with or without verified negative evidence; 2/2 answer-supplied controls passed. Not a measured memory benefit.
- Reproduce: `python3 -m tools.cross_repo_restart_pilot`; add the local model server and `--model` for live smoke. `python3 -m unittest discover -s tests/unit` (35 passed); `python3 -m unittest test_memory` (1 passed).
- Next: pre-register a baseline capability gate on disjoint development repairs, then try a more capable free CPU runner before further held-out comparisons. No paid compute used.
