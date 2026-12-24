from pathlib import Path
import subprocess
import tempfile
import unittest

from atlas.locate import kind
from atlas.where import where


class TestWhere(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.repo = Path(folder.name)
        self.git("init", "-q")
        self.commit("start", {"pkg/tree.go": "func Insert() {}", "pkg/tree_test.go": "",
                              "pkg/render.go": "func Render() {}", "pkg/render_test.go": ""})
        for n in range(4):
            self.commit(f"wildcard conflict panics {n}", {"pkg/tree.go": f"// {n}",
                                                          "pkg/tree_test.go": f"// {n}"})
            self.commit(f"escape output badly {n}", {"pkg/render.go": f"// {n}",
                                                     "pkg/render_test.go": f"// {n}"})

    def git(self, *args):
        subprocess.run(["git", "-C", self.repo, "-c", "user.name=t", "-c", "user.email=t@t",
                        "-c", "commit.gpgsign=false", *args], check=True, capture_output=True)

    def commit(self, message, files):
        for path, text in files.items():
            Path(self.repo, path).parent.mkdir(parents=True, exist_ok=True)
            Path(self.repo, path).write_text(text)
        self.git("add", "-A")
        self.git("commit", "-q", "-m", message)

    def test_learns_history_once_then_only_new_commits(self):
        got = where(self.repo, "panic on a wildcard")
        self.assertEqual((got["source"][0], got["test"][0]), ("pkg/tree.go", "pkg/tree_test.go"))
        self.assertEqual((got["tasks_added"], got["tasks_remembered"]), (8, 8))
        self.assertIn("wildcard conflict", got["why"]["pkg/tree.go"][0][1])
        self.assertEqual(where(self.repo, "x")["tasks_added"], 0)
        self.commit("timeouts ignored", {"pkg/render.go": "// t", "pkg/render_test.go": "// t"})
        got = where(self.repo, "timeouts")
        self.assertEqual((got["tasks_added"], got["source"][0]), (1, "pkg/render.go"))

    def test_moved_and_deleted_files(self):
        where(self.repo, "warm up")
        Path(self.repo, "core").mkdir()
        self.git("mv", "pkg/tree.go", "core/tree.go")
        self.git("rm", "-q", "pkg/render.go")
        self.git("commit", "-q", "-m", "reorganise")
        got = where(self.repo, "panic on a wildcard")
        self.assertEqual(got["source"], ["core/tree.go"])

    def test_kinds_across_languages(self):
        for path, wanted in {"src/a.rs": "source", "lib/x.test.ts": "test", "a_test.go": "test",
                             "src/test/java/FooTest.java": "test", "spec/x_spec.rb": "test",
                             "pkg/a.py": "source", "tests/test_a.py": "test", "README.md": None,
                             "dist/a.js": None, "types/a.d.ts": None}.items():
            self.assertEqual(kind(path), wanted, path)


if __name__ == "__main__":
    unittest.main()
