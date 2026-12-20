# Codex handoff

- Lane: `codex/memory-core`; main and evaluation lane unchanged.
- [Rich and attrs replay](../../tools/CROSS_REPO_RESTART_RESULTS.md): Qwen Coder 0.5B solved neither with or without verified negative evidence; answer-supplied controls passed.
- [Frozen model gate](../../tools/MODEL_CAPABILITY_GATE.md) at `a0a7705aaab673f8c3ee6c70b09767e8c909a1ad`, [results](../../tools/MODEL_CAPABILITY_RESULTS.md): 0.5B scored 0/4, 1.5B scored 1/4. Neither qualified. No scored 1.5B memory comparisons were run.
- Qwen Coder 1.5B Q4_K_M artifact verified against publisher digest and run on CPU. Post-hoc diagnostics found actual constraint and output-form failures; do not modify the frozen gate on these cases and call it a clean pass.
- Commands: `python3 -m unittest discover -s tests/unit` (37 passed); `python3 -m unittest test_memory` (1 passed); `python3 -m tools.model_capability_gate --model ALIAS`.
- Next: keep the gate unchanged for a stronger local model, then use blinded, history-necessary cases at matched budgets if it qualifies. No GPU or paid compute.
