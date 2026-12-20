# Receipts can survive a restart without becoming unconditional truth

The [frozen restart protocol](PERSISTED_RECEIPT_PROTOCOL.md) seeds SQLite with
two observed passing checks on pinned public Rich source. Each scenario
reopens the database in a separate reader process. The receipt requires
the exact versions and input values in a trusted declared check contract.
The identical Rich check is also run independently as the scoring oracle.

- **8 reused, 6 live checks, 0 stale passes** across 14 opportunities.
- The original and unrelated edits reused both passes. A changed theme,
  selector, or declared environment value reran the affected check.
- When the relevant environment value could not be established, the reader
  reran that check instead of assuming the setting was unset.
- If cached receipt access was revoked, neither prior pass was reused. The
  already-authorized live checks still ran. Unit tests also cover a
  version mismatch, additional undeclared values, and conflicting outcomes.

This is a controlled test of fail-closed reuse for **declared** inputs. It
cannot prove that the declaration is complete for an arbitrary command, give
permission to run a live check, or guard against input mutations after
validation. This probe does not measure time or agent decision quality.

Reproduce with `python3 -m tools.persisted_receipt_probe`.
[Raw trial output](persisted_receipt_results.json).

Next: combine exact receipt recall, numerical outcome state and the
check-choice loop in one restartable pilot. Give the state advisory use
only; require live verification if the matching receipt is missing.
