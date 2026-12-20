# Codex handoff

- Lane: `codex/memory-core`; main and Claude's evaluation files unchanged.
- Fixed goal: one-shot evidence plus transferable behavior across tasks, not a larger transcript or an unverified breakthrough claim.
- [Runtime input study](../../tools/RUNTIME_RECEIPT_RESULTS.md): file observation alone missed an environment override. Explicit binding prevented that stale pass in pinned Rich.
- [Persisted receipt probe](../../tools/PERSISTED_RECEIPT_RESULTS.md): fresh processes, 8 reused/6 live/0 stale. Contract binds declared values exactly and fails closed for unknown, changed, conflicting or inaccessible evidence. Not automatic dependency discovery.
- Tests: `python3 -m unittest discover -s tests/unit` (62 passed), `python3 -m unittest test_memory` (1 passed). Reproduce: `python3 -m tools.persisted_receipt_probe`.
- Next: connect outcome state, check selector, and persisted receipts in one pilot. Measure comparable decisions across restart versus strongest simple replay, keep independent scorers, and test a drift or missing-input case. No paid compute.
