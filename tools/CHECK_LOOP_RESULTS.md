# First integrated restart loop

This [frozen probe](CHECK_LOOP_PROTOCOL.md) connects three pieces: verified
persisted receipts, a numerical outcome state reconstructed from earlier
verified outcomes, and a budgeted executor for caller-approved checks.
The controller can use predicted failures to choose order. It cannot use a
prediction to mark anything passed. In this run each recovery used a fresh
process and its own copy of the same closed SQLite database. We scored the
two arms independently with live Rich behavior checks on controlled fixtures.

| Recovery case | Fixed order | Outcome-state order |
| --- | --- | --- |
| Inputs unchanged | Reused both verified passes | Reused both verified passes |
| Both receipts invalid; alert fails | Missed it under the one-check budget | Caught it |
| Both receipts invalid; info fails | Caught it | Missed it under the one-check budget |
| Alert environment missing from input knowledge | Live check caught failure | Live check caught failure |
| Alert live check not authorized | Deferred without a verdict | Deferred without a verdict |

Both detected two failures across the five cases and returned zero stale
passes. State changed the order and which issue was found, **not** overall
success on this balanced fixture. After a declared or observed input
change, a receipt cannot justify a skip just because the model expects the
same effect. A check without complete inputs may run only if the caller
authorized it, and its outcome does not establish a reusable receipt.
An observed input change during the check produces no reusable evidence.
Re-reading inputs is not an atomic snapshot or a proof of complete coverage.

The inputs and test budget are controlled, and the loop is not attached to
Claude or Codex. Its predictions use a trained-by-observation additive model
with a given feature basis. This is a functioning architecture wedge, not a
memory advantage or a general agent demonstration.

Reproduce with `python3 -m tools.check_loop_restart_probe`.
[Raw results](check_loop_results.json). No paid compute was used.

The next real test should supply fresh evidence that distinguishes the two
failure regimes before the one-check budget is spent, or run an explicitly
costed diagnostic. Measure a policy that updates or ignores stale state
against best fixed priority, adaptive stateless rules and full evidence replay.
Hold out task families before fitting.
