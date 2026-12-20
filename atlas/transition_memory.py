"""A small learned state for measured transitions; not an execution permit."""
from dataclasses import dataclass
from fractions import Fraction

Action = tuple[int, int]


def features(action: Action) -> Action:
    if (len(action) != 2 or any(type(x) is not int or not 0 <= x <= 8 for x in action)
            or action == (0, 0)):
        raise ValueError("expected two bounded nonnegative action features, not both zero")
    return action


@dataclass
class TransitionMemory:
    """Accumulate sufficient statistics for a local two-feature outcome model.

    The exact caller-provided context ID is an applicability boundary.
    Fit y = x · weights on verified, deduplicated observations only. Keep
    the source events in a separate archive. A prediction is a hypothesis;
    the model assumes additive effects and cannot detect hidden drift.
    """
    context: str
    aa: int = 0
    ab: int = 0
    bb: int = 0
    ay: int = 0
    by: int = 0
    yy: int = 0

    def observe(self, context: str, action: Action, outcome: int) -> None:
        if not self.context or context != self.context:
            raise ValueError("observation belongs to a different context")
        a, b = features(action)
        if type(outcome) is not int or not 0 <= outcome <= a + b:
            raise ValueError("outcome must be a bounded check failure count")
        self.aa += a * a
        self.ab += a * b
        self.bb += b * b
        self.ay += a * outcome
        self.by += b * outcome
        self.yy += outcome * outcome

    def predict(self, context: str, action: Action) -> Fraction | None:
        a, b = features(action)
        if not self.context or context != self.context:
            return None
        det = self.aa * self.bb - self.ab * self.ab
        if det:
            u = Fraction(self.bb * self.ay - self.ab * self.by, det)
            v = Fraction(self.aa * self.by - self.ab * self.ay, det)
            residual = self.yy - u * self.ay - v * self.by
            prediction = a * u + b * v
        elif self.aa and self.aa * b == self.ab * a:
            residual = self.yy - Fraction(self.ay ** 2, self.aa)
            prediction = Fraction(a * self.ay, self.aa)
        elif not self.aa and self.bb and not a:
            residual = self.yy - Fraction(self.by ** 2, self.bb)
            prediction = Fraction(b * self.by, self.bb)
        else:
            return None
        if residual or not 0 <= prediction <= a + b:
            return None
        return prediction
