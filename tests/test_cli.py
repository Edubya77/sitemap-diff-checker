"""Subprocess regressions for the offline ``compare`` CLI.

Run with: python3 -m unittest tests.test_cli -v

Each case drives the command-line entry point in a separate process so it
observes exit codes, stdout, stderr, and input-file preservation exactly as an
operator would. The test helper does not override unittest.TestCase.run.
"""

from pathlib import Path
import os
import subprocess
import sys
import tempfile
import unittest


REPO_ROOT = Path(__file__).resolve().parents[1]

OLD = (
    b'<urlset>'
    b'<url><loc>https://example.com/z</loc></url>'
    b'<url><loc>https://example.com/b</loc></url>'
    b'<url><loc>https://example.com/a</loc></url>'
    b'<url><loc>https://example.com/b</loc></url>'
    b'</urlset>'
)
CURRENT = (
    b'<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
    b'<url><loc>https://example.com/d</loc></url>'
    b'<url><loc>https://example.com/b</loc></url>'
    b'<url><loc>https://example.com/c</loc></url>'
    b'<url><loc>https://example.com/d</loc></url>'
    b'</urlset>'
)

FORWARD = (
    "Added (2)\nhttps://example.com/c\nhttps://example.com/d\n"
    "Removed (2)\nhttps://example.com/a\nhttps://example.com/z\n"
)
REVERSED = (
    "Added (2)\nhttps://example.com/a\nhttps://example.com/z\n"
    "Removed (2)\nhttps://example.com/c\nhttps://example.com/d\n"
)
UNCHANGED = "Added (0)\nRemoved (0)\n"


def run_cli(*args):
    """Invoke the CLI in a clean subprocess and return the completed process."""
    env = dict(os.environ)
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    env.pop("PYTHONPATH", None)
    return subprocess.run(
        [sys.executable, "-s", "-B", "-m", "sitemap_diff_checker", *map(str, args)],
        cwd=REPO_ROOT,
        env=env,
        capture_output=True,
        text=True,
    )


class CompareOutputTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory(prefix="sitemap-compare-cli-")
        self.root = Path(self._tmp.name)

    def tearDown(self):
        self._tmp.cleanup()

    def _write(self, name, data):
        path = self.root / name
        path.write_bytes(data)
        return path

    def test_added_and_removed_exact_output(self):
        previous = self._write("previous input.xml", OLD)
        current = self._write("current input.xml", CURRENT)
        result = run_cli("compare", previous, current)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, FORWARD)
        self.assertEqual(result.stderr, "")

    def test_reversed_inputs_swap_added_and_removed(self):
        previous = self._write("current input.xml", CURRENT)
        current = self._write("previous input.xml", OLD)
        result = run_cli("compare", previous, current)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, REVERSED)
        self.assertEqual(result.stderr, "")

    def test_identical_inputs_report_no_changes(self):
        previous = self._write("previous input.xml", OLD)
        result = run_cli("compare", previous, previous)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, UNCHANGED)
        self.assertEqual(result.stderr, "")

    def test_input_files_retain_identical_bytes(self):
        previous = self._write("previous input.xml", OLD)
        current = self._write("current input.xml", CURRENT)
        before = (previous.read_bytes(), current.read_bytes())
        run_cli("compare", previous, current)
        run_cli("compare", previous, previous)
        after = (previous.read_bytes(), current.read_bytes())
        self.assertEqual(before, after)

    def test_paths_containing_spaces(self):
        previous = self._write("a file with spaces.xml", OLD)
        current = self._write("another file with spaces.xml", CURRENT)
        result = run_cli("compare", previous, current)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, FORWARD)
        self.assertEqual(result.stderr, "")


class CompareHelpTests(unittest.TestCase):
    def test_global_help_exits_zero(self):
        result = run_cli("--help")
        self.assertEqual(result.returncode, 0)
        self.assertTrue(result.stdout.strip())
        self.assertEqual(result.stderr, "")

    def test_compare_help_exits_zero(self):
        result = run_cli("compare", "--help")
        self.assertEqual(result.returncode, 0)
        self.assertTrue(result.stdout.strip())
        self.assertEqual(result.stderr, "")


class CompareErrorTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory(prefix="sitemap-compare-err-")
        self.root = Path(self._tmp.name)

    def tearDown(self):
        self._tmp.cleanup()

    def _assert_failure(self, result):
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertEqual(result.stdout, "")
        self.assertTrue(result.stderr.strip())
        self.assertNotIn("Traceback", result.stderr)

    def test_malformed_previous_exits_two(self):
        bad = self.root / "previous input.xml"
        bad.write_bytes(b"<urlset>")
        current = self.root / "current input.xml"
        current.write_bytes(CURRENT)
        self._assert_failure(run_cli("compare", bad, current))

    def test_malformed_current_exits_two(self):
        previous = self.root / "previous input.xml"
        previous.write_bytes(OLD)
        bad = self.root / "current input.xml"
        bad.write_bytes(b"<urlset>")
        self._assert_failure(run_cli("compare", previous, bad))

    def test_missing_previous_exits_two(self):
        current = self.root / "current input.xml"
        current.write_bytes(CURRENT)
        missing = self.root / "missing previous.xml"
        self._assert_failure(run_cli("compare", missing, current))

    def test_missing_current_exits_two(self):
        previous = self.root / "previous input.xml"
        previous.write_bytes(OLD)
        missing = self.root / "missing current.xml"
        self._assert_failure(run_cli("compare", previous, missing))


if __name__ == "__main__":
    unittest.main()
