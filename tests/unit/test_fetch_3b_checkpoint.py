import tempfile
import unittest
from hashlib import sha256
from pathlib import Path
from unittest.mock import patch

from tools import fetch_3b_checkpoint as weights


class CheckpointFetch(unittest.TestCase):
    def test_resume_uses_verified_range_and_publishes_after_digest(self):
        with tempfile.TemporaryDirectory() as temp:
            cache = Path(temp)
            parts = cache / "ranges-3b"
            parts.mkdir()
            (parts / "000.bin").write_bytes(b"abc")
            (parts / "000.headers").write_text("Content-Range: bytes 0-2/3\n")
            with patch.multiple(weights, SIZE=3, CHUNK=4, DIGEST=sha256(b"abc").hexdigest()):
                with patch.object(weights.subprocess, "run") as download:
                    self.assertEqual(weights.fetch(cache).read_bytes(), b"abc")
                    download.assert_not_called()

    def test_existing_file_must_match_publisher_digest(self):
        with tempfile.TemporaryDirectory() as temp:
            cache = Path(temp)
            (cache / "coder-3b.gguf").write_bytes(b"bad")
            with patch.multiple(weights, SIZE=3, DIGEST=sha256(b"abc").hexdigest()):
                with self.assertRaises(ValueError):
                    weights.fetch(cache)
