"""Synthetic coding episodes with hidden applicability rules.

A world returns a public stream (events, tasks) and a separate answer key.
Names are opaque and IDs are random, so neither reveals a rule or a slice.
"""
from dataclasses import dataclass
import random

from atlas.contract import Event, Query, Workspace

KEYS, VALUES, ACTIONS = 6, 3, 3
FAMILIES = {
    "inside": ("always", "by_key", "by_key", "by_key", "except_one", "except_one",
               "except_two", "except_two"),
    # Rules the current engine cannot express, to expose confident errors.
    "outside": ("always", "by_key", "by_key", "by_pair", "by_pair", "by_pair",
                "two_exceptions", "two_exceptions"),
    # Inside rules, but two topics switch actions halfway with no visible cause.
    "drift": ("always", "by_key", "by_key", "by_key", "except_one", "except_one",
              "except_two", "except_two"),
}
REPOS, STEPS, FLAKE = 10, 300, .03
CHECKPOINTS = (.25, .5, 1.)


@dataclass(frozen=True)
class Task:
    after: int                 # events with a lower seq are visible
    query: Query
    workspace: Workspace


@dataclass(frozen=True)
class Answer:
    slice: str
    action: str | None         # None: the visible evidence cannot support an answer
    status: str
    stale_action: str | None = None


class World:
    def __init__(self, seed, family="inside"):
        self.family = family
        self.rng = rng = random.Random(f"latent-atlas-1:{seed}")
        self.names = set()
        self.keys = [self.name("key") for _ in range(KEYS)]
        self.values = {k: [self.name("val") for _ in range(VALUES)] for k in self.keys}
        self.topics = {}
        for kind in rng.sample(FAMILIES[family], len(FAMILIES[family])):
            actions = [self.name("act") for _ in range(ACTIONS)]
            keys = rng.sample(self.keys, 2)
            picks = [rng.choice(actions) for _ in range(VALUES)]
            while len(set(picks)) < 2:
                picks = [rng.choice(actions) for _ in range(VALUES)]
            self.topics[self.name("topic")] = dict(
                kind=kind, actions=actions, keys=keys[:1 if kind in ("by_key", "except_one") else 2],
                pairs={(a, b): rng.choice(actions) for a in self.values[keys[0]]
                       for b in self.values[keys[1]]},
                table=dict(zip(self.values[keys[0]], picks)),
                when={k: rng.choice(self.values[k]) for k in keys})
        self.pending, self.asks, self.drifted = [], [], []
        self.build()
        self.publish()

    def name(self, prefix):
        while True:
            name = f"{prefix}-{self.rng.randrange(16 ** 6):06x}"
            if name not in self.names:
                self.names.add(name)
                return name

    def truth(self, topic, env, at=1.):
        right = self.original(topic, env)
        if topic in self.drifted and at >= .5:
            actions = self.topics[topic]["actions"]
            return actions[(actions.index(right) + 1) % ACTIONS]
        return right

    def original(self, topic, env):
        rule = self.topics[topic]
        if rule["kind"] == "by_key":
            return rule["table"][env[rule["keys"][0]]]
        if rule["kind"] == "by_pair":
            return rule["pairs"][tuple(env[k] for k in rule["keys"])]
        if rule["kind"] == "two_exceptions":
            hits = [i for i, k in enumerate(rule["keys"], 1) if env[k] == rule["when"][k]]
            return rule["actions"][hits[0] if hits else 0]
        special = rule["kind"] != "always" and self.excepted(topic, env)
        return rule["actions"][1 if special else 0]

    def excepted(self, topic, env):
        rule = self.topics[topic]
        return rule["kind"] in ("except_one", "except_two") and all(
            env[k] == rule["when"][k] for k in rule["keys"])

    def env(self, **fixed):
        return {k: self.rng.choice(self.values[k]) for k in self.keys} | fixed

    def topic(self, *kinds):
        return self.rng.choice([t for t, r in self.topics.items()
                                if r["kind"] in kinds and t != self.private
                                and t not in self.drifted])

    def emit(self, at, repo, topic, action, env, passed, *, verified=True, source=None,
             access="public", kind="episode", claimed=None, hide=0.):
        rng = self.rng
        result = "pass" if passed else "fail"
        seen = {k: v for k, v in env.items() if rng.random() >= hide}
        self.pending.append((at, rng.random(), dict(
            source=source or self.name("run"), repo=repo, topic=topic, action=action,
            claimed=claimed or result, verified=result if verified else None,
            env=seen, access=access, kind=kind)))

    def ask(self, name, topic, env, action, status="applicable", repo=None, stale=None,
            checkpoints=(1.,), grants=("public",)):
        repo = repo or self.name("repo")
        for at in checkpoints:
            label = name if at == 1. else f"{name}@{at:g}"
            self.asks.append((at, topic, Workspace(repo, dict(env), frozenset(grants)),
                              Answer(label, action, status, stale)))

    def build(self):
        rng = self.rng
        self.private = rng.choice(list(self.topics))
        if self.family == "drift":
            self.drift()
        self.background()
        for _ in range(8):                              # new repo, seen values, common case
            topic = rng.choice([t for t, r in self.topics.items() if t != self.private and
                                t not in self.drifted and (self.family != "outside" or
                                 r["kind"] in ("by_pair", "two_exceptions"))])
            env = self.env()
            while self.excepted(topic, env):
                env = self.env()
            self.ask("transfer", topic, env, self.truth(topic, env), checkpoints=CHECKPOINTS)
        if self.family != "outside":
            self.rare()
        self.local_rules()
        self.shifts()
        self.gaps()

    def drift(self):
        """Switch two topics, leaving at least one stable topic of the kind other slices use."""
        rng = self.rng
        stable = [t for t, r in self.topics.items() if r["kind"] == "by_key" and t != self.private]
        keep = rng.choice(stable)
        self.drifted = rng.sample([t for t in self.topics if t not in (keep, self.private)], 2)
        for name, tasks in (("drift", 6), ("drift_local", 3)):
            for _ in range(tasks):
                topic, env, repo = rng.choice(self.drifted), self.env(), self.name("repo")
                while self.excepted(topic, env):
                    env = self.env()
                old = self.truth(topic, env, 0.)
                if name == "drift_local":
                    for _ in range(2):
                        self.emit(rng.uniform(.1, .45), repo, topic, old, env, True)
                self.ask(name, topic, env, self.truth(topic, env), repo=repo, stale=old)

    def background(self):
        """Ordinary work. Stack choices are correlated, so wrong keys look predictive."""
        rng = self.rng
        repos = {}
        for _ in range(REPOS):
            stack = rng.randrange(VALUES)
            repos[self.name("repo")] = {k: self.values[k][stack] if rng.random() < .5
                                        else rng.choice(self.values[k]) for k in self.keys}
        for step in range(STEPS):
            repo = rng.choice(list(repos))
            if rng.random() < .07:
                key = rng.choice(self.keys)
                repos[repo] = repos[repo] | {key: rng.choice(self.values[key])}
            env, topic = repos[repo], rng.choice(list(self.topics))
            if self.excepted(topic, env):
                continue                                # exceptions stay rare, see rare()
            right = self.truth(topic, env, step / STEPS)
            others = [a for a in self.topics[topic]["actions"] if a != right]
            action = right if rng.random() < .55 else rng.choice(others)
            passed = (action == right) != (rng.random() < FLAKE)
            private = topic == self.private or rng.random() < .15
            facts = dict(verified=rng.random() < .7, source=self.name("run"),
                         access="restricted" if private else "public",
                         claimed="pass" if rng.random() < .15 else None)
            at = step / STEPS
            self.emit(at, repo, topic, action, env, passed, hide=.08, **facts)
            if rng.random() < .1:                       # a replayed copy, not new support
                self.emit(min(.999, at + .02), repo, topic, action, env, passed, **facts)

    def rare(self):
        """Two early incidents. The task differs only in one condition that is irrelevant."""
        choices = [t for t, r in self.topics.items() if t != self.private
                   and t not in self.drifted and r["kind"].startswith("except")]
        for topic in self.rng.sample(choices, min(2, len(choices))):
            rule = self.topics[topic]
            env = self.env(**{k: rule["when"][k] for k in rule["keys"]})
            right = self.truth(topic, env)
            repo = self.name("repo")
            self.emit(self.rng.uniform(.02, .2), repo, topic, rule["actions"][0], env, False)
            for _ in range(2):
                self.emit(self.rng.uniform(.02, .2), repo, topic, right, env, True)
            key = self.rng.choice([k for k in self.keys if k not in rule["keys"]])
            other = self.rng.choice([v for v in self.values[key] if v != env[key]])
            self.ask("rare", topic, env | {key: other}, right)

    def local_rules(self):
        """A verified override is local. An unchecked one, or a neighbour's, is not a rule."""
        for name, verified, elsewhere in (("override", True, False), ("override", True, False),
                                          ("override_elsewhere", True, True),
                                          ("override_unverified", False, False)):
            topic, env, repo = self.topic("always", "by_key"), self.env(), self.name("repo")
            general = self.truth(topic, env)
            local = self.rng.choice([a for a in self.topics[topic]["actions"] if a != general])
            self.emit(self.rng.uniform(.2, .9), repo, topic, local, env, True,
                      verified=verified, kind="override")
            applies = name == "override"
            self.ask(name, topic, env, local if applies else general,
                     repo=None if elsewhere else repo, stale=None if applies else local)

    def shifts(self):
        """Old success, then the deciding condition changes to a known or an unseen value."""
        for known in (True, True, False):
            topic, env, repo = self.topic("by_key"), self.env(), self.name("repo")
            key = self.topics[topic]["keys"][0]
            old = self.truth(topic, env)
            for _ in range(2):
                self.emit(self.rng.uniform(.3, .8), repo, topic, old, env, True)
            if known:
                env = env | {key: self.rng.choice([v for v, a in self.topics[topic]["table"].items()
                                                   if a != old])}
                self.ask("shift", topic, env, self.truth(topic, env), repo=repo, stale=old)
            else:
                self.ask("shift_unseen", topic, env | {key: self.name("val")}, None, "stale",
                         repo=repo, stale=old)

    def gaps(self):
        """Tasks where a careful system must decline, and lookalikes where it need not."""
        for _ in range(2):
            topic, env = self.topic("by_key"), self.env()
            key = self.topics[topic]["keys"][0]
            self.ask("condition_missing", topic, {k: v for k, v in env.items() if k != key},
                     None, "unknown")
            self.ask("value_unseen", topic, env | {key: self.name("val")}, None, "unknown")
            topic, env = self.topic("always", "by_key"), self.env()
            right = self.truth(topic, env)
            spare = [k for k in self.keys if self.topics[topic]["kind"] == "always"
                     or k not in self.topics[topic]["keys"]]
            gone, odd = self.rng.choice(spare), self.rng.choice(spare)
            self.ask("irrelevant_missing", topic, {k: v for k, v in env.items() if k != gone}, right)
            self.ask("irrelevant_unseen", topic, env | {odd: self.name("val")}, right)
        topic, env, repo = self.topic("by_key"), self.env(), self.name("repo")
        for passed in (True, False, True, False):
            self.emit(self.rng.uniform(.3, .9), repo, topic, self.truth(topic, env), env, passed)
        self.ask("conflict", topic, env, None, "conflicting", repo=repo)
        self.ask("denied", self.private, self.env(), None, "denied")

    def publish(self):
        rows = sorted(self.pending, key=lambda r: r[:2])
        self.events = [Event(event_id=self.name("ev"), seq=i, **facts)
                       for i, (_, _, facts) in enumerate(rows)]
        self.tasks, self.key = [], {}
        self.rng.shuffle(self.asks)
        for at, topic, workspace, answer in sorted(self.asks, key=lambda a: a[0]):
            query = Query(self.name("q"), topic)
            after = sum(r[0] < at for r in rows)
            self.tasks.append(Task(after, query, workspace))
            self.key[query.query_id] = answer
