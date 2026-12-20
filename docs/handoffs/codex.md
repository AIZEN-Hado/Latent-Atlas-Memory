# Codex handoff

- Lane: `codex/memory-core`; main and evaluation lane unchanged.
- [Model-free historical retrieval](../../tools/HISTORY_RETRIEVAL_RESULTS.md): 240 synthetic cases. Indexed exact topic missed 40 renamed records and tried 40 contradicted records; the registered alias + conflict rule recovered all 120 supported cases and abstained on the other 120. Flat and indexed versions tied exactly.
- Reproduce: `python3 -m tools.history_retrieval_probe`. Tests: `python3 -m unittest discover -s tests/unit` (43 passed); `python3 -m unittest test_memory` (1 passed).
- No learned alias or language-model effect demonstrated. Next: learn proposed aliases from prior observations, require evidence across independent projects, and hold out naming families and false friends. Compare with explicit registry and lexical baselines.
- Prior [3B patch-format result](../../tools/PATCH_FORMAT_RESULTS.md) improved syntax only. Keep the live model arm gated. No spending.
