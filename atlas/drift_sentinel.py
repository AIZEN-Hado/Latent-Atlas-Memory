"""Fresh outcome evidence may steer a check; it cannot verify a receipt."""
from math import comb, fsum


def choose_direction(correct: int, samples: int, *, hurdle: float = .54,
                     alpha: float = .05) -> int:
    """Return +1 (follow), -1 (invert), or 0 (fall back).

    Exact one-sided binomial tests, split alpha across both directions.
    Assumes independent representative probes and a known fixed-policy
    hurdle. Callers own those assumptions. Do not pool dependent repeats.
    """
    if not 1 <= samples <= 128 or not 0 <= correct <= samples:
        raise ValueError("invalid sample counts")
    if not .5 <= hurdle < 1 or not 0 < alpha < 1:
        raise ValueError("invalid hurdle or alpha")

    def tail(at_least: int) -> float:
        return fsum(comb(samples, k) * hurdle**k * (1-hurdle)**(samples-k)
                    for k in range(at_least, samples+1))

    if tail(correct) <= alpha / 2:
        return 1
    if tail(samples-correct) <= alpha / 2:
        return -1
    return 0
