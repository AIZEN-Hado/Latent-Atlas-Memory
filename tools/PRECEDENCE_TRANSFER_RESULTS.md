# A compiled lesson transferred, but archive replay was just as good

The [frozen probe](PRECEDENCE_TRANSFER_PROTOCOL.md) ran two pairs of
conflicting settings through [pinned Click](https://github.com/pallets/click/tree/934813e4d421071a1b3db3973c02fe2721359a6e).
The observed results were explicit > ambient and ambient > default.
The state encoded them in reachability masks [6, 4, 0] and inferred
explicit > default without seeing that pair. No model or embeddings.

In the held-out ConfigParser and ChainMap fixtures, all active layers
started with the same value. Each arm could edit one layer and check
whether that edit affected the result. Cells show correct / wrong /
abstained, out of four.

| Target | Fixed order | Exact record | Full archive replay | Compiled state |
| --- | ---: | ---: | ---: | ---: |
| ConfigParser | 4 / 0 / 0 | 2 / 0 / 2 | 4 / 0 / 0 | 4 / 0 / 0 |
| ChainMap ordinary | 4 / 0 / 0 | 2 / 0 / 2 | 4 / 0 / 0 | 4 / 0 / 0 |
| ChainMap visible override | 0 / 4 / 0 | 0 / 0 / 4 | 0 / 0 / 4 | 0 / 0 / 4 |
| ChainMap invisible override | 0 / 4 / 0 | 0 / 2 / 2 | 0 / 4 / 0 | 0 / 4 / 0 |

The ordinary cases were already solved by fixed precedence. Replay
and compiled state made identical decisions, including the same wrong
edits when the rule changed invisibly. A declared scope mismatch stopped
those wrong proposals but did not teach the local rule. Roles were
human-mapped and the ChainMap modes share one implementation. This is
not an agent success result or a speed comparison.

**Decision:** keep this state advisory. Measure cold start and update
costs across growing revision-tagged histories against indexed replay
with identical budgets and outcomes. Charge build, update, checkpoint
and query costs to each arm. If replay matches both quality and cost,
prefer it instead of adding a persistent layer.

Reproduce: `python3 -m tools.precedence_transfer_probe`.
[Raw rows](precedence_transfer_results.json). Two runs matched byte for
byte. 78 tests passed. No paid compute.
