# Codex handoff

- Lane: `codex/memory-core`; main and Claude's evaluation files unchanged.
- Fixed goal: learn transferable behavior from verified outcomes, with one-shot evidence and bounded context. Do not equate new rankings with intelligence.
- [Diagnostic value](../../tools/DIAGNOSTIC_VALUE_RESULTS.md): conservative paired-benefit gate cannot detect hidden reversals.
- [Drift sentinels](../../tools/DRIFT_SENTINEL_RESULTS.md): independent fresh probes recovered a representative reversal but lost against fixed on nonrepresentative or short blocks. Fresh-only won the representative case; no accumulated-memory benefit shown.
- Reproduce: `python3 -m tools.drift_sentinel_probe`. Tests: `python3 -m unittest discover -s tests/unit` (74 passed), `python3 -m unittest test_memory` (1 passed).
- Next: pinned real-source fixture with grouped changes and measured time; compare memory-guided control selection against fresh-only and direct checks under the same total cost. No paid compute. Exact receipts retain sole reuse authority.
