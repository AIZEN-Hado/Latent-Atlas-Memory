"""Controls. All see the same permitted, verified, de-duplicated history and budget."""
from atlas.contract import Recall
from atlas.engine import Atlas, _changed, _one_per_source


class Baseline(Atlas):
    """Reuse storage and permissions only. Each control makes its own decision."""
    def recall(self, query, workspace, budget=8):
        visible = self._select("topic=?", (query.topic,), workspace.grants)
        checked = _one_per_source([e for e in visible if e.verified])
        action, used = self.decide(checked, workspace, budget)
        if action is None:
            return Recall("unknown")
        return Recall("applicable", action, tuple(e.event_id for e in used[:budget]))

    def decide(self, events, workspace, budget):
        return None, []


class NoMemory(Baseline):
    pass


class LastSession(Baseline):
    """Repeat the newest outcome from this repo, or the newest anywhere."""
    def decide(self, events, workspace, budget):
        local = [e for e in events if e.repo == workspace.repo]
        newest = (local or events)[-1:]
        return (newest[0].action, newest) if newest and newest[0].verified == "pass" else (None, [])


def override(events, workspace):
    found = [e for e in events if e.kind == "override" and e.verified == "pass"
             and e.repo == workspace.repo]
    return (found[-1].action, found[-1:]) if found else None


def vote(weighted, margin=0.):
    """Passes support an action and failures count against it."""
    total, size = {}, 0.
    for weight, e in weighted:
        total[e.action] = total.get(e.action, 0.) + (weight if e.verified == "pass" else -weight)
        size += weight
    ranked = sorted(total.items(), key=lambda x: (-x[1], x[0]))
    if not ranked or ranked[0][1] <= 0:
        return None, []
    lead = ranked[0][1] - max(0., ranked[1][1] if len(ranked) > 1 else 0.)
    if lead <= margin * size:
        return None, []
    return ranked[0][0], [e for _, e in weighted if e.action == ranked[0][0]]


class ExactReplay(Baseline):
    """Reuse a result only from an identical, fully observed environment."""
    def decide(self, events, workspace, budget):
        same = [e for e in events if e.kind == "episode" and e.env == workspace.env]
        return override(events, workspace) or vote([(1., e) for e in same])


class Hierarchy(Baseline):
    """This repo and environment, then this repo, then the topic majority."""
    def decide(self, events, workspace, budget):
        local = [e for e in events if e.repo == workspace.repo]
        rest = [e for e in events if e.kind == "episode"]
        for level in ([e for e in local if not _changed(e.env, workspace.env)], local, rest):
            action, used = vote([(1., e) for e in level])
            if action:
                return action, used
        return None, []


class Similar(Baseline):
    """Vote among the nearest episodes, with a declining margin tuned on development."""
    margin = 0.
    half_life = None                     # in events; None ignores age

    def decide(self, events, workspace, budget):
        def near(e):
            same = sum(workspace.env.get(k) == v for k, v in e.env.items())
            fresh = .5 ** ((newest - e.seq) / self.half_life) if self.half_life else 1.
            return (same + (e.repo == workspace.repo)) * fresh
        newest = max((e.seq for e in events), default=0)
        rest = [e for e in events if e.kind == "episode"]
        top = sorted(rest, key=lambda e: (-near(e), -e.seq))[:budget]
        return override(events, workspace) or vote([(near(e), e) for e in top], self.margin)


class Guarded(Similar):
    """Similar, but declines whenever any condition is missing or was never seen."""
    def decide(self, events, workspace, budget):
        seen = {}
        for e in events:
            for k, v in e.env.items():
                seen.setdefault(k, set()).add(v)
        if any(workspace.env.get(k) not in values for k, values in seen.items()):
            return override(events, workspace) or (None, [])
        return super().decide(events, workspace, budget)
