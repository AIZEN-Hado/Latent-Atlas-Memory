"""Use learned memory to prioritize local checks, never to certify a result."""
from collections.abc import Callable
from dataclasses import dataclass
from enum import Enum


class Probe(str, Enum):
    # Only a verified counterexample to a *necessary* condition is a veto.
    COUNTEREXAMPLE = "counterexample"
    CLEAR = "clear"
    UNKNOWN = "unknown"


@dataclass(frozen=True)
class Verification:
    passed: bool
    stage: str


def verify_transfer(suggestion: bool | None, *,
                    probe: Callable[[], Probe],
                    full_check: Callable[[], bool]) -> Verification:
    """Verify one candidate against one caller-bound snapshot.

    Callbacks are trusted, not selected from memory text. The caller binds both
    callbacks and any subsequent use to exactly the same inputs. A timeout or
    exception propagates without a verdict. Cheap positive/unknown findings can
    never substitute for the full check, and a learned negative is not a veto.
    """
    if suggestion is True:
        finding = probe()
        if not isinstance(finding, Probe):
            raise TypeError("probe must return a Probe")
        if finding is Probe.COUNTEREXAMPLE:
            return Verification(False, "counterexample")
    passed = full_check()
    if type(passed) is not bool:
        raise TypeError("full check must return bool")
    return Verification(passed, "full")
