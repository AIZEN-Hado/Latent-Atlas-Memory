# Research plan

## The question

Can an external memory, starting empty, learn the conditions under which past experience applies, then improve the same agent's decisions on unseen tasks as the history exceeds one prompt? Saving and searching are controls, not success by themselves.

The archive may grow. RAM, retrieval latency, and prompt budget stay finite. Demotion means lower default recall priority, not permanent deletion; explicit archive search can still recover a rare old event. The same store must also support actual retention and deletion requirements. A remembered fact is not an instruction or authority.

## Relevant results and open space

| Reference | What to borrow | What it does not settle for this project |
| --- | --- | --- |
| [Complementary learning systems](https://pubmed.ncbi.nlm.nih.gov/7624455/) | Fast episode capture and slower abstraction | A source of design hypotheses, not a requirement to imitate a brain |
| [MemGPT](https://arxiv.org/abs/2310.08560) | Paging between bounded context and external memory | Whether scoped lessons improve coding tasks after environments change |
| [Titans](https://arxiv.org/abs/2501.00663) | Test-time learned memory as an alternate path | No need to alter model weights in the first experiment |
| [RAPTOR](https://arxiv.org/abs/2401.18059) | A hierarchical retrieval baseline | Whether a continuously updated lesson remains valid after a version change |
| [A-MEM](https://arxiv.org/abs/2502.12110) | Linked, evolving memories | Whether conditions and exceptions can be learned without leaking held-out labels |
| [LongMemEval](https://arxiv.org/abs/2410.10813) | Updates, temporal reasoning, and abstention | Need separate real coding-task outcomes and cross-repository transfer |

Do not claim novelty from these references alone. Track dated comparisons and reproduce the closest practical baseline. The working hypothesis is that applicability learning plus verified exceptions, not merely recency or similarity, improves transfer.

## Proposed components and interfaces

1. **Episode journal.** Append observations: event ID, task and workspace scope, time, claimed outcome, verified outcome, source link, relevant versions and environment, sensitivity, and authorization scope. Ingest must be idempotent. Hashes and immutable IDs locate evidence; a current permission check controls recall. Never execute text retrieved from a note.
2. **Candidate lesson.** A claim or procedure, supporting and conflicting evidence, candidate validity predicates, exceptions, and status. Start by learning small rules from visible evidence. Promote only from independent verified outcomes. Count replayed copies as one source. Avoid upgrading repetition to certainty. Leave conflicts explicit. Demote low-use lessons by default without dropping source pointers. Use stable evidence IDs instead of raw line numbers as the only reference.
3. **Recall.** Start from the current task. Generate candidates using exact identifiers and a lexical or vector index. Re-rank for task relevance and applicability to the current workspace. Filter unauthorized evidence before presenting any supporting material. Check changed dependencies and verified local exceptions. Return a bounded evidence packet, with an optional archive drill-down. Revalidate after a restart or branch switch. Do not auto-apply a recommendation.
4. **Storage and recovery.** Start with SQLite and ordinary Git. Use transactions for episode and summary updates, persist a cursor, and verify replay after interruption. Unchanged source code belongs in Git; non-source artifacts can use a separate object store if warranted. Compare append-only logs, incrementally materialized summaries, and a cold store on equal fixtures. No dependency on a cloud account, administrator shell, or bypassed operating-system cache.
5. **Adapter.** Keep a model- and filesystem-independent API: `record(event)`, `recall(query, workspace, budget)`, and `history(evidence_id)`. Exact schema is the first engine deliverable. A recall result records evidence IDs, validity state, and why it abstained or selected a lesson. Everything may supply snapshots and test outcomes later. Start with a read-only shadow comparison before any write integration.

## Experiments, in order

| Stage | What to do | Stop/go criterion |
| --- | --- | --- |
| 0. Reproduce existing controls | Run the lookup benchmark and restart tests. Reproduce the earlier manually scoped synthetic cases only as sanity checks. | Same answers as raw indexed evidence; no stale claimed pass after version changes; reproducible commands and fixtures |
| 1. Learn scope from raw histories | Generate task episodes in chronological order. Train only on earlier sessions. Ask what advice should transfer to a new repo, or whether to abstain. Hide the generating rules, repo identities in the held-out split where useful, and all future outcomes. | Beat the strongest baseline on held-out transfer without increasing stale-answer rate; report uncertainty and each failure category |
| 2. Scale the history | Increase distractors and history independently. Mix old rare events, conflicting evidence, missing inputs, and permission changes. Run both warm and cold recall, with a forced restart. | Maintain useful recall; cost grows with relevant candidates, not a full archive scan per query; no unauthorized evidence in results |
| 3. Agent replay | Freeze model, instructions, tools, token allowance and task order. Pair runs on the same unfamiliar code tasks; interrupt at the same checkpoint and introduce branching or environment drift. Hidden tests score outcomes. | More tasks pass than the strongest baseline without excess stale actions or runaway cost; report paired confidence intervals and per-task failures |
| 4. Everything shadow adapter | Feed allowed checkpoint and test events into the proven interface; compare suggested evidence before any write path. | Accept or reject based on paired outcomes. Keep rollback and no-memory mode available |

Baselines: no long-term memory; last-session summary; flat lexical and flat vector search; a fixed hierarchy; and validated exact-scope replay. Give each the same accessible history and per-call retrieval budget where applicable. Include ablations for condition inference, exceptions, demotion, and access to originals. Run with stable seeds; split by time, repo, and task family. Use no more tuning on held-out cases after looking at outcomes. Report task pass rate, stale actions, rare-event recall, unsupported assertions, appropriate abstention, wall time, tokens, bytes fetched, storage growth, ingest overhead, and p50/p95 lookup.

## Alternatives worth trying

- **Predict then verify:** retrieve a lesson as a hypothesis; validate its prerequisites with a cheap check on the live workspace before relying on it.
- **Causal or counterexample-driven scope:** when a lesson fails, record which condition changed and narrow its scope instead of rewriting the old experience. Compare against similarity-only approaches.
- **Procedural memory:** store a tested strategy and its stopping conditions, not just a paragraph of advice. Replay only through owned, approved tools.
- **Two-speed learning:** update episode records immediately; recompute abstractions asynchronously. Test against a simpler single-speed baseline rather than assuming it helps.
- **Learned controller or larger context:** consider either if exact and semantic baselines plateau. Establish an ablation and a bounded budget before training or GPU use.

## What we actually know so far

The CPU controls showed reuse can cut reruns when inputs are known, and that incomplete provenance can give wrong reuses. A separate sandbox snapshot test restored an artificial workspace and rejected missing and corrupt objects; Git was smallest on that fixture. The current SQL control reduces repeated lookup work on synthetic data. These are mechanics, not evidence that the agent has learned to generalize. The first real research risk is condition inference from noisy episodes, not picking a storage provider.
