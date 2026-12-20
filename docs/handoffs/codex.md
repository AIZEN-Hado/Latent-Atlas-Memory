# Codex handoff

- Lane: `codex/memory-core`; main and Claude evaluation files unchanged.
- Fixed goal: learn transferable behavior from verified outcomes beyond one context window.
- [One-action transfer](../../tools/PRECEDENCE_TRANSFER_RESULTS.md): state composed two verified Click edges, tied full replay and ordinary fixed ordering, and failed under invisible scope drift. Keep it advisory.
- Reproduce: `python3 -m tools.precedence_transfer_probe`. Tests: `python3 -m unittest discover -s tests/unit` (77), `python3 -m unittest test_memory` (1).
- Next: compare compact state and indexed replay on cold starts over growing revision-tagged histories. Measure build, update, checkpoint and query costs with output and abstention parity. Exact receipts remain sole reuse authority.
