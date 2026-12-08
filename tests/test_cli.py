# SPDX-License-Identifier: MIT
# -*- coding: utf-8 -*-
"""CLI contract tests that run fully offline (no Open-Meteo calls)."""

import os
import subprocess
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(HERE, "..", "scripts", "fetch_weather.py")


def run_cli(*args):
    env = dict(os.environ, PYTHONIOENCODING="utf-8")
    return subprocess.run(
        [sys.executable, SCRIPT, *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        env=env,
        timeout=120,
    )


class TestVersion(unittest.TestCase):
    def test_version_flag(self):
        result = run_cli("--version")
        self.assertEqual(result.returncode, 0)
        self.assertIn("1.0.0", result.stdout)

    def test_help_lists_core_flags(self):
        result = run_cli("--help")
        self.assertEqual(result.returncode, 0)
        for flag in ("--cities", "--sites", "--start", "--end", "--years",
                     "--model", "--timezone", "--out", "--dry-run"):
            self.assertIn(flag, result.stdout)


class TestDryRun(unittest.TestCase):
    def test_dry_run_with_explicit_coordinates_needs_no_network(self):
        result = run_cli("--cities", "Hohhot@40.8106,111.6522,1051", "--dry-run")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("1 site(s)", result.stdout)
        self.assertIn("estimated quota cost", result.stdout)
        self.assertNotIn("Traceback", result.stderr)

    def test_dry_run_parses_bare_coordinates(self):
        result = run_cli("--cities", "40.8106,111.6522", "--dry-run")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("40.811_111.652", result.stdout)

    def test_years_window_ends_at_last_complete_year(self):
        result = run_cli("--cities", "Hohhot@40.81,111.65", "--years", "3", "--dry-run")
        self.assertEqual(result.returncode, 0, result.stderr)
        # --years N must end at last year's 12-31, never at a partial current year.
        self.assertIn("12-31", result.stdout.splitlines()[0])
        self.assertNotIn("Traceback", result.stderr)


class TestBadInput(unittest.TestCase):
    def test_missing_sites_is_a_clean_error(self):
        result = run_cli("--dry-run")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("no sites", result.stderr)

    def test_bad_coordinate_syntax_is_a_clean_error(self):
        result = run_cli("--cities", "Broken@38.844", "--dry-run")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("bad coordinate syntax", result.stderr)


if __name__ == "__main__":
    unittest.main()
