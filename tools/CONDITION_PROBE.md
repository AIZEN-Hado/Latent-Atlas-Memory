# Can the engine learn when a lesson applies?

Run from the repository root with `python3 -m tools.probe_conditions`. No model,
network, package install, or GPU is needed.

The input for one candidate lesson is a stream of prior outcomes: a workspace
identifier, a small feature map, and whether a verified attempt worked. The
implementation searches one- and two-condition rules, ranks them by worst
workspace error, then summed workspace error and rule size, and retains tied
rules. Both predicted outcomes must have matching evidence in multiple
workspaces. At recall it abstains if the rules disagree or a relevant feature is
missing or unseen. This is induction over supplied features, not extraction of
features from raw logs or prose. The engine does not treat predictions as proof.

## Visible CPU probe

Five training workspaces, three disjoint test workspaces, 20 order shuffles;
960 decisions per scenario. The shuffles vary the nearest baseline's tie-breaks,
not the underlying worlds. These are repeated fixture decisions, not independent
samples. The nearest baseline compares the same features by unweighted matching.

| Scenario | Nearest wrong | Learned rule wrong | Learned rule abstained | Learned rule false recommendations |
| --- | ---: | ---: | ---: | ---: |
| Stable relationship | 0 | 0 | 0 | 0 |
| Two clues correlate in training, then disagree | 120 | 0 | 240 | 0 |
| New tool value at test time | 132 | 0 | 480 | 0 |
| Outcome reverses with no visible input change | 960 | 960 | 0 | 240 |

The rule did not improve on nearest search in the easy case. It avoided errors
in the ambiguous cases by returning fewer answers, not by solving more cases.
With an unobserved shift, both methods failed completely. Exact workspace lookup
abstained throughout since all target workspaces were new; the script also reports
a majority baseline. A false recommendation is predicting success for a failing
attempt. The probe is intentionally visible, so it cannot establish a real
agent benefit, a novelty claim, or a production safety guarantee.

## Runtime boundary and next test

Keep learned rules in a separate advisory tier. Filter evidence before fitting,
invalidate any derived artifact when its source permissions narrow, and do not
feed unrestricted model text into verification. None of those serving pieces
is implemented here; the fit API is offline only. Keep exact, verified recall
as a separate mechanism. A positive transfer can suggest a cheap local check,
not bypass it. Refit or retire a rule after local counterevidence instead of
treating lack of detected drift as confidence.

For an independent test, freeze the learner, then evaluate on chronological
streams from unseen repositories with independently selected actions and
features. Compare with nearest, recency, positive exact recall, and no memory
at the same context and verification budget. Track correct recommendations,
false recommendations, abstentions, verification cost, end-task success and
rework. Log failures from both observed shifts and shifts invisible to the
feature extractor. The evaluator should report the coverage/error trade-off,
not count abstention as success.
