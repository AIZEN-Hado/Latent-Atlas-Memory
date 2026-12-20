# Outcome-state runtime wedge

Make the agent runtime record a before-and-after event whenever it runs an
approved action: current inputs, proposed change, observed outcome, and how it
was checked. Preserve the exact event once. A compact state updates only from
verified, deduplicated outcomes. It predicts the likely result of the next
action and should return no prediction when inputs changed or observations
cannot identify the needed effect. A separate verifier decides what is safe
to rely on; a forecast is not permission or evidence.

This wedge uses a two-feature additive outcome model. It stores six numerical
accumulators instead of replaying notes at prediction time. The feature basis
and additive equation are given by design, not learned from real code. A true
evaluation must compare against an equivalent batch calculation over the
same prior evidence and test actions in disjoint task families.

`python3 -m tools.transition_memory_probe` runs a transparent synthetic
checker. It tests one useful observation, identifiable effects inferred from
a mixture, missing directions, a changed revision, and a hidden reversal.
Global prior and exact-action recall are sanity controls; beating them in a
fixture constructed to be additive is not evidence of novelty.
