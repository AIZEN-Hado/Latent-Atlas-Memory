"""Check that atlas.locate gives exactly the benchmark's learned suggestions.

    python -m benchmarks.history.check_locate HISTORIES PROJECT [SESSIONS]

Replays a project once, feeding the same sessions to the benchmark's learning memory
(full descriptions, no code search) and to atlas.locate.Locator, and compares every
suggestion after the warm-up.
"""
import sys

from atlas.locate import Locator
from benchmarks.history.continual import START
from benchmarks.history.episodes import read, replay
from benchmarks.history.learned import Lexicon, Ranker, candidates
from benchmarks.history.recall import WARMUP, Project


def main(histories, name, limit=300):
    commits = read(f"{histories}/{name}.git")
    first = int(WARMUP * len(commits))
    project, lexicon, model, loc = Project(), Lexicon(), Ranker(START), Locator(weights=START)
    compared = same = 0
    moves_seen = 0
    for step, (commit, alive, renamed) in enumerate(replay(commits)):
        for old, new in list(renamed.items())[moves_seen:]:
            loc.moved(old, new)
        moves_seen = len(renamed)
        loc.renamed.update(renamed)      # replay updates a path moved twice in place
        if not commit["session"]:
            continue
        text = f"{commit['subject']} {commit['body']}"
        changed = commit["source"] + commit["tests"]
        if step >= first and compared < limit:
            project.sync(alive, renamed)
            ours = loc.suggest(text, alive, clock=step)
            picks, pending = {}, []
            for wanted in ("source", "test"):
                rows = candidates(project, text, wanted, alive, renamed, step, None,
                                  picks.get("source", ()), lexicon)
                picks[wanted] = sorted(rows, key=lambda p: (-model.predict(rows[p]), p))[:5]
                gold = set(commit["source"] if wanted == "source" else commit["tests"])
                pending.append([(x, p in gold) for p, x in rows.items()])
            for labelled in pending:
                if any(y for _, y in labelled):
                    model.learn(labelled)
            compared += 1
            same += ours["source"] == picks["source"] and ours["test"] == picks["test"]
            loc.learn(text, changed, alive, clock=step)
        else:
            loc.learn(text, changed, alive, clock=step, train=False)
        lexicon.learn(text, changed)
        project.learn(commit, step)
        if compared >= limit:
            break
    print(f"{name}: {same} of {compared} sessions gave identical suggestions")
    return same == compared


if __name__ == "__main__":
    sys.exit(0 if main(sys.argv[1], sys.argv[2], *map(int, sys.argv[3:4])) else 1)
