"""Paired utility evaluation with distribution shifts and separate test outcomes."""
import json
import random

from atlas.diagnostic_value import PairedOutcome, calibrate


def sample(seed, size, a_probability, reliability):
    rng = random.Random(seed)
    for i in range(size):
        fault_a = rng.random() < a_probability
        diagnostic_a = fault_a if rng.random() < reliability else not fault_a
        # Give the fixed comparator the correct majority-class choice for the
        # stable source. Truth is the simulated live checker, not the hint.
        direct_a = a_probability >= 0.5
        yield PairedOutcome(f"{seed}:{i}", direct_a == fault_a, diagnostic_a == fault_a)


def measure(rows, use_diag, extra_cost):
    hits = sum(row.diagnostic_detected if use_diag else row.direct_detected for row in rows)
    return {"detections": hits, "trials": len(rows),
            "utility_per_trial": round(hits / len(rows) - (extra_cost if use_diag else 0), 4)}


def run():
    rows = []
    for index, (case, n, p, accuracy, cost, test_acc, scope) in enumerate((
        ("trustworthy-cheap", 512, 0.50, 0.90, 0.10, 0.90, "v1"),
        ("too-little-evidence", 24, 0.50, 0.90, 0.10, 0.90, "v1"),
        ("cost-exceeds-return", 512, 0.50, 0.90, 0.55, 0.90, "v1"),
        ("strong-fixed-prior", 512, 0.95, 0.90, 0.10, 0.90, "v1"),
        ("visible-regime-change", 512, 0.50, 0.90, 0.10, 0.10, "v2"),
        ("invisible-regime-change", 512, 0.50, 0.90, 0.10, 0.10, "v1"),
    )):
        train = list(sample(2010 + index, n, p, accuracy))
        test = list(sample(9110 + index, 500, p, test_acc))
        gate = calibrate("v1", train, extra_cost=cost)
        use = gate.use_diagnostic(scope)
        rows.append({"case": case, "calibration_pairs": gate.count, "calibration_gain": round(gate.mean_gain, 4),
                     "lower_net_gain": round(gate.lower_net_gain, 4), "selected": "diagnostic" if use else "fixed",
                     "fixed_only": measure(test, False, cost),
                     "always_diagnostic": measure(test, True, cost),
                     "gated": measure(test, use, cost)})
    return {"synthetic_only": True, "utility": "detection minus diagnostic cost", "cases": rows}


if __name__ == "__main__":
    print(json.dumps(run(), indent=2))
