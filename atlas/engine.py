"""SQLite evidence journal with conditional recall. Standard library only."""
import json
import sqlite3

from atlas.contract import Event, Recall
from atlas.rules import CHANGE, infer_over_time

SCHEMA = """
CREATE TABLE IF NOT EXISTS events(
    event_id TEXT PRIMARY KEY, seq INTEGER NOT NULL, source TEXT NOT NULL,
    repo TEXT NOT NULL, topic TEXT NOT NULL, action TEXT NOT NULL,
    claimed TEXT NOT NULL, verified TEXT, env TEXT NOT NULL,
    access TEXT NOT NULL, kind TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS by_topic ON events(topic,access,seq);
"""
COLUMNS = "event_id,seq,source,repo,topic,action,claimed,verified,env,access,kind"


class Atlas:
    def __init__(self, path, threshold=.8, max_terms=2, overrides=True, reveal_denied=True,
                 change=CHANGE):
        self.db = sqlite3.connect(path)
        self.db.executescript(SCHEMA)
        self.threshold, self.max_terms, self.change = threshold, max_terms, change
        self.overrides, self.reveal_denied = overrides, reveal_denied

    def close(self):
        self.db.close()

    def record(self, event):
        """Append once. The same ID with other content is an error, never an update."""
        row = (event.event_id, event.seq, event.source, event.repo, event.topic, event.action,
               event.claimed, event.verified, json.dumps(event.env, sort_keys=True),
               event.access, event.kind)
        with self.db:
            old = self.db.execute(f"SELECT {COLUMNS} FROM events WHERE event_id=?",
                                  (event.event_id,)).fetchone()
            if old is None:
                self.db.execute(f"INSERT INTO events({COLUMNS}) VALUES({','.join('?' * 11)})", row)
            elif old != row:
                raise ValueError("event ID reused with different content")

    def history(self, evidence_id, grants=frozenset({"public"})):
        """The original event, or None whether it is absent or not permitted."""
        rows = self._select("event_id=?", (evidence_id,), grants)
        return rows[0] if rows else None

    def recall(self, query, workspace, budget=8):
        if budget < 1:
            raise ValueError("budget must allow at least one piece of evidence")
        visible = self._select("topic=?", (query.topic,), workspace.grants)
        checked = _one_per_source([e for e in visible if e.verified])
        local = [e for e in checked if e.repo == workspace.repo]

        if self.overrides:
            rule = max((e for e in local if e.kind == "override" and e.verified == "pass"),
                       key=lambda e: e.seq, default=None)
            if rule:
                moved = _changed(rule.env, workspace.env)
                if moved:
                    return Recall("stale", None, (rule.event_id,), moved,
                                  "local override predates an environment change")
                return Recall("applicable", rule.action, (rule.event_id,), (),
                              "verified local override")

        episodes = [e for e in checked if e.kind == "episode"]
        here = [e for e in local if e.kind == "episode" and e.env and not
                _changed(e.env, workspace.env)]
        for action in sorted({e.action for e in here}):
            passed = [e for e in here if e.action == action and e.verified == "pass"]
            failed = [e for e in here if e.action == action and e.verified == "fail"]
            if passed and failed and 3 * min(len(passed), len(failed)) > max(len(passed), len(failed)):
                pairs = [e for two in zip(passed, failed) for e in two]
                return Recall("conflicting", None, _ids(pairs, budget), (),
                              "verified runs disagree in this environment")

        mass, open_keys, start = infer_over_time(
            [(e.env, e.action, e.verified == "pass") for e in episodes],
            workspace.env, self.max_terms, self.change)
        current = episodes[start:]
        since = " since an apparent change" if start else ""
        best = max(sorted(mass), key=mass.get, default=None)
        if best is not None and mass[best] >= self.threshold and any(
                e.action == best and e.verified == "pass" for e in current):
            return Recall("applicable", best, self._packet(current, best, workspace, budget), (),
                          f"rules agree{since}", confidence=round(mass[best], 4))

        lead = {}
        if best is not None and mass[best] >= .5:
            lead = dict(lead=best, confidence=round(mass[best], 4))
        support = self._packet(current, best, workspace, budget) if lead else ()

        needs = tuple(sorted((k for k, p in open_keys.items() if p >= .1),
                             key=lambda k: -open_keys[k]))
        old = [e for e in local if e.verified == "pass" and _changed(e.env, workspace.env)]
        if old:
            return Recall("stale", None, _ids(old[::-1], budget), needs,
                          "earlier success here predates an environment change", **lead)
        if not visible and self.reveal_denied and self.db.execute(
                "SELECT 1 FROM events WHERE topic=? LIMIT 1", (query.topic,)).fetchone():
            return Recall("denied", reason="no permitted evidence")
        return Recall("unknown", None, support, needs,
                      f"evidence does not settle the conditions{since}", **lead)

    def _select(self, where, values, grants):
        marks = ",".join("?" * len(grants))
        rows = self.db.execute(f"""SELECT {COLUMNS} FROM events WHERE {where}
            AND access IN ({marks}) ORDER BY seq,event_id""", (*values, *sorted(grants)))
        return [Event(*r[:8], json.loads(r[8]), *r[9:]) for r in rows]

    @staticmethod
    def _packet(episodes, action, workspace, budget):
        """Closest support first, keeping one slot for the closest counterexample."""
        def near(e):
            return (-sum(workspace.env.get(k) == v for k, v in e.env.items()), -e.seq)
        tried = sorted((e for e in episodes if e.action == action), key=near)
        support = [e for e in tried if e.verified == "pass"]
        against = [e for e in tried if e.verified == "fail"][:1 if budget > 1 else 0]
        return _ids(support[:budget - len(against)] + against, budget)


def _one_per_source(events):
    """A replayed copy is the same observation, so keep the newest from each source."""
    return sorted({(e.source, e.action, e.kind): e for e in events}.values(), key=lambda e: e.seq)


def _changed(then, now):
    return tuple(sorted(k for k in then if k in now and then[k] != now[k]))


def _ids(events, budget):
    return tuple(e.event_id for e in events[:budget])
