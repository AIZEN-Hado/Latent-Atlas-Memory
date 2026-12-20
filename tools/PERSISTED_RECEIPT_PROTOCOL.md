# Restart-safe check reuse with complete declared inputs

Use a versioned check contract, an exact set of required input values, and a
trusted observed pass or fail. Unknown, missing, unexpected, changed, conflicting
or inaccessible inputs cannot yield a reusable pass. The caller must encode a
known unset environment key differently from an unknown key. The caller is
responsible for providing complete safe fingerprints and immutable inputs
through check execution; this API does not manage permissions to rerun checks.

Write actual verified Rich theme checks to SQLite in one process. Open a
fresh recovery process per fixture, then score its claimed outcomes with
independently rerun checks. Test unchanged inputs, unrelated edits, theme and
selector changes, a declared environment change, a missing environment input,
and revoked read access to the cached receipt. Permission to run the live
public fixture is independent of permission to read the receipt. Do not expose
receipt payloads or treat a cache miss as a failing check.

Run `python3 -m tools.persisted_receipt_probe`. Report reused, rerun, and stale
passes. This fixture uses a trusted explicit recipe for which source and runtime
values to bind; it is not automatic proof that a runtime trace is complete.
Timing was measured separately in the earlier Rich probe; this restart check
does not claim a restart acceleration or agent improvement.
