"""The code index follows a real git history: adds, edits and deletes."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

from benchmarks.history.code import CodeIndex, identifiers
from benchmarks.history.episodes import read, replay

FIRST = {
    "pkg/forms.py": "class FormField:\n    def clean(self):\n        return widget_render()\n",
    "pkg/widgets.py": "def widget_render():\n    return FormField\n",
    "pkg/old_cache.py": "def cache_lookup():\n    pass\n",
    "tests/test_forms.py": "from pkg.forms import FormField\n",
    "README.txt": "FormField cache_lookup\n",
}
SECOND = {
    "pkg/widgets.py": "TIMEOUT_SECONDS = 5\ndef widget_render():\n    return cache_lookup()\n",
    "pkg/new_cache.py": "def cache_lookup():\n    return TIMEOUT_SECONDS\n",
    "tests/test_cache.py": "from pkg.new_cache import cache_lookup\n",
}


def git(cwd, *args):
    env = dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@t", GIT_COMMITTER_NAME="t",
               GIT_COMMITTER_EMAIL="t@t", GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1")
    subprocess.run(["git", "-C", str(cwd), *args], check=True, capture_output=True, env=env)


class TestCodeIndex(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        work, self.bare = Path(folder.name) / "work", Path(folder.name) / "bare.git"
        git(folder.name, "init", "-q", "-b", "main", str(work))
        for files, message in ((FIRST, "Add forms"), (SECOND, "Move cache, edit widgets")):
            for name, text in files.items():
                (work / name).parent.mkdir(parents=True, exist_ok=True)
                (work / name).write_text(text)
            if files is SECOND:
                git(work, "rm", "-q", "pkg/old_cache.py")
            git(work, "add", "-A")
            git(work, "commit", "-q", "-m", message)
        git(folder.name, "clone", "-q", "--bare", str(work), str(self.bare))
        self.index = CodeIndex(str(self.bare))
        self.addCleanup(self.index.close)

    def test_identifiers(self):
        defined, used = identifiers(b"X_LIMIT = 2\nclass Foo(Bar):\n    def go(self): baz()\n")
        self.assertEqual(defined, {"x_limit", "foo"})
        self.assertEqual(used, {"x_limit", "class", "foo", "bar", "def", "self", "baz"})

    def test_follows_history(self):
        commits = read(str(self.bare))
        seen = []
        for commit, alive, _ in replay(commits):
            seen.append((set(self.index.files), self.index.score("FormField cache_lookup",
                                                                 "source")))
            self.index.advance(commit["sha"])
        self.assertEqual(seen[0], (set(), {}))
        files, scores = seen[1]
        self.assertEqual(files, {"pkg/forms.py", "pkg/widgets.py", "pkg/old_cache.py",
                                 "tests/test_forms.py"})
        # forms.py defines FormField, old_cache.py defines cache_lookup, widgets.py uses one.
        self.assertGreater(scores["pkg/forms.py"], scores["pkg/widgets.py"])
        self.assertGreater(scores["pkg/old_cache.py"], scores["pkg/widgets.py"])
        self.assertNotIn("tests/test_forms.py", scores)
        self.assertEqual(set(self.index.files), {"pkg/forms.py", "pkg/widgets.py",
                                                 "pkg/new_cache.py", "tests/test_forms.py",
                                                 "tests/test_cache.py"})
        scores = self.index.score("cache_lookup() is slow", "source")
        self.assertEqual(set(scores), {"pkg/new_cache.py", "pkg/widgets.py"})
        self.assertGreater(scores["pkg/new_cache.py"], scores["pkg/widgets.py"])
        scores = self.index.score("Raise TIMEOUT_SECONDS", "source")
        self.assertGreater(scores["pkg/widgets.py"], scores["pkg/new_cache.py"])
        self.assertEqual(set(self.index.score("cache_lookup", "test")), {"tests/test_cache.py"})
        self.assertFalse(any("pkg/old_cache.py" in paths for index in (self.index.used,
                             self.index.defined) for paths in index.values()))
        with self.assertRaises(ValueError):
            self.index.advance(commits[0]["sha"])


if __name__ == "__main__":
    unittest.main()
