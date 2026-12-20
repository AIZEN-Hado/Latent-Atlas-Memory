# Exact failure veto: less repeated work, not more solved tasks

This follows the two controlled [Click repair cases](CLICK_RESTART_PILOT.md).
Both arms get the same verified prior failure, the same source snippet, and
at most two proposal calls. They receive the same recorded counterexample
when they repeat the earlier failed expression. Prompt-only actually runs that
candidate. The guard vetoes it before executing a visible check and can retry.
A passing visible check ends the trial, with separate behavioral checks for
the final score; their results do not feed the retry.

| Runner and policy | Solved | Proposal calls | Known bad executions | Vetoes |
| --- | ---: | ---: | ---: | ---: |
| Scripted, prompt-only | 2/2 | 4 | 2 | 0 |
| Scripted, guard | 2/2 | 4 | 0 | 2 |
| Qwen Coder 0.5B, prompt-only | 0/2 | 4 | 2 | 0 |
| Qwen Coder 0.5B, guard | 0/2 | 4 | 0 | 2 |

The scripted positive control supplies a valid second candidate. The model
did not: it sent the same failed expression twice on row padding, and returned
two invalid expressions on table widths. No hidden-test progress came from
blocking repeats. This supports a bounded verifier rule, not agent learning.

Only a trusted runner may record a verified failure. The key binds the
workspace, task, full candidate input snapshot and checker version, as well as
the structural Python expression. Whitespace and redundant parentheses are
ignored; semantic equivalents are not recognized. Access is rechecked at
lookup. A miss is not permission, a passing verdict, or proof that an action is
novel. A revision or checker change invalidates the old veto by construction.

Run `python3 -m tools.click_retry_probe` for the scripted controls, or
`python3 -m tools.click_retry_probe --model atlas-qwen-coder-0.5b` using the
[prior pinned CPU server](RESTART_SMOKE_RESULTS.md). No GPU or paid endpoint
was used.
