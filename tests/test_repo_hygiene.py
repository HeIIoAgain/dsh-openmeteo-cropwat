# SPDX-License-Identifier: MIT
# -*- coding: utf-8 -*-
"""Repository hygiene gate: the checks a stranger's first five minutes depend on."""

import os
import re
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))

import fetch_weather as fw  # noqa: E402

PLACEHOLDERS = ("OWNER", "<your-name>", "YOURNAME", "TODO", "FIXME", "xxx", "example.com")


def read(name):
    with open(os.path.join(ROOT, name), encoding="utf-8") as fh:
        return fh.read()


class TestDocsHaveNoPlaceholders(unittest.TestCase):
    def test_readme_has_no_placeholders(self):
        for name in ("README.md", "README.en.md"):
            text = read(name)
            for token in PLACEHOLDERS:
                self.assertNotIn(token, text, f"{name} still contains {token!r}")

    def test_readmes_reference_the_real_owner(self):
        for name in ("README.md", "README.en.md"):
            text = read(name)
            self.assertIn("HeIIoAgain/dsh-openmeteo-cropwat", text, f"{name} misses the clone URL")

    def test_clone_commands_point_at_the_real_repository(self):
        for name in ("README.md", "README.en.md"):
            for line in read(name).splitlines():
                if "git clone" in line:
                    self.assertIn("https://github.com/HeIIoAgain/dsh-openmeteo-cropwat.git", line)

    def test_readmes_link_to_each_other_on_the_first_lines(self):
        zh = read("README.md").splitlines()[:8]
        en = read("README.en.md").splitlines()[:8]
        self.assertTrue(any("README.en.md" in line for line in zh))
        self.assertTrue(any("README.md" in line for line in en))


class TestSkillContract(unittest.TestCase):
    def test_skill_name_matches_directory_convention(self):
        skill = read("SKILL.md")
        match = re.search(r"^name:\s*(\S+)$", skill, re.M)
        self.assertIsNotNone(match)
        self.assertEqual(match.group(1), "openmeteo-cropwat")

    def test_skill_front_matter_is_complete(self):
        skill = read("SKILL.md")
        self.assertTrue(skill.startswith("---"))
        for key in ("name:", "description:", "whenToUse:"):
            self.assertIn(key, skill.split("---")[1])

    def test_every_repo_file_mentioned_in_skill_md_exists(self):
        skill = read("SKILL.md")
        for match in re.finditer(r"((?:scripts|tests|examples)/[\w./-]+)", skill):
            path = match.group(1).rstrip(".,;:")
            self.assertTrue(os.path.exists(os.path.join(ROOT, path)), f"SKILL.md mentions missing {path}")


class TestVersionConsistency(unittest.TestCase):
    def test_pyproject_version_matches_script(self):
        pyproject = read("pyproject.toml")
        version = re.search(r'^version\s*=\s*"([^"]+)"', pyproject, re.M).group(1)
        self.assertEqual(version, fw.__version__)

    def test_changelog_documents_the_version(self):
        changelog = read("CHANGELOG.md")
        self.assertIn(f"## [{fw.__version__}]", changelog)
        self.assertIn(f"releases/tag/v{fw.__version__}", changelog)


class TestDocsCoverTheCLI(unittest.TestCase):
    def test_every_flag_is_documented_in_readme(self):
        readme = read("README.md")
        parser = fw.build_parser()
        flags = {opt for action in parser._actions for opt in action.option_strings}
        for flag in sorted(flags - {"-h", "--help"}):
            self.assertIn(flag, readme, f"README.md does not document {flag}")

    def test_readme_states_exit_codes(self):
        readme = read("README.md")
        self.assertIn("退出码", readme)
        self.assertRegex(readme, r"\|\s*`?0`?\s*\|")

    def test_license_and_attribution(self):
        license_text = read("LICENSE")
        self.assertIn("MIT License", license_text)
        self.assertIn("2026 HeIIoAgain", license_text)
        self.assertIn("CC BY 4.0", read("README.md"))

    def test_gitignore_covers_output_and_caches(self):
        ignored = read(".gitignore")
        for pattern in ("out/", "__pycache__/", "cropwat_weather/"):
            self.assertIn(pattern, ignored)


class TestDatasetExample(unittest.TestCase):
    def test_example_sites_csv_parses(self):
        sites = fw.read_sites_csv(os.path.join(ROOT, "examples", "sites.csv"))
        self.assertGreaterEqual(len(sites), 3)
        for site in sites:
            self.assertIsInstance(site["lat"], float)
            self.assertIsInstance(site["lon"], float)


if __name__ == "__main__":
    unittest.main()
