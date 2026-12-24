"""Typed interface shared by the engine, the baselines and the evaluation. Version 3."""
from dataclasses import dataclass, field

STATUSES = ("applicable", "stale", "conflicting", "unknown", "denied")
KINDS = ("episode", "override")
OUTCOMES = ("pass", "fail")


@dataclass(frozen=True)
class Event:
    """One observation. `source` names the independent run, so replayed copies share it."""
    event_id: str
    seq: int
    source: str
    repo: str
    topic: str
    action: str
    claimed: str
    verified: str | None = None          # None: nobody checked the claim
    env: dict = field(default_factory=dict)   # absent keys were not observed
    access: str = "public"
    kind: str = "episode"
    footprint: tuple = ()               # what a verified run used, from atlas.footprint.trace
    notices: tuple = ()                 # deprecation messages that run printed

    def __post_init__(self):
        for name in ("event_id", "source", "repo", "topic", "action", "access"):
            if not isinstance(getattr(self, name), str) or not getattr(self, name):
                raise ValueError(f"{name} must be a non-empty string")
        if self.claimed not in OUTCOMES or self.verified not in (*OUTCOMES, None):
            raise ValueError("outcome must be pass or fail")
        if self.kind not in KINDS:
            raise ValueError("unknown event kind")
        if not all(isinstance(x, str) for pair in self.env.items() for x in pair):
            raise ValueError("environment keys and values must be strings")
        if any(not isinstance(e, (list, tuple)) or len(e) != 6 for e in self.footprint):
            raise ValueError("footprint entries have six fields")
        if not all(isinstance(x, str) for x in self.notices):
            raise ValueError("notices must be strings")
        object.__setattr__(self, "notices", tuple(x[:400] for x in self.notices[:5]))
        object.__setattr__(self, "footprint", tuple(
            (*e[:5], tuple(e[5])) for e in self.footprint))


@dataclass(frozen=True)
class Query:
    query_id: str
    topic: str


@dataclass(frozen=True)
class Workspace:
    repo: str
    env: dict
    grants: frozenset = frozenset({"public"})


@dataclass(frozen=True)
class Recall:
    """`action` is set only when status is applicable. `needs` lists conditions worth checking.

    `lead` is a guess to verify before use, offered with `unknown` or `stale` when one
    action is more likely than not. `confidence` belongs to the action or the lead.
    `missing` says what a remembered solution used that this environment no longer has.
    `hints` repeats what the library said when that solution last worked, often naming the
    replacement. They come from the library, so treat them as leads, not instructions.
    """
    status: str
    action: str | None = None
    evidence: tuple = ()
    needs: tuple = ()
    reason: str = ""
    lead: str | None = None
    confidence: float | None = None
    missing: tuple = ()
    hints: tuple = ()

    def __post_init__(self):
        if self.status not in STATUSES:
            raise ValueError("unknown status")
        if (self.action is not None) != (self.status == "applicable"):
            raise ValueError("exactly the applicable status carries an action")
        if self.lead is not None and self.status not in ("unknown", "stale"):
            raise ValueError("only an undecided recall carries a lead")
