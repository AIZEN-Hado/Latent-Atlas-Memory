# Small learned recall ranker

**Goal:** use prior experience to pick useful evidence on new work after a
reset while retaining raw records and keeping verification independent.
This is a ranking prototype, not an extra language model, a change to the
agent's context limit, or an authorization component.

Freeze candidate vectors (channel, generation, earlier demonstrated policy,
age), 24 synthetic training workspaces, and later disjoint workspace IDs for
stable and reversed outcomes. Train a logistic model, a small eight-unit
tanh ranker with three fixed seeds, and a count-table ranker; use recency as
an additional control. They see the same earlier behavioral outcomes.
The strong count control bins the three categorical inputs; the trainable
score models additionally see age, which is uninformative by construction.

A frozen evaluator obtains the earlier policy from a serialized observed
example and checks it on other ranking inputs. The stable rule is synthetic
and deliberately nonlinear. A separate stress partition reverses expected
behavior with no change in the observable rule inputs; previous experience
alone cannot identify which regime applies. Count correct and wrong top
suggestions before local verification at the same one-candidate budget.
Do not deploy a neural ranker based on beating only the linear model here.
Do not call repeated fixture variants independent repositories or claim
model-based task success. Advance toward real task transcripts only with
source-scoped outcomes, independent graders, and a held-out time split.

Run `python3 -m tools.neural_recall_probe`. The accompanying scripts use
only CPU and the Python standard library and do not retrieve private data.
