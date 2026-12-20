# Codex handoff

- Lane: `codex/memory-core`; main and Claude's files unchanged.
- Goal: durable one-shot evidence, learned applicability and behavioral transfer after resets, not remembering one task answer or expanding the physical model context.
- Latest [neural recall probe](../../tools/NEURAL_RECALL_RESULTS.md): three small neural runs all got 160/160 stable and 0/160 invisible reversal, tied with a simple table. Neural deployment not justified.
- Replay: `python3 -m tools.neural_recall_probe`. Tests: `python3 -m unittest discover -s tests/unit` (45 passed); `python3 -m unittest test_memory` (1 passed).
- Next: independently test single-exposure retention and transfer across distinct task families with actual prior behavioral evidence, at the same candidate/context budget. Include changed prerequisites and unobservable-change abstention. Keep strongest statistical and flat controls.
- Claim boundary: all ranker scores so far are synthetic, not live agent gains. No spending.
