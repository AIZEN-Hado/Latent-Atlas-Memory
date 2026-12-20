# Does a changed-function diagnostic route real checks?

Start from the pinned Click checkout used for the earlier controlled formatting
pilot. Execute both independent behavioral check groups on clean, mutated,
and harmlessly rewritten snapshots. Inject one or two benign formatting bugs,
not real historical vulnerabilities. The cheap diagnostic compares source text
for the two functions against the input snapshot; it does not run the grader.

For a fresh regression, the compared base is verified clean. For an older
regression, the latest visible change is a harmless edit in another function;
the scope signal is real but it is not a reliable guide to the old failure.
Test both a receipt saying the base failed and a stale clean receipt from
different source bytes. A revision-guarded selector may use the signal only
when the prior clean receipt actually binds to the comparison base. This
is not proof that the latest edit caused the failure.

Compare a counterbalanced fixed check, unguarded change scope, revision-guarded
change scope, and the policy of taking a broad check whenever it fits.
Use the same ceiling of three cost units: scope lookup one, targeted check two,
broad check three when affordable. These are assigned costs, not timings.
All groups are independently verified to score each scenario; evaluation
then replays which groups each policy would have run. Count detected affected
groups (not just any failure), and never infer untested groups passed. The
guard is only a transparent rule, not learned. This is real source with
controlled defects in one repository, not real incident generalization.

Run `python3 -m tools.click_scope_diagnostic`.
