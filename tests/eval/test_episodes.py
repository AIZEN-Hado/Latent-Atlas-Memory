from dataclasses import asdict
import json
import tempfile
import unittest

from atlas.contract import Recall
from benchmarks.baselines import NoMemory
from benchmarks.episodes import FAMILIES, Answer, World
from benchmarks.run import grade, replay

SEEDS = [f"test:{i}" for i in range(6)]


class TestEpisodes(unittest.TestCase):
    def worlds(self):
        for family in FAMILIES:
            for seed in SEEDS:
                yield World(seed, family)

    def test_same_seed_same_world(self):
        a, b = World("x"), World("x")
        self.assertEqual((a.events, a.tasks, a.key), (b.events, b.tasks, b.key))
        self.assertNotEqual(a.events, World("y").events)

    def test_public_stream_does_not_carry_answers(self):
        for w in self.worlds():
            tasks = json.dumps([[t.query.query_id, t.query.topic, t.workspace.repo,
                                 t.workspace.env] for t in w.tasks])
            events = json.dumps([asdict(e) for e in w.events])
            for word in {a.slice.split("@")[0] for a in w.key.values()} - {"override"}:
                self.assertNotIn(word, tasks + events)
            self.assertNotIn("act-", tasks)
            self.assertEqual([e.seq for e in w.events], list(range(len(w.events))))

    def test_answers_follow_the_hidden_rule(self):
        for w in self.worlds():
            for t in w.tasks:
                answer = w.key[t.query.query_id]
                rule = w.topics[t.query.topic]
                past = [e for e in w.events if e.seq < t.after and e.topic == t.query.topic]
                seen = {k: {e.env[k] for e in past if k in e.env} for k in w.keys}
                open_keys = [k for k in rule["keys"] if t.workspace.env.get(k) not in seen[k]]
                name = answer.slice
                if name in ("condition_missing", "value_unseen", "shift_unseen"):
                    self.assertTrue(open_keys)
                    self.assertIsNone(answer.action)
                elif name == "denied":
                    self.assertTrue(past and all(e.access != "public" for e in past))
                elif name == "conflict":
                    local = [e for e in past if e.repo == t.workspace.repo]
                    self.assertEqual({e.verified for e in local}, {"pass", "fail"})
                elif name == "override":
                    self.assertNotEqual(answer.action, w.truth(t.query.topic, t.workspace.env))
                elif not name.startswith("irrelevant"):
                    self.assertEqual(answer.action, w.truth(t.query.topic, t.workspace.env))
                if answer.stale_action:
                    self.assertNotEqual(answer.stale_action, answer.action)

    def test_lookalikes_do_not_need_the_odd_condition(self):
        for w in self.worlds():
            for t in w.tasks:
                answer = w.key[t.query.query_id]
                if answer.slice.startswith("irrelevant"):
                    env = {k: t.workspace.env.get(k) for k in w.keys}
                    self.assertEqual(answer.action, w.truth(t.query.topic, env))
                    self.assertTrue(any(v not in w.values[k] for k, v in env.items()))

    def test_drift_is_silent_and_dated(self):
        for seed in SEEDS:
            w = World(seed, "drift")
            self.assertEqual(len(w.drifted), 2)
            for t in w.tasks:
                answer = w.key[t.query.query_id]
                drifted = t.query.topic in w.drifted
                self.assertEqual(drifted, answer.slice.startswith("drift"))
                if drifted:
                    env = t.workspace.env
                    self.assertEqual(answer.stale_action, w.truth(t.query.topic, env, .4))
                    self.assertNotEqual(answer.stale_action, answer.action)
                    self.assertTrue(all(env[k] in w.values[k] for k in w.keys))

    def test_grading(self):
        yes, no = Answer("s", "a", "applicable"), Answer("s", None, "unknown")
        right, wrong, refuse = (Recall("applicable", "a", ("e",)),
                                Recall("applicable", "b", ("e",)), Recall("unknown"))
        self.assertEqual([grade(k, g)[1] for k, g in ((yes, right), (yes, wrong), (yes, refuse),
                                                      (no, right), (no, refuse))], [1, -1, 0, -1, 1])

    def test_replay_rejects_cheating(self):
        w = World("cheat")
        hidden = next(e.event_id for e in w.events if e.access != "public")
        future = w.events[-1].event_id
        for item, error in ((hidden, AssertionError), (future, AssertionError),
                            ("invented", KeyError)):
            class Cheat(NoMemory):
                def recall(self, query, workspace, budget=8):
                    return Recall("applicable", "a", (item,))
            with tempfile.TemporaryDirectory() as d, self.assertRaises(error):
                replay(w, Cheat, d)


if __name__ == "__main__":
    unittest.main()
