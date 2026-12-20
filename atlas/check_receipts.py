"""Persist independently verified check outcomes under complete declared inputs."""
from collections.abc import Mapping
from dataclasses import dataclass

from .store import Evidence, Query, State, Store

SCHEMA = "check-receipt/v1"


@dataclass(frozen=True)
class CheckContract:
    check: str
    version: str
    required: frozenset[str]

    def bind(self, values: Mapping[str, str | None]):
        # Missing, extra, or explicitly unknown inputs do not form a receipt.
        # A *known* unset value must be explicitly encoded by the caller.
        if (not self.check or not self.version or not self.required or self.required != values.keys()
                or not all(type(k) is str and k for k in self.required)
                or not all(type(v) is str and v for v in values.values())):
            return None
        return (("receipt-format", SCHEMA), ("check-version", self.version),
                *(("input:" + k, values[k]) for k in sorted(self.required)))


def record_check(store: Store, contract: CheckContract, workspace: str, *,
                 event_id: str, scope: str, values: Mapping[str, str | None], passed: bool) -> None:
    """Trusted runner only: call after a real result on the supplied inputs."""
    bound = contract.bind(values)
    if bound is None or type(passed) is not bool:
        raise ValueError("a verified receipt needs a complete contract and a check verdict")
    store.record(Evidence(event_id, workspace, "check-receipt:" + contract.check,
                          scope, bound, "pass" if passed else "fail", True))


def reusable_pass(store: Store, contract: CheckContract, workspace: str,
                  values: Mapping[str, str | None]) -> bool:
    """False means recheck if separately authorized, not that the check failed."""
    bound = contract.bind(values)
    if bound is None:
        return False
    found = store.recall(Query(workspace, "check-receipt:" + contract.check, bound))
    return found.state is State.APPLICABLE and found.claim == "pass"
