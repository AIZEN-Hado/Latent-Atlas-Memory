# Current evidence before choosing a check: when it helps, when it hurts

This [frozen diagnostic](LIVE_EVIDENCE_GATE_PROTOCOL.md) used independent
behavior checks on pinned Rich source and controlled config changes.
The old verified event favored checking the alert theme. The new cheap
signal read a selector and raw configured style, without interpreting it
as Rich does. Every policy had the same three-unit ceiling and at most one
live check per recovery. Receipts and verification rules were identical.

| Policy | Regressions found (6 opportunities) | Stale passes | Units spent (7 cases) |
| --- | ---: | ---: | ---: |
| Fixed order | 4 | 0 | 12 |
| History only | 3 | 0 | 12 |
| Current preview only | 4 | 0 | 19 |
| Current preview, history as tie-break | 4 | 0 | 19 |

The preview found both ordinary reversals. It missed the regression hidden
behind an interpolated value that was absent from its raw view, and instead
prioritized a harmless case change. When both fields appeared to change,
history picked the right check in one balanced case and the wrong one in the
other. A missing alert override did not create a reusable pass; all arms
ran the remaining live alert check. No preview or numerical state could
authorize a skip.

**Decision:** do not make preview-based priority the default. It changed
which regressions we caught but did not beat fixed order overall, and spent
more by construction. The result shows why diagnostic validity and
counterfactual test design matter; it does not establish learned
generalization or runtime performance.

Next, measure whether a small set of *independently calibrated* diagnostic
signals justifies routing on disjoint task families. Build realistic,
clock-timed baselines before adding complexity. Keep hard verification and
the whole evidence handoff intact. No paid compute or language model was used.

[Raw trial output](live_evidence_gate_results.json).
