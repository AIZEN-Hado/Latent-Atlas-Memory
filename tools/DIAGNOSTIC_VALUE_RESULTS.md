# Deeper result: a useful cue can still be a bad decision

The [frozen synthetic study](DIAGNOSTIC_VALUE_PROTOCOL.md) compares the
correct source-majority fixed check, always using a diagnostic, and a
conservative paired-evidence gate. Utility is detection fraction minus the
assigned cost of a diagnostic; units are not seconds. The gate derives a
lower bound under independent representative calibration, checks the exact
declared regime, and falls back when the evidence does not cover the cost.
All reported policies get one actual detection attempt.

| Scenario | Fixed utility | Always diagnostic | Gated utility | Choice |
| --- | ---: | ---: | ---: | --- |
| Trustworthy, cheap cue | .470 | .800 | .800 | Diagnostic |
| Too little evidence | .492 | .806 | .492 | Fixed |
| Extra cost exceeds benefit | .500 | .352 | .500 | Fixed |
| Fixed policy already strong | .970 | .780 | .970 | Fixed |
| Visible regime change | .530 | .004 | .530 | Fixed |
| Invisible regime reversal | .506 | -.016 | -.016 | Diagnostic, wrongly |

A conservative gate sacrifices some genuine upside when evidence is sparse.
That is different from claiming the cue does not work. And a strong
calibration result in the old regime does **not** certify a hidden change.
The final case is outside the calibration distribution. The negative score
means the diagnostic cost more than the detection benefit in that fixture.
These are 500 independent simulated draws per evaluation setting under
stipulated rules, not 500 real tasks or a benchmark timing result.

## What is structurally impossible here

Take two equally possible regimes with identical visible context. In one, a
binary cue is right with probability r; in the other, the same cue is right
with probability 1-r. If true causes are balanced and no current
observation distinguishes those regimes, always following the cue cannot
beat one-half detection in the worse regime. Randomizing how often to
follow it does not raise that worst-case ceiling; paying for the cue can
make net utility lower. Old experience and a larger neural network do not
supply the missing observing signal.

## What to build next

Let Atlas propose a diagnostic only when paired, independently collected
evidence shows it can improve the next decision **after cost**, and treat
that result as scoped. For any cue that can silently flip, collect a
small separately verified sentinel outcome or prefer the cheap direct
check if no separating observation exists. Test the sentinel with a
held-out time block where the relationship changes. In real repos, group
by incident or repository rather than treating repeated tests as new
independent observations. Keep this policy advisory and keep receipts as
the only authority for reuse.

Run `python3 -m tools.diagnostic_value_probe`.
[Raw outputs](diagnostic_value_results.json). No paid compute or GPU.
