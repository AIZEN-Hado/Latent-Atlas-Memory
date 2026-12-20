# Frozen protocol: does fresh evidence earn its own cost?

The previous result showed that historical calibration cannot see an invisible
reversal. This experiment gives the policy current, independently labeled
sentinel outcomes and asks whether they improve downstream choices after cost.
Freeze this protocol and its runnable generator before scoring.

- Five specified synthetic conditions: stable, representative reversal, weak
  cue, unrepresentative control, and short reversal. The last two are
  deliberate failures: checks at the wrong surface, or too few future decisions
  to spread out their cost.
- Each block begins with 16 independently sampled current verification
  outcomes, then 80 separately drawn target decisions (8 in the short block).
  Every policy faces the same targets. Use 500 independent blocks per
  condition, a frozen seed (4127), and block rather than target as the
  replication unit. These are not real incidents.
- Each target incurs one equally costly final check, omitted from the score for
  every policy. Using a cue adds .04 units per decision; each labeled
  sentinel adds .25 units. These are stipulated units, not runtime timings.
  Report detections, checks' extra cost, net utility per decision, and the
  count of blocks in which fresh-only strictly beats fixed.
- Fixed always selects check 0 (known to detect half in expectation).
  History follows a once-useful cue without checking. Sentinel-veto deploys
  that old direction only when current verification independently supports it.
  Fresh-only can follow either direction or abstain, using current evidence
  alone. A clairvoyant oracle knows the true cue rate and is a ceiling
  reference, not an admissible baseline.
- Fresh direction: one-sided exact binomial tail against .54 (fixed detection
  plus cue cost), with a .025 cutoff per direction. This is conditional on
  independent representative samples and the known fixed hurdle; it is not
  a real-world guarantee. Probe costs are charged even when both directions
  are rejected. This tests paying upfront, not optimal acquisition.
- Interpret a current-only win as evidence for useful live monitoring, not
  learned memory. A visible block boundary is provided for free. The design
  does not yet discover change times or know when probes stopped representing
  production behavior. A cue or its gate cannot authorize receipt reuse.
