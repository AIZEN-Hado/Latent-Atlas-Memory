# Latent Atlas: engine prototype closeout

**Decision: keep the verified evidence layer; do not ship the learned
decision layer as a default.** This completes the engine prototype and
its planned CPU comparisons, not the broader claim that accumulated
experience improves an agent on unfamiliar coding work.

| Layer | What earned its place | Boundary |
| --- | --- | --- |
| Exact archive | Capture once, keep outcomes with code/input scope, and survive a restart. | Missing required input is not a pass. |
| Verified receipts | [Real Rich fixture](RUNTIME_RECEIPT_RESULTS.md): 3/12 reruns, no stale passes when the relevant environment value was declared. [Restart probe](PERSISTED_RECEIPT_RESULTS.md) verifies persisted decisions. | A read trace is not proof that every dependency was captured. |
| Learned decision layer | [Action transfer](PRECEDENCE_TRANSFER_RESULTS.md) composed two outcomes, but tied full replay and fixed order in ordinary cases; hidden reversal defeated it. | Suggestions only. No right to skip or certify a check. |
| Compiled state | [Indexed replay comparison](INDEXED_REPLAY_RESULTS.md): faster batched reads at some sizes, higher write/storage costs at scale, identical decisions. | Keep indexed replay for the baseline; no new default materialization. |
| Agent behavior | [Capability pilot](MODEL_CAPABILITY_RESULTS.md) did not qualify the local coding models for held-out comparison. | No demonstrated gain for a fixed agent after a context reset. |

The runtime remains local-first: persist exact evidence in the existing
store, retrieve only current and permitted evidence, verify against
declared inputs, and run the live check when those inputs are unknown,
stale, or conflicting. Keep the learned state and control selection
isolated as research alternatives. No need for a second LLM, direct SSD
access, bypassing OS caches, or custom hardware to establish this result.

For an independent agent trial, freeze one capable model, reset context
between tasks, and use unseen repo/incident groups with actual grading.
Compare no memory, strong indexed retrieval, and Atlas at the same tool
and model budgets. Separate archived evidence from learned state in the
ablation. Count hidden-test success, wrong or stale action rate, repeated
work, and time. Stop if Atlas cannot improve on strong retrieval without
more mistakes or budget. Do not replace that test with more toy tuning.

## Reproduce the finish

```sh
python3 -m unittest discover -s tests/unit
python3 -m unittest test_memory
python3 -m tools.indexed_replay_probe
python3 -m tools.precedence_transfer_probe
```

78 tests passed. The precedence output matched the published raw results
byte-for-byte in the recorded environment. No paid compute; engine branch
only. Claude's independent evaluation lane and main were left unchanged.
