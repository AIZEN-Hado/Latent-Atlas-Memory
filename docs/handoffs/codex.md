# Codex handoff

- Lane: `codex/memory-core`; main and Claude's evaluation files unchanged.
- Goal: learn transferable behavioral consequences from verified experience. Keep one-shot evidence, learned predictions, and action permissions separate.
- [One-step selection](../../tools/CHECK_SELECTION_RESULTS.md): an advantage against cheapest-first when relationships held, none over equivalent replay; invisible drift hurt.
- [Two-step diagnostic](../../tools/ADAPTIVE_DIAGNOSTIC_RESULTS.md): 4/4 detections vs greedy 2/4 with a trustworthy cheap diagnostic; 0/4 vs greedy 2/4 when diagnostic reversed invisibly. With an affordable broad check, it did not beat greedy.
- Run `python3 -m tools.adaptive_diagnostic_probe`; tests: `python3 -m unittest discover -s tests/unit` (52 passed), `python3 -m unittest test_memory` (1 passed).
- Next: pinned benign real-source fixture, diagnostic-to-failure link checked against independent current behavior. Include misleading diagnostics and keep cost-aware broad checks as controls. Still synthetic, no learned-policy or live agent benefit claimed.
