# Predict, act, observe, update

The framework is a software runtime around an interchangeable coding agent.
Capture each trusted before/action/after event once. Before a new action, use
compact state to forecast the effects and identify what may need checking.
After an authorized action, store what the checker actually observed, then
update the state. Keep evidence recall, uncertainty, action permissions, and
the learned forecast separate. No new terminal or hardware is required for
the first experiment.

## First outcome-state wedge

[TransitionMemory](../atlas/transition_memory.py) accumulates six numerical
statistics from scoped, verified, deduplicated outcomes supplied by its
caller. This first experiment uses an explicitly given two-feature additive
model. It does not discover features, persist the state across restarts,
select tests automatically, or plug into Claude/Codex yet.

| Synthetic shape | State result (4 cases each) |
| --- | --- |
| One observation, related action direction | 4 correct |
| Two mixed observations, new action combination | 4 correct |
| Direction not identifiable from the observations | 4 abstentions |
| New context ID | 4 abstentions |
| Outcomes secretly reverse under the same context ID | 4 wrong |

The global-prior and exact-action controls are weak here by construction.
An equivalent batch solve over the same evidence should have identical
predictions; the possible benefit of compact state is reduced replay, not
a more powerful computation. The invisible reversal rules out treating a
forecast as verified fact. Even zero model residual is not proof of future
validity.

Run `python3 -m tools.transition_memory_probe`. [Raw results](transition_memory_results.json).

## Next falsifiable test

Build a one-step check chooser: produce a prediction, choose which one of
several safe checks to run, update only from its verified result, then compare
held-out decisions at the same check/time budget. Include full evidence
replay, cheapest-check-first, and strongest retrieval as controls. Hold out
entire task families, not just repetitions of the same formula. Measure
missed regressions, unnecessary checks and abstention. Keep one-shot
retention as a separate measured requirement; no repetition needed to save
an event. Only consider broader runtime work or hardware if this loop earns it.
