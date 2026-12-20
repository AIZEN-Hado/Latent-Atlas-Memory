# Codex handoff

- Lane: `codex/memory-core`; main and the evaluation lane are unchanged.
- Exact engine: `atlas/store.py` persists verified, input-bound evidence and rechecks source access on recall.
- `atlas.conditions.fit(outcomes, fields)` learns per-topic advisory rules from binary outcomes. `model.predict(fields)` returns `True`, `False`, or `None` (abstain). See [condition probe](../../tools/CONDITION_PROBE.md).
- `atlas.verify.verify_transfer` checks a suggestion with caller-owned, snapshot-bound callbacks. A cheap counterexample can stop the check; a cheap pass cannot replace full local verification. Not wired into Store.
- Commands: `python3 -m unittest discover -s tests/unit -v` (16 passed), `python3 -m unittest test_memory -v` (1 passed), `python3 -m tools.probe_transfer_verification`.
- [Verification probe](../../tools/TRANSFER_VERIFICATION.md): 23 compiles with a learned probe policy vs 25 for fixed-order full verification and 21 for unconditional early probe, all with 5/5 correct verdicts. Training labels and faults were synthetic; source files were from this repo.
- Next engine target: an interchangeable verifier ordering API. Compare against cheapest-first and global failure-rate baselines before integrating learned ordering. Keep held-out repository evaluation in the independent evaluator lane.
