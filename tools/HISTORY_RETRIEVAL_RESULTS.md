# Historical retrieval results

This [frozen scripted probe](HISTORY_RETRIEVAL_PROTOCOL.md) tests evidence
selection without a model proposing patches. The 240 cases repeat six
constructed shapes, both known behaviors and 20 seeded distractor mixes.
Those are not 240 independent projects.

| Method | Supported correct | Appropriate abstention | Missed usable history | Unsupported replay |
| --- | ---: | ---: | ---: | ---: |
| No history | 0 | 120 | 120 | 0 |
| Most recent | 0 | 0 | 0 | 240 |
| Topic similarity | 40 | 0 | 0 | 200 |
| Topic similarity + exact revision | 80 | 0 | 0 | 160 |
| Indexed exact topic | 80 | 80 | 40 | 40 |
| Flat scan with registered names | 120 | 120 | 0 | 0 |
| Indexed scan with registered names | 120 | 120 | 0 | 0 |

Revision filtering recovered the current observation when a newer one was
stale, but it did not resolve same-version topic distractors. Exact topic
lookup missed renamed cases and missed a contradiction stored under the other
topic name. Evaluating both registered names together recovered the rename and
abstained on contradictions. This applies only to the fixtures: other kinds of
conflict and unrelated aliases were not tested. Both registered implementations
returned identical observations trial by trial. This is evidence for the
decision rule under known aliases, not an advantage over a correctly
implemented scan, nor learning, privacy assurance, or an agent result.

The [per-shape output](history_retrieval_results.json) is reproducible with
`python3 -m tools.history_retrieval_probe`. Next, learn proposed name
relationships from earlier verified co-occurrence and test disjoint naming
families and false friends before promoting any proposed alias. Keep explicit
scope and conflict checks hard, and compare against the same strongest rule
baseline.
