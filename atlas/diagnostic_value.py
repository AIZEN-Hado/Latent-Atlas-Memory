"""Conservative, paired utility gate for an optional diagnostic."""
from dataclasses import dataclass
from math import isfinite, log, sqrt
from typing import Iterable


@dataclass(frozen=True)
class PairedOutcome:
    case_id: str
    direct_detected: bool
    diagnostic_detected: bool


@dataclass(frozen=True)
class DiagnosticGate:
    scope: str
    count: int
    mean_gain: float
    lower_net_gain: float
    extra_cost: float

    def use_diagnostic(self, current_scope: str | None) -> bool:
        return bool(current_scope) and current_scope == self.scope and self.lower_net_gain > 0


def calibrate(scope: str, observations: Iterable[PairedOutcome], *,
              extra_cost: float, alpha: float = 0.05) -> DiagnosticGate:
    """Lower-bound net gain under independent, representative paired samples.

    Cost is expressed in units of one caught failure, not seconds. The caller
    must define that exchange rate, bind scope, and separately establish that
    the samples are representative. A scope match is not proof of stationarity.
    Each unique case contributes once. An empty calibration never routes.
    This scores policy choice; it cannot verify a check or grant permissions.
    """
    if not scope or not isfinite(extra_cost) or not 0 <= extra_cost <= 1 or not 0 < alpha < 1:
        raise ValueError("invalid scope, cost or error level")
    unique = {}
    for obs in observations:
        if (not obs.case_id or type(obs.direct_detected) is not bool
                or type(obs.diagnostic_detected) is not bool):
            raise ValueError("expected labeled paired observations")
        key = obs.case_id
        if key in unique and unique[key] != obs:
            raise ValueError("contradictory outcome for one case")
        unique[key] = obs
    n = len(unique)
    if not n:
        return DiagnosticGate(scope, 0, 0.0, float("-inf"), extra_cost)
    mean = sum(o.diagnostic_detected - o.direct_detected for o in unique.values()) / n
    # Differences lie in [-1,+1], hence the range-squared term of four.
    lower = mean - sqrt(2 * log(1 / alpha) / n) - extra_cost
    return DiagnosticGate(scope, n, mean, lower, extra_cost)
