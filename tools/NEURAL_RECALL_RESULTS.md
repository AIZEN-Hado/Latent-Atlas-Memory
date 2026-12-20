# First outcome-trained recall result

The [frozen protocol](NEURAL_RECALL_PROTOCOL.md) trained on 96 synthetic histories
and scored 160 later cases each under a stable rule and an invisible reversal.
Training labels came from scripted behavior checks, not from a language model.
The old example differs from the evidence used to check its behavior.

| Ranker | Helpful top suggestion, stable | Helpful top suggestion, invisible reversal |
| --- | ---: | ---: |
| Recency | 89/160 | 68/160 |
| Linear logistic | 80/160 | 80/160 |
| Small statistical count table | 160/160 | 0/160 |
| Eight-unit neural ranker (each of 3 seeds) | 160/160 | 0/160 |

The net fit a nonlinear relationship but did not beat the strongest simple
control. Both confident rankers failed whenever the target behavior reversed
without a signal in their inputs. These are proposed recalls, not verified
actions. Workspace IDs were disjoint, but these are synthetic cases drawn
from the same authored behavior family, not independent real repositories.
There is no evidence here for neural deployment or live agent improvement.

## Design direction

Separate **one-shot retention** from **learned transfer**. Record the original
verifiable event immediately. Repetition may refine whether, when, and where
to recall it, but must not be required for the original to survive. First
measure bounded retrieval of a rare event seen exactly once after many
distractors. Separately hold out entire task families and ask whether a learned
policy carries a useful *behavior* across tasks instead of matching a memorized
answer. Use at least a count-based control and a same-budget fixed retrieval
control. When applicability depends on unknown inputs, ask a local verifier
or abstain. Don't substitute a confidence score for evidence.

Run `python3 -m tools.neural_recall_probe` or inspect the
[raw result](neural_recall_results.json). No extra language model or paid
compute was used.
