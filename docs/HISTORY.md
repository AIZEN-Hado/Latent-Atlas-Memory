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
