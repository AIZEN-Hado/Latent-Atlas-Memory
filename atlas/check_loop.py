"""Run approved checks under a budget; memory ranks, receipts verify."""
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from fractions import Fraction
from uuid import uuid4

from .check_receipts import CheckContract, record_check, reusable_pass
from .store import Store
from .transition_memory import Action, TransitionMemory

Values = Mapping[str, str | None]


@dataclass(frozen=True)
class CheckJob:
    key: str
    action: Action
    cost: int
    contract: CheckContract
    read_values: Callable[[], Values]
    run_live: Callable[[], bool]
    allow_live: bool = False


@dataclass(frozen=True)
class Observation:
    job: str
    status: str
    receipt_written: bool = False


@dataclass(frozen=True)
class Batch:
    results: tuple[Observation, ...]
    spent: int


def run_batch(store: Store, workspace: str, scope: str, jobs: Sequence[CheckJob], *,
              budget: int, context: str, state: TransitionMemory | None = None) -> Batch:
    """Run only caller-approved jobs. This is not execution authorization.

    Inputs must remain stable during each decision. Re-read around checks and
    receipt lookups to catch observable changes, not to claim atomic snapshots.
    An incomplete input set can permit a live check, never a cached pass.
    """
    if type(budget) is not int or budget < 0:
        raise ValueError("budget must be a nonnegative integer")
    if len({job.key for job in jobs}) != len(jobs):
        raise ValueError("check IDs must be unique")
    if any(type(job.cost) is not int or job.cost <= 0 for job in jobs):
        raise ValueError("check costs must be positive integers")
    outcomes = []
    pending = []
    for job in jobs:
        current = dict(job.read_values())
        if (reusable_pass(store, job.contract, workspace, current)
                and current == dict(job.read_values())):
            outcomes.append(Observation(job.key, "verified-cache-pass"))
        elif job.allow_live:
            pending.append(job)
        else:
            outcomes.append(Observation(job.key, "live-not-authorized"))

    def priority(job):
        estimate = state.predict(context, job.action) if state is not None else None
        return Fraction(estimate or 0, job.cost) if estimate is not None else Fraction(0)

    spent = 0
    for job in sorted(pending, key=priority, reverse=True):
        if spent + job.cost > budget:
            outcomes.append(Observation(job.key, "budget-deferred"))
            continue
        before = dict(job.read_values())
        spent += job.cost
        verdict = job.run_live()
        if type(verdict) is not bool:
            outcomes.append(Observation(job.key, "inconclusive"))
            continue
        if before != dict(job.read_values()):
            outcomes.append(Observation(job.key, "inputs-changed"))
            continue
        complete = job.contract.bind(before) is not None
        if complete:
            record_check(store, job.contract, workspace, event_id=uuid4().hex, scope=scope,
                         values=before, passed=verdict)
        outcomes.append(Observation(job.key, "live-pass" if verdict else "live-fail", complete))
    return Batch(tuple(outcomes), spent)
