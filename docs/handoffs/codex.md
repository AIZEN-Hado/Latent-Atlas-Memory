# Codex handoff

- Lane: `codex/memory-core`; main and Claude's evaluation files unchanged.
- Goal: learn transferable behavior from verified experience, with durable one-shot evidence and fixed-budget evaluation. Reuse and prediction must stay separate.
- [Runtime input test](../../tools/RUNTIME_RECEIPT_RESULTS.md): real Rich source plus controlled fixture changes. File observation alone missed an environment override. Explicit binding reran 3/12, zero stale passes, 500 ms median vs 2,603 ms always rerun. Five timings; limited fixture, not global safety or learning.
- Run `python3 -m tools.runtime_receipts_probe`. Tests: `python3 -m unittest discover -s tests/unit` (59 passed), `python3 -m unittest test_memory` (1 passed).
- Next: wire a versioned receipt into persisted reuse behind conservative coverage and verifier requirements. Test in a fresh process with changed inputs, missing/undeclared input rejection, and setup-inclusive cost. Keep referrals from learned scoring advisory.
- No GPU, new accounts, or spending.
