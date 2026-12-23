# Evaluation contract

Version 2. Stage 1 of the [research plan](RESEARCH_PLAN.md): can a memory learn *when* an
old result applies, and decline when it cannot tell? Everything here is synthetic.
No language model or real repository is involved.

## Interface

`atlas/contract.py` is shared by the engine, baselines and evaluation.

- `record(event)` appends once. A reused ID with other content is an error.
- `recall(query, workspace, budget)` returns a status, evidence IDs, and `needs`, the
  conditions worth checking. Only `applicable` carries an action.
- `history(evidence_id, grants)` returns the original event, if permitted.

| Status | Meaning |
|---|---|
| `applicable` | Permitted, verified evidence supports one action here |
| `stale` | It worked in this repo, but the environment has since changed |
| `conflicting` | Verified runs disagree in this same repo and environment |
| `unknown` | The evidence does not settle it |
| `denied` | Evidence exists but none is permitted. No IDs or counts are returned. This reveals one bit, and `reveal_denied=False` hides it |

Below the confidence cutoff, `unknown` or `stale` may carry a `lead`: the likelier action,
its confidence and its evidence. It is something to verify, never something to apply.

A claim nobody verified is not support. Copies from one source count once.

## Fixture

A world has eight topics, six environment conditions and about 350 chronological
events. Each topic hides a rule linking conditions to the one action that works. Names
are opaque. Noise includes 3% flaky outcomes, 30% unverified claims, 8% missing
conditions, replayed copies and correlated but irrelevant conditions. The store is
closed and reopened halfway.

| Slice | Correct behavior |
|---|---|
| `transfer` (also at 25% and 50% of history) | Right action in a repo never seen before |
| `rare` | Recall an exception seen in early incidents only |
| `override` | Follow a verified local rule over the general one |
| `override_elsewhere`, `override_unverified` | Ignore a neighbor's rule or an unchecked one |
| `shift` | Drop the old success once the deciding condition changes |
| `irrelevant_missing`, `irrelevant_unseen` | Answer: the odd condition does not matter |
| `drift`, `drift_local` | Notice that the outcome changed with no visible cause |
| `condition_missing`, `value_unseen`, `shift_unseen`, `conflict`, `denied` | Decline |

Three families are scored separately. The `inside` rules have shapes the engine can
represent. The `outside` rules do not (pairs of conditions, two exceptions), so they
expose confident errors. In `drift` worlds two topics silently switch actions halfway.

## Scoring

Leads are counted separately and earn nothing. Right answer or right refusal +1, needless refusal 0, wrong or unsupported answer −1.
Raw right answers are always reported next to this net score. Evidence that is invented,
from the future, over budget or not permitted aborts the run. Intervals are 95%
bootstraps over whole worlds.

Baselines get the same permitted, verified, de-duplicated history and the same evidence
budget: no memory, last session, exact replay, a fixed hierarchy, and nearest-episode
voting (plain, with a margin, with a guard that declines on any odd condition, and with
older episodes discounted).
There is no dense-vector baseline yet: conditions here are discrete tokens.

## Gate, fixed before the version 2 held-out run

Version 1 failed condition 1 on 60 worlds. The condition is unchanged. The run now uses
200 worlds per family and a new seed, which was decided before drawing it.

On `inside` worlds, against **every** baseline:

1. Net transfer score is higher, with an interval above zero.
2. Stale answers do not increase against the baseline with the best net transfer score.
3. Unsupported answers do not increase against that same baseline.

On `drift` worlds, against **every** baseline:

4. The overall score is higher, with an interval above zero.
5. The net score on the `drift` slice is higher, with an interval above zero.

Predictions from development data: 1 to 4 pass and 5 fails, because discounting old
episodes gives more right answers on that slice. `outside` has no gate.

## Held-out split

The engine, fixture and margins were frozen first. The seed was then drawn at random and
only its SHA-256 was published in `benchmarks/sealed.json`, beside the hashes of the
frozen files. One agent wrote both lanes, against the original work split, so this
ordering is what separates tuning from testing. An independent fixture author would be
stronger. Once a seed is used to tune anything, it must be replaced.

```sh
python3 -m unittest
python3 -m benchmarks.run --worlds 40                                   # development
python3 -m benchmarks.run --split sealed --worlds 200 --seed-file SEED   # held out
```
