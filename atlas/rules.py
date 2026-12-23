"""Infer which conditions decide an outcome, and how sure the evidence makes us.

Every hypothesis is a small rule: one action always works, one key chooses the
action, or a default has a single exception on one or two keys. Each gets a
prior that charges for its free choices and a likelihood that tolerates noise.
A rule says nothing about values of its own keys that were never observed.
The mass is conditional on this vocabulary. It stays high when the true rule has
another shape, which docs/EVALUATION.md measures as the "outside" family.

A rule can also change silently. infer_over_time weighs "one rule throughout" against
"one rule until some point, then another", and answers from the later part.
"""
from itertools import combinations
from math import exp, log

NOISE = .05
CHANGE = .05                             # prior that a topic changed once
SIDE = 4                                 # fewest rows on each side of a change
CUTS = 12                                # most change points tried, whatever the history
CLASS_PRIOR = {"always": .3, "by_key": .3, "except_one": .25, "except_two": .15}


def _fit(rows, actions):
    """Log-likelihood of recommending each action throughout these rows."""
    hit, miss = log(1 - NOISE), log(NOISE)
    return {a: sum(hit if (tried == a) == passed else miss for _, tried, passed in rows)
            for a in actions}


def infer(rows, env, max_terms=2):
    """rows: (env, action, passed). Return ({action: mass}, {key: undecided mass}, log evidence)."""
    actions = sorted({r[1] for r in rows})
    if not actions:
        return {}, {}, 0.
    n = len(actions)
    seen = {}
    for known, _, _ in rows:
        for key, value in known.items():
            seen.setdefault(key, set()).add(value)
    blank = log(.5)                      # the rule cannot say what this row predicts
    scored = [(log(CLASS_PRIOR["always"] / n) + ll, a, ())
              for a, ll in _fit(rows, actions).items()]

    for key, values in seen.items():
        prior = CLASS_PRIOR["by_key"] / len(seen)
        total = log(prior) + blank * sum(key not in r[0] for r in rows)
        choice = None
        for value in values:
            cell = _fit([r for r in rows if r[0].get(key) == value], actions)
            top = max(cell.values())
            total += log(sum(exp(v - top) for v in cell.values()) / n) + top
            if env.get(key) == value:
                choice = [(v - top, a) for a, v in cell.items()]
        if choice is None:
            scored.append((total, None, (key,)))
        else:
            whole = log(sum(exp(w) for w, _ in choice))
            scored += [(total + w - whole, a, ()) for w, a in choice]

    terms = [((k, v),) for k in seen for v in sorted(seen[k])]
    pairs = [(a[0], b[0]) for a, b in combinations(terms, 2) if a[0][0] != b[0][0]]
    for name, conditions in (("except_one", terms), ("except_two", pairs))[:max_terms]:
        if n < 2 or not conditions:
            continue
        prior = log(CLASS_PRIOR[name] / len(conditions) / (n * (n - 1)))
        for condition in conditions:
            split = {True: [], False: [], None: []}
            for r in rows:
                split[_matches(condition, r[0])].append(r)
            if not split[True]:
                continue
            inside, outside = _fit(split[True], actions), _fit(split[False], actions)
            base = prior + blank * len(split[None])
            here = _matches(condition, env)
            missing = tuple(k for k, _ in condition if env.get(k) not in seen[k])
            for default in actions:
                for special in actions:
                    if default == special:
                        continue
                    weight = base + inside[special] + outside[default]
                    if missing:
                        scored.append((weight, None, missing))
                    else:
                        scored.append((weight, special if here else default, ()))

    top = max(s[0] for s in scored)
    mass, open_keys, whole = {}, {}, 0.
    for weight, action, missing in scored:
        p = exp(weight - top)
        whole += p
        if action is not None:
            mass[action] = mass.get(action, 0.) + p
        for key in missing:
            open_keys[key] = open_keys.get(key, 0.) + p
    return ({a: p / whole for a, p in mass.items()},
            {k: p / whole for k, p in open_keys.items()},
            top + log(whole))


def infer_over_time(rows, env, max_terms=2, change=CHANGE):
    """Rows in time order. Also return the likely start of the current rule (0: no change)."""
    options = [(0, *infer(rows, env, max_terms))]
    room = len(rows) - 2 * SIDE
    cuts = range(SIDE, len(rows) - SIDE + 1, max(2, -(-(room + 1) // CUTS)))
    if change and cuts:
        options[0] = (*options[0][:3], options[0][3] + log(1 - change))
        for cut in cuts:
            before = infer(rows[:cut], env, max_terms)[2]
            mass, open_keys, after = infer(rows[cut:], env, max_terms)
            options.append((cut, mass, open_keys, before + after + log(change / len(cuts))))
    top = max(o[3] for o in options)
    weights = [exp(o[3] - top) for o in options]
    whole = sum(weights)
    mass, open_keys = {}, {}
    for weight, (_, by_action, by_key, _) in zip(weights, options):
        for total, part in ((mass, by_action), (open_keys, by_key)):
            for name, p in part.items():
                total[name] = total.get(name, 0.) + p * weight / whole
    changed = 1 - weights[0] / whole
    start = max(zip(weights[1:], (o[0] for o in options[1:])))[1] if changed > .5 else 0
    return mass, open_keys, start


def _matches(condition, env):
    found = [env[k] == v if k in env else None for k, v in condition]
    return False if False in found else None if None in found else True
