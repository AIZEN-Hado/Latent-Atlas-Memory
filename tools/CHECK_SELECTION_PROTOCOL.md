# One-step check selection at fixed budget

Run `python3 -m tools.check_selection_probe`. Every policy has the same live
checks, a maximum cost of two synthetic units, and one check invocation.
A detection is an actual failing subcheck. A pass is not evidence that other
behaviors are valid. A miss means that an affordable check would have caught
a regression but the selected check did not.

The compact-state arm prioritizes predicted failing subchecks per unit cost.
Compare it with cheapest first, strict exact-action recall, and full replay
that rebuilds the same additive model from the same observations. The replay
control uses identical theory and should choose identically; it guards
against attributing a representation change to a new decision algorithm.
Record detections, misses, and costs in stable, partial, explicit revision
change, and invisible reversal shapes. Counterbalance cheapest-order ties.
These are synthetic cases with known feature footprints, not unseen
repository tasks or measured wall time. No model, GPU, or spending.
