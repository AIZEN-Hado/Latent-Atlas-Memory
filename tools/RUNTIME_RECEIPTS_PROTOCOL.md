# Observe runtime dependencies before reusing a check

Use the pinned Rich source snapshot from the cross-repo probe.
The actual Rich theme loader reads a selector-chosen config in a controlled
fixture process. Compare an unchanged snapshot, unrelated edit, selected
theme edit, selector edit, an optional environment override, and an unread
theme edit. An independent full recheck gives the result for each of two
style groups. Record baseline `open` audit events only within the fixed
test-data root, and bind recorded paths to their initial contents. The
alert-only environment input is known by design and declared explicitly in
one arm; it is **not** discovered by the file hook.

Compare source-only reuse, observed-file reuse with and without the declared
environment key, coarse invalidation on all fixture inputs, and always rerun.
Report stale passes and reruns before timing. Use five whole reuse-phase
timings with rotated arm order. Include revalidation and selected subprocess
checks; exclude archive fetching, receipt setup and independent oracle work.
Timings are local, not universal. The code, interpreter and dependencies
outside the fixture were held fixed. This is a controlled runtime check,
not full tracing, isolation, learning, or evidence that all dynamic inputs
can be captured.

Run `python3 -m tools.runtime_receipts_probe`.
