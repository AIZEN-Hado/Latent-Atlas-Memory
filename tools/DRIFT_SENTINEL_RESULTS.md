# Drift sentinels: the control has to represent the work

In the [frozen simulation](DRIFT_SENTINEL_PROTOCOL.md), fresh, independently
verified outcomes identified a reversed cue in 462 of 500 blocks. Reversing
the cue beat always selecting the same check after accounting for diagnostic
and sentinel costs. A policy that only vetoed the old cue still lost to fixed:
it paid for the probes but never learned a usable alternative.

| Condition | Fixed | History | Sentinel veto | Fresh only | Oracle | Fresh wins vs fixed |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Stable | 0.498 | 0.859 | 0.786 | 0.786 | 0.859 | 468/500 |
| Representative reversal | 0.498 | 0.058 | 0.448 | 0.785 | 0.862 | 462/500 |
| Weak current cue | 0.498 | 0.461 | 0.448 | 0.447 | 0.498 | 2/500 |
| Unrepresentative control | 0.498 | 0.058 | 0.036 | 0.036 | 0.862 | 0/500 |
| Short reversal | 0.504 | 0.058 | 0.004 | 0.337 | 0.862 | 107/500 |

Values are net utility per decision under stipulated costs, not runtime.
The oracle knows the target distribution and does not buy probes. The
historical policy is best in the stable block (among admissible policies),
and it is badly wrong after reversal. Fresh-only does not use memory at all,
so its win is a **monitoring** result, not a memory result.

Two negative cases matter more than the reversal win:

1. **A control can be real and still be wrong for the work.** When the
   control retained the old behavior but production cases reversed, all 468
   positive gate approvals favored the wrong direction. More controls of
   the same kind would not cure the mismatch.
2. **A useful check can be too expensive to buy.** The short run detected
   the reversed direction in 467 blocks, yet it lost in aggregate after
   costs. Even with perfect direction choice, the stipulated best-case
   gain of .36 per decision needs at least 12 downstream decisions to
   recover the upfront cost of 4. In this simulation, gate uncertainty
   can push the payback point higher.

No direct check was skipped on the strength of a cue. These results presume
the block boundary and the fixed baseline's rate are known. Detection
does not establish transfer to real coding tasks. The benchmark intentionally
does not optimize when or where to buy a control.

## Next decision

Don't integrate this gate as a default or run more variations of the same
simulation. Test whether history can choose **which fresh control to buy**
on a pinned source fixture with distinct controlled changes. Use measured
wall time, group by change rather than by test invocation, and compare
against equally funded direct checks and a fresh-only chooser. If history
doesn't beat fresh-only and the best direct policy, keep only verified
receipts in the runtime and leave adaptive gating experimental.

Reproduce with `python3 -m tools.drift_sentinel_probe`.
[Raw results](drift_sentinel_results.json). CPU only; no paid compute.
