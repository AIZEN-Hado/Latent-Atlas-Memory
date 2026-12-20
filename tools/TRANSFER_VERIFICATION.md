# Verify a remembered suggestion locally

Run `python3 -m tools.probe_transfer_verification` from the project root.

A learned rule should decide what to check first, not whether it passed.
The new adapter accepts caller-owned checks against the same immutable inputs.
It skips the rest only if the cheap check finds a counterexample to a necessary
condition. A cheap pass or an inconclusive check still requires full verification.
The verdict only covers the exact check and snapshot; this is not an execution
authorization, persistent cache, or permission system.

## CPU probe

The checked inputs are seven actual Python source files from Latent Atlas,
copied into in-memory snapshots. The target is that every file compiles, not
that the code works. Scenario mutations inject an invalid line in the chosen
sentinel or elsewhere. The learner's training outcomes and layout fields are
synthetic. The full-only baseline stops at the first failing file. Both early
probe policies reuse local compilation results within the frozen snapshot.

| Policy | Correct / 5 | Wrong positive | Files compiled | Source bytes compiled |
| --- | ---: | ---: | ---: | ---: |
| Trust remembered prediction | 1 | 2 | 0 | 0 |
| Full verification in fixed order | 5 | 0 | 25 | 64,059 |
| Learned policy decides whether to try the sentinel first | 5 | 0 | 23 | 59,351 |
| Always try the sentinel first | 5 | 0 | 21 | 54,643 |

Trust-memory also made one wrong negative and one abstention. When the sentinel
caught the error, it took one compile instead of three. When the error was
elsewhere, a passing sentinel did not hide it. The learned policy missed an
opportunity to try the cheap check on an unfamiliar layout. **The fixed probe
beat the learned policy.** Do not interpret this selected workload as a measured
wall-clock speedup or proof of agent learning across repositories.

## What would justify the extra memory tier?

Learning whether to invoke one cheap, reusable check adds little. The stronger
test is learning which of several checks to prioritize when their cost or
failure patterns vary across unfamiliar repositories. Compare a fixed-order
baseline, cheapest-first, global failure-rate ordering, recency, and a
context-aware ordering. Keep the final verdict constant, use held-out repos,
log checker costs and counterexample coverage, and include retrieval overhead.
Only add learned ordering to the live path if it beats the best fixed policy.
