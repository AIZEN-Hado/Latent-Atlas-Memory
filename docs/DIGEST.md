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
