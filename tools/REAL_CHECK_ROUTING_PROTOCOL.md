# Frozen real-code routing pilot

**Question.** On held-out change mechanisms, does accumulated outcome
history pick a useful live control, compared with fresh evidence and
direct verification? Use the pinned Rich source from the existing
runtime receipt experiment. Config edits below are generated fixtures,
not historical Rich incidents or evidence of agent coding success.

## Design
- Four held-out groups: literal style, interpolation, route selection,
  and environment selection. Each group has four predeclared cases:
  two single regressions (one per channel), one no-regression case, one
  two-regression case. Do not split a group across training and scoring.
- Each direct check uses Rich Theme.from_file and Rich's color parser.
  Record truth with both channels before timing. Check expected
  regressions against these independent observations. Time execution
  again, not lookup of oracle answers.
- A control sees at most one kind of live evidence for both channels:
  selector delta, raw style token, or expanded style token. A control
  can only rank checks; only a live Rich check finds a regression.
- Baselines: direct fixed, direct both in a shared process, and each of
  the three fixed fresh controls. In particular, do not compare history
  only against the weakest fixed control. The historical arm chooses
  one control by held-in first-check detections, with expanded first
  on ties. No held-out labels, branch names or case IDs in its ranking.
- At the one-check cap, primary outcome is hit/miss per failing
  incident, including two-failure incidents counted once. Separately,
  allow one fallback check after a pass, and report first detection and
  measured wall time. Direct-both always checks both and is the
  completeness frontier. Never identify an unrun check as verified.
- Time repeated in-process dispatch, including ranking, selectors,
  parsing and direct checks. Report medians over seven rotated suite
  orders. Exclude import/startup, fixture creation, truth grading,
  and scoring-only instrumentation. Report history fitting time separately.
  Repeats are timing samples, not additional independent cases.
- An architecture win needs both a detection/cost advantage over
  the strong fresh baseline and evidence of generalization beyond
  these four grouped fixtures. Otherwise leave routing experimental.

Run: `python3 -m tools.real_check_routing_probe`. CPU only.
