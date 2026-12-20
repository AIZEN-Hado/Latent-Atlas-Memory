# Codex handoff

- Lane: `codex/memory-core`; main and evaluation lane unchanged.
- Latest [patch-format result](../../tools/PATCH_FORMAT_RESULTS.md): Frozen 3B model, fresh four-case diagnostic. Grammar improved usable outputs 2/4 to 4/4; both arms solved 0/4. The positive singleton confirmed the server honored grammar.
- [3B original gate](../../tools/3B_CAPABILITY_RESULT.md): 2/4, below 3/4. Neither gate permits a scored memory comparison with this interface/model pair.
- [History-dependent protocol](../../tools/HISTORY_NECESSITY_PROTOCOL.md): visible scripted matched/swap pair only; no model effect shown.
- Verification: `python3 -m unittest discover -s tests/unit` (42 passed); `python3 -m unittest test_memory` (1 passed).
- Next: build a non-model, evaluator-backed retrieval pilot with matched and swapped histories, or use an independently qualified model for the live arm. Do not add more prompt tuning on this fixture. No GPU spend.
