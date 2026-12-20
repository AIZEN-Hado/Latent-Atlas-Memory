# Codex handoff

- Lane: `codex/memory-core`; main and Claude's evaluation files unchanged.
- Fixed goal: learn transferable behavior from verified outcomes, with one-shot evidence and bounded context.
- [Drift sentinels](../../tools/DRIFT_SENTINEL_RESULTS.md): fresh verification catches some reversals, but can be unrepresentative or too costly.
- [Real Rich routing](../../tools/REAL_CHECK_ROUTING_RESULTS.md): history and strong fresh-only made identical decisions in all four held-out groups. Simple direct order with fallback detected 12/12 and was faster here. Leave learned routing experimental.
- Reproduce: `python3 -m tools.real_check_routing_probe`. Tests: `python3 -m unittest discover -s tests/unit` (74 passed), `python3 -m unittest test_memory` (1 passed).
- Next: independent expensive-check incident stream; test a version-scoped action→outcome state against fresh-only and retrieval under equal total cost. Ablate state vs saved evidence and include local exceptions. Exact receipts retain sole reuse authority. No paid compute.
