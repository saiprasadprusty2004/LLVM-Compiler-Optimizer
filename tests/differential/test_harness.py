"""Self-tests for seed replay and the independent comparison path."""
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from generate import FAMILIES, generate
import run


class DifferentialTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)

    def captures(self, output):
        for name in run.VARIANTS:
            (self.folder / (name + ".stdout")).write_bytes(output)
            (self.folder / (name + ".stderr")).write_bytes(b"")

    def test_seed_replay(self):
        for seed in range(1500, 1500 + len(FAMILIES)):
            family, program = generate(seed)
            self.assertTrue(program.expected)
            self.assertNotEqual(program.source, generate(seed + len(FAMILIES))[1].source)
            self.assertEqual((family, program), generate(seed))

    def test_identically_wrong(self):
        self.captures(b"7\n3\n")
        with self.assertRaisesRegex(ValueError, "baseline line 2"):
            run.check_output(self.folder, b"7\n4\n")

    def test_different_combined(self):
        self.captures(b"1\r\n2\r\n")
        run.check_output(self.folder, b"1\n2\n")
        for bad in (b"1\n", b"1\n2", b"1\n2\n3\n", b"1\n0\n"):
            (self.folder / "combined.stdout").write_bytes(bad)
            with self.assertRaisesRegex(ValueError, "combined line"):
                run.check_output(self.folder, b"1\n2\n")

    def test_stderr(self):
        self.captures(b"1\n")
        (self.folder / "o2.stderr").write_bytes(b"warning\n")
        with self.assertRaisesRegex(ValueError, "o2 wrote to stderr"):
            run.check_output(self.folder, b"1\n")

    def test_timeout_keeps_replay(self):
        args = ["run.py", "optimizer", "--out", str(self.folder), "--seed", "1501"]
        error = StringIO()
        with patch.object(sys, "argv", args), redirect_stderr(error), redirect_stdout(StringIO()), \
                patch.object(subprocess, "check_output", return_value="test"), \
                patch.object(subprocess, "run", side_effect=subprocess.TimeoutExpired("test", 90)):
            self.assertEqual(run.main(), 1)
        self.assertIn("--seed 1501 --count 1", error.getvalue())
        root, = self.folder.iterdir()
        info = json.loads((root / "summary.json").read_text())
        self.assertEqual(info["status"], "failed")
        self.assertIn("TimeoutExpired", info["cases"][0]["error"])
        self.assertEqual((root / "1501/program.ll").read_text(), generate(1501)[1].source)
        self.assertTrue((root / "1501/expected.txt").is_file())


if __name__ == "__main__":
    unittest.main()
