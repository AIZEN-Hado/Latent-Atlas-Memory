# Codex handoff

- Lane: `codex/memory-core`; main and evaluation lane unchanged.
- [3B result](../../tools/3B_CAPABILITY_RESULT.md): 2/4, below fixed gate; 1.5B 1/4, 0.5B 0/4. No new scored memory comparison.
- [3B reproduction](../../tools/RUN_3B_GATE.md): verified ranges and full publisher digest, CPU only.
- [History-dependent pilot](../../tools/HISTORY_NECESSITY_PROTOCOL.md): scripted pair validated 2/2 matched, 1/2 none, 0/2 swapped. Not a language-model result.
- Tests: `python3 -m unittest discover -s tests/unit` (40 passed); `python3 -m unittest test_memory` (1 passed).
- Next: freeze new development cases, test a syntax-constrained adapter versus current response format with the same 3B model, then activate matched-history testing only after qualification.
