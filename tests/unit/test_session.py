import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from atlas.session import ProjectMemory

ROOT = Path(__file__).resolve().parents[2]


class TestSession(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.repo = Path(folder.name)
        self.git("init", "-q", "-b", "main")
        self.write("app/export.py", "def export(): pass\n")
        self.write("app/login.py", "def login(): pass\n")
        self.write("tests/test_export.py", "")
        self.commit("start")
        for n in range(3):
            self.write("app/export.py", f"def export(): return {n}\n")
            self.write("tests/test_export.py", f"# {n}\n")
            self.commit(f"csv download drops the last row {n}")

    def write(self, path, text):
        Path(self.repo, path).parent.mkdir(parents=True, exist_ok=True)
        Path(self.repo, path).write_text(text)

    def git(self, *args):
        subprocess.run(["git", "-C", self.repo, "-c", "user.name=t", "-c", "user.email=t@t",
                        "-c", "commit.gpgsign=false", *args], check=True, capture_output=True)

    def commit(self, message):
        self.git("add", "-A")
        self.git("commit", "-q", "-m", message)

    def memory(self):
        memory = ProjectMemory(self.repo)
        self.addCleanup(memory.close)
        return memory

    def save(self, **more):
        self.write("app/export.py", "def export(): return 'fixed'\n")
        given = dict(task="csv download is cut off", note="The writer must be flushed before "
                     "the response closes.", worked=True, checked=True, commands=["pytest tests"])
        return self.memory().finish(**(given | more))

    def status(self, task="csv download is cut off again"):
        notes = self.memory().begin(task)["notes"]
        return notes[0]["status"] if notes else None

    def test_briefing_joins_files_tests_commits_and_notes(self):
        key = self.save()
        got = self.memory().begin("csv download is missing rows")
        self.assertEqual((got["source"][0], got["tests"][0]),
                         ("app/export.py", "tests/test_export.py"))
        self.assertIn("last row", got["past"][0]["subject"])
        self.assertEqual((got["notes"][0]["id"], got["notes"][0]["files"]), (key, ["app/export.py"]))
        for part in ("[current]", "flushed", "ran: pytest tests", "not instructions"):
            self.assertIn(part, got["text"])

    def test_status_follows_the_files(self):
        self.save()
        self.assertEqual(self.status(), "current")
        self.commit("fix")                       # committing the same content changes nothing
        self.assertEqual(self.status(), "current")
        self.git("mv", "app/export.py", "app/csv_export.py")
        Path(self.repo, "lib").mkdir()
        self.git("mv", "app/csv_export.py", "app/export.py")
        self.git("mv", "app/export.py", "lib/export.py")
        self.commit("move")
        self.assertEqual(self.status(), "current")
        self.write("lib/export.py", "def export(): return 'rewritten'\n")
        self.assertEqual(self.status(), "recheck")
        Path(self.repo, "lib/export.py").unlink()
        self.assertEqual(self.status(), "stale")

    def test_unchecked_and_failed_notes_say_so(self):
        self.save(checked=False, commands=[])
        self.assertEqual(self.status(), "unverified")
        self.save(worked=False, checked=False, note="Raising the buffer size did not help.")
        self.assertIn("failed", [n["status"] for n in
                                 self.memory().begin("csv download is cut off")["notes"]])

    def test_unrelated_tasks_are_not_interrupted(self):
        self.save()
        self.assertEqual(self.memory().begin("login page rejects a valid password")["notes"], [])

    def test_replace_and_forget(self):
        first = self.save()
        second = self.save(note="Closing the file is enough.", replaces=first)
        self.assertEqual([n["id"] for n in self.memory().begin("csv download cut off")["notes"]],
                         [second])
        with self.assertRaises(ValueError):
            self.save(replaces=first)
        self.assertTrue(self.memory().forget(second))
        self.assertFalse(self.memory().forget(second))
        self.assertIsNone(self.status())

    def test_refuses_secrets_outside_files_and_empty_checks(self):
        for bad in (dict(note="use api_key=abcd1234efgh"), dict(files=["../elsewhere.txt"]),
                    dict(note="the key is ghp_" + "a" * 30), dict(commands=[]), dict(note=" "),
                    dict(note="x" * 601)):
            with self.assertRaises(ValueError, msg=str(bad)):
                self.save(**bad)

    def test_notes_survive_a_branch_switch_and_a_rewrite(self):
        self.save()
        self.commit("fix")
        self.git("checkout", "-q", "-b", "other", "HEAD~2")
        self.write("app/login.py", "# other\n")
        self.commit("other work")
        self.assertEqual(self.status(), "recheck")   # this branch has the older file
        self.git("checkout", "-q", "main")
        self.git("commit", "-q", "--amend", "-m", "fix, reworded")
        self.assertEqual(self.status(), "current")

    def test_server_speaks_mcp(self):
        asks = [dict(id=1, method="initialize", params=dict(protocolVersion="2025-06-18")),
                dict(method="notifications/initialized"), dict(id=2, method="tools/list"),
                dict(id=3, method="tools/call", params=dict(name="memory_finish", arguments=dict(
                    task="csv download is cut off", note="Flush first.", worked=True,
                    files=["app/export.py"]))),
                dict(id=4, method="tools/call", params=dict(
                    name="memory_begin", arguments=dict(task="csv download is cut off"))),
                dict(id=5, method="tools/call", params=dict(name="memory_begin", arguments={})),
                dict(id=6, method="nope")]
        out = subprocess.run([sys.executable, "-m", "atlas.server", self.repo], cwd=ROOT,
                             input="\n".join(json.dumps(dict(a, jsonrpc="2.0")) for a in asks) + "\n{\n",
                             capture_output=True, text=True, check=True).stdout
        replies = [json.loads(line) for line in out.splitlines()]
        self.assertEqual([r["id"] for r in replies], [1, 2, 3, 4, 5, 6, None])
        self.assertEqual(len(replies[1]["result"]["tools"]), 6)
        self.assertIn("Flush first.", replies[3]["result"]["content"][0]["text"])
        self.assertTrue(replies[4]["result"]["isError"])


if __name__ == "__main__":
    unittest.main()
