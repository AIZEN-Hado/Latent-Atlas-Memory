# Latent Atlas Memory

**A growing memory for coding agents. A bounded working context.**

What if a coding agent could remember a failed migration from months ago, recognize why it matters today, and check that the old lesson still applies before acting?

Latent Atlas tests an external memory that learns from experience while the underlying model stays fixed. The goal is not to stuff more history into one prompt. It is to make the size of a prompt stop defining how much history the agent can work with.

```mermaid
flowchart LR
  E[Task outcomes] --> A[Event archive]
  A --> L[Scoped lessons]
  Q[Current task] --> G[Recall and validity check]
  L --> G
  A --> G
  G --> C[Working context]
  C --> R[Agent action and outcome]
  R --> E
```

| Memory | What it keeps | How it is used |
| --- | --- | --- |
| Working | Current task, constraints, and evidence | Small packet rebuilt for each step |
| Learned | Reusable lessons, exceptions, and supporting sources | Retrieve by relevance, then check applicability |
| Archive | Original events, failures, and checkpoints | Demote from default recall without losing the route back |

**What runs today:** a Python/SQLite control that records version-scoped evidence, maintains summaries incrementally, and keeps disagreements explicit. In a local synthetic run, precomputed summaries matched indexed raw lookup on 3,000 queries. At the largest tested workload, lookup took approximately 0.10 s versus 0.99 s for the raw-evidence query. This was not an LLM experiment or a coding-agent speedup.

```sh
python3 -m unittest -v
python3 benchmark.py
```

**What we need to prove:** the same model, with the same retrieval budget, does better on unseen work after learning from prior episodes. In particular it must recover an old relevant exception, reject stale advice, and abstain when it cannot establish applicability.

- [Agent entry point and work split](AGENTS.md)
- [Research plan and architecture](docs/RESEARCH_PLAN.md)
- [Resume from the current checkpoint](docs/STATUS.md)

Everything is a candidate adapter, not a research dependency. The experiment can replace its storage, index, or model if a better design wins.
