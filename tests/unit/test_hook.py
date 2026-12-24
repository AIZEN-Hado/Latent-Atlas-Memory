import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from atlas.server import call

ROOT = Path(__file__).resolve().parents[2]


class TestHook(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.repo = Path(folder.name)
        subprocess.run(["git", "init", "-q", self.repo], check=True)

    def fire(self, name, **more):
        event = dict(session_id="s1", cwd=str(self.repo), hook_event_name=name, **more)
        done = subprocess.run([sys.executable, "-m", "atlas.hook"], input=json.dumps(event),
                              cwd=ROOT, capture_output=True, text=True, check=True)
        self.assertEqual(done.stderr, "")
        return done.stdout

    def read(self, path, text):
        Path(self.repo, path).write_text(text)
        return self.fire("PostToolUse", tool_name="Read", tool_input=dict(
            file_path=str(self.repo / path)), tool_response={})

    def bash(self, command, stdout):
        return self.fire("PostToolUse", tool_name="Bash", tool_input=dict(command=command),
                         tool_response=dict(stdout=stdout, stderr="", interrupted=False))

    def test_work_survives_a_compaction(self):
        self.fire("UserPromptSubmit", prompt="Make checkout retry failed payments")
        call(str(self.repo), "memory_keep", dict(kind="rule", text="Do not change the public API"))
        self.read("pay.py", "def charge_card(amount, retries=3):\n    ...\n")
        for n in range(6):
            self.bash(f"make step{n}", "building\n" * 3000)
        self.fire("UserPromptSubmit", prompt="Now fix the retries argument of charge_card")
        out = self.fire("SessionStart", source="compact")
        said = json.loads(out)["hookSpecificOutput"]
        self.assertEqual(said["hookEventName"], "SessionStart")
        text = said["additionalContext"]
        self.assertLess(len(text), 10_000)
        for part in ("Make checkout retry", "public API", "charge_card(amount, retries=3)",
                     "latest request: Now fix the retries"):
            self.assertIn(part, text)
        self.assertIn("charge_card", call(str(self.repo), "memory_search", dict(query="charge_card")))

    def test_secrets_are_not_archived(self):
        self.fire("UserPromptSubmit", prompt="deploy it")
        self.read(".env", "DB_PASSWORD=hunter2hunter2\n")
        self.bash("cat .env", "DB_PASSWORD=hunter2hunter2\n")
        self.bash("printenv", "PATH=/bin\nAPI_KEY=abcdef123456\nghp_" + "a" * 36)
        raw = b"".join(p.read_bytes() for p in Path(self.repo, ".git").glob("atlas-tiers*"))
        for secret in (b"hunter2", b"abcdef123456", b"a" * 36):
            self.assertNotIn(secret, raw)
        self.assertIn(b"PATH=/bin", raw)

    def test_quiet_when_there_is_nothing_to_say(self):
        self.assertEqual(self.fire("SessionStart", source="compact"), "")
        self.assertEqual(self.fire("SessionStart", source="startup"), "")

    def test_a_failure_does_not_stop_the_agent(self):
        done = subprocess.run([sys.executable, "-m", "atlas.hook"], input="{", cwd=ROOT,
                              capture_output=True, text=True)
        self.assertEqual((done.returncode, done.stdout), (0, ""))
        self.assertIn("atlas memory", done.stderr)

    def test_settings_name_every_event(self):
        out = subprocess.run([sys.executable, "-m", "atlas.hook", "settings"], cwd=ROOT,
                             capture_output=True, text=True, check=True).stdout
        self.assertEqual(set(json.loads(out)["hooks"]),
                         {"UserPromptSubmit", "PostToolUse", "SessionStart"})


if __name__ == "__main__":
    unittest.main()
