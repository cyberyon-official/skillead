"""Roles name a model tier, never a version: a newer model runs them unedited."""
import re
import unittest

from _repo import assert_listed_exactly, counted_sites, files, rel

VERSION = re.compile(r"(?i)\b(opus|sonnet|fable)[ -]?\d")

# comply's provenance tag, a label that blocks no model
ALLOWED = ["skills/process/SHIPPER.md × 1"]


class Models(unittest.TestCase):
    def test_no_model_version_in_pins_or_docs(self):
        found = counted_sites(lambda text: len(VERSION.findall(text)),
                              ["agents/*.md", "skills/**/*.md", "README.md", "docs/user/*.md"])
        assert_listed_exactly(self, found, ALLOWED)

    def test_each_agent_pins_one_tier(self):
        pins = {rel(path): [line[len("model:"):].strip() for line in path.read_text(encoding="utf-8").splitlines()
                            if line.startswith("model:")]
                for path in files("agents/*.md")}
        off = {path: pin for path, pin in pins.items() if pin not in (["opus"], ["sonnet"])}
        self.assertFalse(off, f"set one `model: opus` or `model: sonnet` line per agent: {off}")


if __name__ == "__main__":
    unittest.main()
