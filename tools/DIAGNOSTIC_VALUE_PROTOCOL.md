# Pay for a diagnostic only when it can improve a decision

Prior experiments repeatedly found two asymmetries: a plausible cue can
carry no new information (or point to the wrong check), and a more
informative cue can still cost more than it is worth. Treat diagnostics
as an optional investment, not mandatory preprocessing.

Compare paired outcomes of the strongest fixed one-check choice and the
diagnostic-guided choice, with the same downstream check menu and one
behavioral detection attempt. Subtract extra diagnostic cost in units
of one caught regression. The exchange rate is an explicit assumed
tradeoff, not measured wall time. Calibrate on earlier independent draws
from a synthetic world and test on new draws. Give the direct comparator
the true source majority side; do not pick a weak fixed ordering.

Use a one-sided Hoeffding lower bound on paired detection gain for a
single fixed candidate, then subtract cost. Reject duplicate case IDs
as additional data. Select the diagnostic only when that lower bound is
positive and the recorded applicability scope matches. Independent,
representative cases are a precondition; repeated seed variations of a
few real fixtures are not a confidence certificate. This protocol trains
no policy on the held-out cases. Test a cheap diagnostic, low sample count,
excess cost, a strong fixed prior, visible context change and hidden reversal.
A stale but plausible signal can still mislead the gate. That is a test
failure, not a claim that scope versioning solves drift.

Run `python3 -m tools.diagnostic_value_probe`. No real-task gain or measured
speedup is claimed from the synthetic result.
