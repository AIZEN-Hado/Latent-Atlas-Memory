# Digest on arrival

Waiting until the context is full and then summarising loses detail at the worst moment.
Most of what fills a coding session is command output that is read once. `atlas/digest.py`
shortens it before the agent sees it, and the archive keeps the whole text.

## Pass marks, written before the held-out projects were run

Developed on Flask (pytest) and pflag (Go). Held out: click, jinja, werkzeug, attrs (pytest),
more-itertools (unittest), mux and uuid (Go). 25 runs each with a planted bug, or fewer if a
project does not give that many. A digest has at most 3,000 characters.

1. Failing test names: at least 90% kept, in every project.
2. Error messages: at least 75% kept in every project, and at least 20 points more than the
   better of the two plain cuts of the same length, over all runs.
3. The file with the bug: named in the digest at least 85% as often as in the full output,
   over all runs.
4. Size: at least 80% smaller over all runs.
5. The archive returns the full error for at least 90% of the failures searched for.
6. Added after stopping the first attempt before it had any result, because a test with the
   real program showed what Claude Code does with a failed command (it keeps characters 0 to
   5,000 and 25,000 to 30,000 and drops the rest, the end included): over all runs the digest
   keeps more test names and more error messages than that view does, in fewer characters.

## Result: five of six pass

| Project | Runs | Names: digest | Names: Claude Code | Errors: digest | Errors: Claude Code | Errors: best plain cut |
|---|---|---|---|---|---|---|
| click | 25 | 89.6 | 43.2 | 88.0 | 37.2 | 66.8 |
| jinja | 25 | 73.7 | 32.2 | 80.3 | 24.4 | 48.8 |
| werkzeug | 25 | 94.7 | 22.4 | 90.2 | 5.8 | 68.4 |
| attrs | 25 | 100.0 | 42.7 | 95.9 | 27.0 | 51.0 |
| more-itertools | 8 | 100.0 | 56.2 | 87.5 | 44.8 | 80.2 |
| mux | 25 | 76.8 | 56.8 | 77.9 | 36.2 | 6.2 |
| uuid | 25 | 100.0 | 88.0 | 89.3 | 83.7 | 11.7 |
| All | 158 | 89.7 | 48.0 | 87.2 | 36.2 | 44.1 |
| All, up to 30 failing tests | 130 | 99.4 | 54.0 | 94.4 | 40.2 | 52.9 |

All figures are percent, averaged over runs. A digest averages 2,234 characters, Claude Code's
own view 9,922.

1. **Missed.** Names kept: click 89.6, jinja 73.7, mux 76.8. With up to 30 failing tests
   (130 of 158 runs) it is 99.4. With hundreds, the names do not fit in 3,000 characters; the
   digest then says how many are left out.
2. Passed: lowest project 77.9; 87.2 overall against 44.1 for the better plain cut.
3. Passed, barely: 85.8% as often as the full output (which names the file in only 49%).
4. Passed: 98.6% smaller than the raw output.
5. Passed: 97.3%.
6. Passed: 87.2 against 36.2 for errors, 89.7 against 48.0 for names, in under a quarter of the
   space. Claude Code's view showed no reason at all in 71 of 154 runs, the digest in 2.

more-itertools ran 8 times, not 25: bugs in an iterator library loop forever and ran the
machine out of memory. The first attempt was stopped and repeated with a memory cap.

## What was tested with the real program

Claude Code 2.1.358 ran against a stand-in for the model API on the same machine, so no model
was used. The hook rewrites the command, the failure stays a failure, the digest is what gets
sent, and the user's deny and allow rules still decide. On Flask with one planted bug, plain
Claude Code sent 10,040 characters with no error in them; with the hook it sent 2,752 with the
14 failing tests and 8 reasons.

This also found that hooks for successful tools are not called when a command fails, so the
archive hook had been missing every failed command. Fixed (`PostToolUseFailure`).

## Limits

- No model was used, so this shows what the agent is given, not that it fixes more bugs.
- The planted bugs are single changed operators and returns, run with default or `-v` output.
  Agents often add `| tail` themselves; such commands are left alone.
- Only test, build and lint commands are shortened. Files the agent reads are not, and they are
  a large share of most sessions. This slows the filling of the context; it does not end it.
- Shortening output is not a new idea. RTK does it for many commands, and CoACT (2026) and
  Squeez (2026) do it with trained models. RTK was not run here, so nothing is claimed
  against it. New here: the measurement of what Claude Code drops, choosing lines by the facts
  they add with no per-tool parser, and the link to a searchable archive.
