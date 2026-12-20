"""Frozen CPU-only paired replay; run python3 -m tools.drift_sentinel_probe."""
import json
from random import Random

from atlas.drift_sentinel import choose_direction


SCENARIOS = {
    "stable": (.9, .9, 80),
    "representative_reversal": (.1, .1, 80),
    "weak_current_cue": (.5, .5, 80),
    "unrepresentative_control": (.9, .1, 80),
    "short_reversal": (.1, .1, 8),
}
PROBES, BLOCKS = 16, 500
PROBE_COST, CUE_COST = .25, .04


def replay(seed=4127):
    output = {}
    for label, (p_probe, p_work, horizon) in SCENARIOS.items():
        rng = Random(seed)
        names = ("fixed", "history", "sentinel_veto", "fresh_only", "oracle")
        values = {name: [0, 0.] for name in names}
        gates = {-1: 0, 0: 0, 1: 0}
        items = []
        for _ in range(BLOCKS):
            # Dedicated current outcomes, collected before target work.
            direction = choose_direction(sum(rng.random() < p_probe for _ in range(PROBES)), PROBES)
            gates[direction] += 1
            choices = (0, 1, max(0, direction), direction,
                       1 if p_work > .54 else -1 if p_work < .46 else 0)
            hits = [0] * len(names)
            for _ in range(horizon):
                truth = rng.randrange(2)
                cue = truth if rng.random() < p_work else 1-truth
                for i, choice in enumerate(choices):
                    predicted = cue if choice == 1 else 1-cue if choice == -1 else 0
                    hits[i] += predicted == truth
            utilities = []
            for i, (name, choice) in enumerate(zip(names, choices)):
                cost = CUE_COST * horizon * bool(choice)
                if name in {"sentinel_veto", "fresh_only"}:
                    cost += PROBES * PROBE_COST
                values[name][0] += hits[i]
                values[name][1] += cost
                utilities.append((hits[i]-cost)/horizon)
            items.append(utilities[3] - utilities[0])
        total = BLOCKS*horizon
        output[label] = {
            "blocks": BLOCKS, "cases": total, "direction_counts": gates,
            "policies": {k: {"detections": v[0], "cost": round(v[1], 6),
                            "utility": round((v[0]-v[1])/total, 6)}
                         for k, v in values.items()},
            "fresh_wins_over_fixed_blocks": sum(v > 0 for v in items),
        }
    return output


if __name__ == "__main__":
    print(json.dumps(replay(), indent=2, sort_keys=True))
