# Coding memory on real project history

## Question

When a coding agent starts a task in a project, can memory of earlier work there point it
to the right files and tests, with nothing but the task description?

## Data

Twelve open-source projects, using commit metadata and file lists only. A session is a
non-merge commit that changed 1 to 5 existing source files and at least one test file: a
focused fix with its regression test. The commit message stands in for the task description.
The answer is the files it changed. Sessions are replayed in time order. Each system sees
only earlier sessions and the files present at the time.

Development: django, sympy, pytest. Held out: scikit-learn, sphinx, astropy, xarray,
matplotlib, requests, pylint, seaborn, flask. In each, 400 sessions after the first 20% of
history are sampled with a fixed seed.

## Systems

Each names 5 source files and 5 test files.

- **path_search**: no memory. Matches description words to file paths, weighted by rarity.
- **recent / frequent**: files changed most recently or most often.
- **memory**: files changed by the 20 most similar past sessions (BM25 on descriptions).
- **memory_existing**: the same, skipping files that no longer exist.
- **atlas**: memory, following files that moved and dropping deleted ones, blended with
  path search (weight 0.6). For tests, it adds tests changed together with its top source
  files in the past.

## Development results

Share of a session's source files found in the top 5:

| | django | sympy | pytest |
|---|---:|---:|---:|
| atlas | 61.1% | 55.6% | 66.7% |
| memory_existing | 57.4% | 51.7% | 58.7% |
| memory | 56.8% | 51.4% | 48.9% |
| path_search | 21.9% | 20.5% | 27.8% |

Removing parts showed that path search gave most of the gain, followed moves helped a little
(1.6 points in pytest) and a change-frequency prior did not help, so it was turned off.
Pairing similar past reports with file-name matching is known in bug-localization research,
so the method itself is not new.

## Gate, fixed before the held-out projects were scored

Intervals are 95% bootstraps over sessions, resampled within each project.

1. Source files: Atlas minus memory_existing has a lower bound above 0.
2. Source files: Atlas divided by path_search has a lower bound of at least 2.
3. Tests: Atlas minus memory_existing has a lower bound above 0.

Predictions: 1 and 2 pass. 3 is uncertain, since development gains on tests were 1 to 2 points.

## Held-out result: all three conditions pass

Scored once on frozen code (commit `763269a`): 9 projects, 3,392 sessions.

| Condition | Result (95% interval) |
|---|---|
| 1. Source files, Atlas minus memory_existing | **+5.6 points** (4.5 to 6.6) |
| 2. Source files, Atlas divided by path_search | **2.45 times** (2.34 to 2.57) |
| 3. Tests, Atlas minus memory_existing | **+6.9 points** (5.9 to 8.0) |

Against plain memory, which still suggests deleted files, the source gain is +8.7 points.
Plain memory's suggestions included 5% (matplotlib) to 44% (flask) files that no longer existed.

| Project | Source: Atlas | memory_existing | path_search | Tests: Atlas | memory_existing |
|---|---:|---:|---:|---:|---:|
| scikit-learn | 61.1% | 54.3% | 37.5% | 66.3% | 58.3% |
| sphinx | 67.6% | 62.2% | 42.1% | 64.1% | 61.3% |
| astropy | 51.3% | 45.3% | 25.7% | 48.8% | 43.1% |
| xarray | 67.2% | 57.0% | 39.2% | 74.3% | 66.5% |
| matplotlib | 66.5% | 62.8% | 29.1% | 71.0% | 66.1% |
| requests | 78.1% | 74.5% | 9.0% | 87.1% | 76.8% |
| pylint | 68.5% | 67.9% | 21.2% | 50.9% | 41.8% |
| seaborn | 70.7% | 67.8% | 14.3% | 77.3% | 68.7% |
| flask | 78.1% | 66.2% | 21.8% | 75.9% | 70.4% |

The prediction for condition 3 was "uncertain". It passed with more room than on development.

## Limits

- Commit messages are written after the fix and often name the module. Real task
  descriptions are vaguer, so every system, path search included, would score lower on them.
- Finding the right files is one part of an agent's task. Whether it raises tasks passed
  needs the agent test in [AGENT_TEST.md](AGENT_TEST.md).
- Pairing similar past reports with file-name matching is a known technique. What this adds
  is a measured, deletion- and move-aware memory for coding agents, tested on held-out projects.

# Version 2: a memory that learns from use, against code search

Version 1 left three weaknesses: commit messages name the code they fix, the no-memory rival
only searched file names, and the memory did not learn. Version 2 answers each.

- **Leak-free descriptions.** Each description is also scored with every word removed that
  names a file or looks like code: identifiers with `_` or `.`, CamelCase, words with digits,
  anything in backticks or followed by brackets, issue numbers, and every word in any file
  path. "fix issue323 - parametrize() of many module-scoped params" becomes "fix of many
  module scoped params". Memory still stores full past descriptions.
- **Code search rival** (`benchmarks/history/code.py`): searches every file's content as it
  was at that point in history, weighting rare identifiers and definitions above uses.
- **Learning memory** (`benchmarks/history/learned.py`, and `atlas/locate.py` for agents):
  similar past tasks, a learned word-to-file vocabulary, path match, code search, change
  history and tests changed with the top files, combined by a logistic model that takes one
  step on every finished task. Every task is predicted before anything is learned from it.
  `benchmarks/history/check_locate.py` confirms the engine and the benchmark agree exactly:
  2,000 of 2,000 pytest tasks and 400 of 400 django tasks.

Two fixes came from that check. Ties are now broken by file name. The benchmark also used to
predict a task's tests after learning from its source files, a small leak in its own favor.

## Development (django, sympy, pytest)

| Learning memory minus | Full descriptions | Leak-free |
|---|---|---|
| code search | +14.1 points (11.9 to 16.3) | +13.5 (11.2 to 15.8) |
| memory that skips missing files | +14.2 (12.0 to 16.4) | +9.4 (7.2 to 11.5), +31% relative |
| the same model frozen | | +4.3 (2.4 to 6.1) |

## Gate, fixed before the held-out projects were scored

The model starts from the weights it ended with on development projects, averaged
(`benchmarks/history/start_weights.json`). The frozen comparison starts from the same weights.

1. Full: minus code search, lower bound above 5 points.
2. Full: minus memory that skips missing files, lower bound above 5 points.
3. Leak-free: above both code search and memory, and at least 15% above memory (lower bounds).
4. Leak-free: minus the same model frozen, lower bound above 0.
5. Full, tests: minus memory that skips missing files, lower bound above 5 points.

Predictions: 1, 2, 3 and 5 pass. 4 is the least certain, since starting from development
weights leaves less to learn.

## Other languages, fixed before any run on them

Nine projects never used for tuning: gin and cobra (Go), express, axios and prettier
(JavaScript or TypeScript), ripgrep and serde (Rust), gson (Java), jekyll (Ruby).
`benchmarks/history/polyglot.py` changes only which files count as source or tests and which
words define a name. Everything else, starting weights included, is the frozen Python
version. The same five conditions apply. Prediction: 1, 2, 3 and 5 pass with smaller margins
than in Python, because the vocabulary and code search were written with Python in mind.

Harness fix before any score existed: the first run crashed at once, because the pattern for
defined names lacked a group that the code index expects. Nothing else changed.

## Version 2 results

Each set was scored once, on the code frozen in `e42b83d` (Python) and `425eb34` plus the crash
fix (other languages). Points are percentage points of a task's files found in five suggestions.

| Condition | 9 held-out Python projects (3,392 tasks) | 9 projects in 5 other languages (2,883 tasks) |
|---|---|---|
| 1. Full, minus code search | **Pass** +12.4 (11.2 to 13.6) | **Pass** +9.6 (8.3 to 10.8) |
| 2. Full, minus memory | **Pass** +15.1 (13.8 to 16.5) | **Pass** +13.0 (11.6 to 14.4) |
| 3. Leak-free, minus code search | **Pass** +13.6 (12.1 to 14.9) | **Pass** +12.5 (11.1 to 13.9) |
| 3. Leak-free, relative to memory | +32% (29 to 36) | +23% (19 to 26) |
| 4. Leak-free, minus the same model frozen | **Pass** +1.7 (0.9 to 2.5) | **Fail** +0.1 (-0.7 to 0.8) |
| 5. Full, tests, minus memory | **Pass** +19.7 (18.4 to 21.2) | **Pass** +13.9 (12.7 to 15.3) |

Share of a task's real files found in five suggestions:

| | Learning memory | Code search | Memory only |
|---|---:|---:|---:|
| Python, source, full | 79.3% | 66.9% | 64.2% |
| Python, source, leak-free | 56.1% | 42.5% | 42.3% |
| Python, tests, full | 75.7% | 58.9% | 55.9% |
| Other languages, source, full | 76.6% | 67.0% | 63.6% |
| Other languages, source, leak-free | 53.9% | 41.4% | 43.9% |
| Other languages, tests, full | 62.4% | 52.1% | 48.4% |

The learning memory beat both rivals on source files in all 18 projects, with full and with
leak-free descriptions.

### Limits

- The nine Python projects had been scored once for version 1, so their version 1 numbers were
  known when version 2 was designed. Nothing was tuned on them. The other-language projects
  are the cleaner test.
- Updating the ranking weights during use adds little: 1.7 points in Python, none measurable
  elsewhere. The gain comes from combining remembered tasks with code search, using weights
  learned beforehand. New tasks still enter the memory in both cases.
- Leak-free text is still written by the person who made the fix. Real issue text could not be
  reached from this workspace, and may be harder or easier.
- Leak-free mode also strips words from code search, which depends on them most.
- Code search here is one ranked lookup. A capable agent searches repeatedly.
- The Java name pattern missed definitions behind `public`, which weakens code search and the
  learning memory alike on gson. `atlas/where.py` includes those modifiers.
- Finding files is not finishing tasks. That needs the agent test.

## Using it

```sh
python3 -m atlas.where REPO "description of the task" [--json]
```

This learns a repository's history into a file inside its `.git` folder, then only new commits.
On django it read 9,744 past tasks in about 4 seconds and answered in about 1 second after
that. It uses the starting weights without updating them, and its move tracking and code
search are close to, not identical to, the benchmark's.
