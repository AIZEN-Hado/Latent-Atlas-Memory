# Codex handoff

- Lane: `codex/memory-core`; main and evaluation lane unchanged.
- [Frozen gate](../../tools/MODEL_CAPABILITY_GATE.md): 0.5B scored 0/4, 1.5B scored 1/4. The earlier 3B run lost its transient workspace before a score was recovered. Do not infer a score.
- [3B reproduction](../../tools/RUN_3B_GATE.md): pinned public weight with verified ranges and full digest. CPU-only run restarted. Publish scores only after verification.
- [History-dependent pilot](../../tools/HISTORY_NECESSITY_PROTOCOL.md): matched and swapped observations under indistinguishable task inputs. `python3 -m tools.history_pair_smoke` validates the toy pair (2/2 matched, 1/2 none, 0/2 swapped); no model result.
- Next: report the unchanged 3B gate and any diagnostic replay; then freeze independently held-out history-dependent pairs and compare matched budgets.
