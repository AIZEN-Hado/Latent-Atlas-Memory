# Codex handoff

- Lane: `codex/memory-core`; engine prototype and CPU comparison complete. Main and Claude evaluation files unchanged.
- [Prototype closeout](../../tools/PROTOTYPE_CLOSEOUT.md): keep exact evidence and verified receipts; learned decision layers remain experimental.
- [Indexed replay finish](../../tools/INDEXED_REPLAY_RESULTS.md): equal outputs across all three sizes; materializing is an optional read-heavy tradeoff, not a default.
- Reproduce: `python3 -m tools.indexed_replay_probe`; 77 unit + 1 starter test passed. Precedence output reproduced byte-for-byte.
- Independent evaluation gate: the same capable fixed agent, unfamiliar held-out incidents, identical budgets, retrieval vs Atlas and ablation. No breakthrough claim, no autonomous paid work.
