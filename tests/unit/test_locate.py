from pathlib import Path
import tempfile
import unittest

from atlas.locate import Locator

FILES = {"app/admin.py", "app/forms.py", "app/models.py", "app/views.py",
         "tests/test_admin.py", "tests/test_forms.py", "tests/test_models.py"}


class TestLocator(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "loc.sqlite"
        self.loc = Locator(self.path)
        self.addCleanup(lambda: self.loc.close())

    def teach(self):
        for n in range(6):
            self.loc.learn(f"changelist ordering broken on the dashboard page {n}",
                           ["app/admin.py", "tests/test_admin.py"], FILES)
            self.loc.learn(f"validation message wrong for empty input {n}",
                           ["app/forms.py", "tests/test_forms.py"], FILES)

    def test_learned_words_point_to_files_whose_names_never_appear(self):
        self.teach()
        got = self.loc.suggest("dashboard ordering wrong again", FILES)
        self.assertEqual((got["source"][0], got["test"][0]), ("app/admin.py", "tests/test_admin.py"))
        self.assertTrue(got["why"]["app/admin.py"])
        got = self.loc.suggest("empty input shows a confusing validation message", FILES)
        self.assertEqual(got["source"][0], "app/forms.py")

    def test_deleted_files_are_never_suggested_and_moves_are_followed(self):
        self.teach()
        files = (FILES - {"app/admin.py"}) | {"app/admin/site.py"}
        self.assertNotIn("app/admin.py", self.loc.suggest("dashboard ordering", files)["source"])
        self.loc.moved("app/admin.py", "app/admin/site.py")
        self.assertEqual(self.loc.suggest("dashboard ordering", files)["source"][0],
                         "app/admin/site.py")

    def test_memory_and_learned_weights_survive_a_restart(self):
        self.teach()
        before = self.loc.suggest("dashboard ordering", FILES)
        weights = dict(self.loc.w)
        self.loc.close()
        self.loc = Locator(self.path)
        self.assertEqual(self.loc.w, weights)
        self.assertEqual(self.loc.suggest("dashboard ordering", FILES), before)

    def test_learning_moves_the_weights(self):
        start = dict(self.loc.w)
        self.teach()
        self.assertNotEqual(self.loc.w, start)

    def test_code_search_from_the_caller_is_used(self):
        self.teach()
        got = self.loc.suggest("renders a template", FILES,
                               code=lambda text, wanted: {"app/views.py": 5.} if wanted == "source" else {})
        self.assertIn("app/views.py", got["source"])


if __name__ == "__main__":
    unittest.main()
