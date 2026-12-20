# Check loop across a restart

Connect persisted verified receipts, outcome-derived scores and an approved
live check under one budget. A score may only choose order, never create a
passing result. Unknown input coverage may allow a caller-approved live check
but not receipt reuse or recording. A receipt miss does not authorize running
a check. Re-reading input values detects observed changes, not atomicity.

Use pinned Rich and controlled theme inputs. In a seed process, run the clean
checks and preserve separate prior observed outcomes from a fixture in which
the alert theme failed. Recover in fresh processes with an identical closed
database copy per arm and a one-check budget. Compare natural fixed order
(info first) to the outcome-state ranker, with identical receipt rules and
actual live check permissions. The numerical state is rebuilt from earlier
verified observations in this prototype; it is not persisted as a numerical
snapshot or continuously updated across trial arms.

A separate oracle runs both actual behavior checks in every scenario. Score
correct detected failures and stale passes, while keeping budget deferrals
and authorization skips distinct from passes. Cases include unchanged inputs,
two invalidated receipts with alert failing, the reversed case with info
failing, an unknown input, and a case not authorized to rerun. These are
constructed realistic inputs in one public source tree, not a held-out agent
study. A tie across balanced reversals is not a learned advantage.

Run `python3 -m tools.check_loop_restart_probe`.
