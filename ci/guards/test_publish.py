"""A release raises the version, tags it and serves it; nothing else changes the version."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from _repo import ROOT

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from publish import publish, version_fault  # noqa: E402

PLUGIN = ".claude-plugin/plugin.json"
MARKETPLACE = ".claude-plugin/marketplace.json"
SERVER, REPOSITORY = "https://git.example", "someone/a-copy"
ADDRESS = f"{SERVER}/{REPOSITORY}.git"


def git(repository, *args):
    result = subprocess.run(["git", "-c", "user.name=Contributor", "-c", "user.email=contributor@example.com", *args],
                            cwd=repository, capture_output=True, text=True, encoding="utf-8")
    if result.returncode:
        raise RuntimeError(f"git {' '.join(args)}: {result.stderr}")
    return result.stdout.strip()


def tag_of(version):
    return f"skillead--v{version}"


def source_of(version):
    return {"source": "url", "url": ADDRESS, "ref": tag_of(version)}


def write_manifests(repository, plugin, marketplace):
    for name, content in ((PLUGIN, plugin), (MARKETPLACE, marketplace)):
        path = repository / name
        path.parent.mkdir(exist_ok=True)
        path.write_text(json.dumps(content, indent=2) + "\n", encoding="utf-8", newline="\n")


def manifests(repository, revision):
    return [json.loads(git(repository, "show", f"{revision}:{name}")) for name in (PLUGIN, MARKETPLACE)]


def served(repository, revision="main"):
    """The version and the source that users read at this revision."""
    plugin, marketplace = manifests(repository, revision)
    return plugin["version"], marketplace["plugins"][0]["source"]


def descriptions(repository, revision):
    plugin, marketplace = manifests(repository, revision)
    return plugin["description"], marketplace["plugins"][0]["description"]


def without_release_fields(repository, revision):
    plugin, marketplace = manifests(repository, revision)
    del plugin["version"], marketplace["plugins"][0]["source"]
    return plugin, marketplace


def references(origin):
    return git(origin, "for-each-ref")


def commit(clone, message, version=None, source=None, description=None, without=None):
    """Commits these fields in the manifests of the clone, and removes the one named by `without`."""
    plugin, marketplace = manifests(clone, "HEAD")
    entry = marketplace["plugins"][0]
    if version:
        plugin["version"] = version
    if source:
        entry["source"] = source
    if description:
        plugin["description"] = entry["description"] = description
    plugin.pop(without, None)
    entry.pop(without, None)
    write_manifests(clone, plugin, marketplace)
    git(clone, "commit", "--quiet", "--all", "--message", message)


class Releases(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        config = self.folder / "gitconfig"
        # As on a runner, git refuses to commit without an explicit identity.
        config.write_text("[user]\n\tuseConfigOnly = true\n", encoding="utf-8")
        inherited = {name: value for name, value in os.environ.items() if not name.startswith("GIT_")}
        environment = mock.patch.dict(
            os.environ, {**inherited, "GIT_CONFIG_GLOBAL": str(config), "GIT_CONFIG_NOSYSTEM": "1"}, clear=True)
        environment.start()
        self.addCleanup(environment.stop)
        self.pages = []

    def new_folder(self):
        return Path(tempfile.mkdtemp(dir=self.folder))

    def clone(self, origin, *options):
        clone = self.new_folder()
        git(clone, "clone", "--quiet", *options, str(origin), ".")
        return clone

    def new_origin(self, released=None):
        """An origin that serves `main` at 0.19.0, then this released version if any."""
        origin = self.new_folder()
        git(origin, "init", "--quiet", "--bare", "--initial-branch=main")
        clone = self.clone(origin)
        write_manifests(
            clone,
            {"name": "skillead", "version": "0.19.0", "description": "First text.", "license": "MIT"},
            {"name": "skillead", "renames": {"skillhead": "skillead"},
             "plugins": [{"name": "skillead", "source": "./", "description": "First text."}]})
        git(clone, "add", "--all")
        git(clone, "commit", "--quiet", "--message", "First work")
        if released:
            commit(clone, "Release", version=released, source=source_of(released))
            git(clone, "tag", "--annotate", tag_of(released), "--message", f"skillead {released}")
        git(clone, "push", "--quiet", "--follow-tags", "origin", "HEAD:refs/heads/main")
        return origin

    def merge_work(self, origin, description):
        clone = self.clone(origin)
        commit(clone, "Merged work", description=description)
        git(clone, "push", "--quiet", "origin", "HEAD:refs/heads/main")

    def start(self, clone, part, create_page=None, ref="refs/heads/main", checks="success"):
        """Starts a release from this clone, as the workflow does."""
        run = {"GITHUB_REF": ref, "GITHUB_SHA": git(clone, "rev-parse", "HEAD"), "GITHUB_SERVER_URL": SERVER,
               "GITHUB_REPOSITORY": REPOSITORY, "CHECKS": checks}
        publish(clone, part, run, create_page or self.pages.append)

    def test_a_release_serves_its_own_number_and_tag(self):
        for released, part, version in ((None, "patch", "0.19.1"), (None, "minor", "0.20.0"), (None, "major", "1.0.0"),
                                        ("1.9.9", "patch", "1.9.10"), ("1.9.9", "minor", "1.10.0"),
                                        ("1.9.9", "major", "2.0.0")):
            with self.subTest(released=released, part=part):
                origin = self.new_origin(released)
                other_fields = without_release_fields(origin, "main")
                self.pages.clear()
                self.start(self.clone(origin), part)
                tag = tag_of(version)
                self.assertEqual(served(origin), (version, source_of(version)))
                self.assertEqual(self.pages, [tag])
                self.assertEqual(git(origin, "cat-file", "-t", f"refs/tags/{tag}"), "tag")
                self.assertEqual(served(origin, tag), (version, source_of(version)))
                self.assertEqual(without_release_fields(origin, "main"), other_fields)
                self.assertEqual(git(origin, "log", "-1", "--format=%an, %cn", "main"),
                                 "github-actions[bot], github-actions[bot]")
                self.assertEqual(version_fault(self.clone(origin)), "")

    def test_a_merge_without_a_release_moves_nobody(self):
        origin = self.new_origin()
        self.start(self.clone(origin), "patch")
        self.merge_work(origin, "Unreleased text.")
        self.assertEqual(served(origin), ("0.19.1", source_of("0.19.1")))
        self.assertEqual(descriptions(origin, tag_of("0.19.1")), ("First text.", "First text."))
        self.start(self.clone(origin), "patch")
        self.assertEqual(served(origin), ("0.19.2", source_of("0.19.2")))
        self.assertEqual(descriptions(origin, tag_of("0.19.2")), ("Unreleased text.", "Unreleased text."))

    def test_a_refused_release_publishes_nothing(self):
        # The workflow skips the checks of another branch: the refusal still names the branch.
        for ref, checks, cause, gesture in (("refs/heads/feature", "skipped", "feature", r"\bmain\b"),
                                            ("refs/heads/feature", "success", "feature", r"\bmain\b"),
                                            ("refs/heads/main", "failure", "(?i)check", "(?i)again"),
                                            ("refs/heads/main", "skipped", "(?i)check", "(?i)again")):
            with self.subTest(ref=ref, checks=checks):
                origin = self.new_origin()
                before = references(origin)
                with self.assertRaises(SystemExit) as refusal:
                    self.start(self.clone(origin), "patch", ref=ref, checks=checks)
                self.assertRegex(str(refusal.exception), cause)
                self.assertRegex(str(refusal.exception), gesture)
                self.assertEqual(self.pages, [])
                self.assertEqual(references(origin), before)

    def stop_a_release(self, origin, create_page):
        with self.assertRaises(SystemExit) as stop:
            self.start(self.clone(origin), "patch", create_page)
        return str(stop.exception)

    def test_a_stopped_run_is_finished_not_skipped(self):
        def fail(tag):
            raise SystemExit(f"no page for {tag}")

        def main_moves(origin):
            return lambda tag: self.merge_work(origin, "Text merged during the page.")

        for stop in ("the page fails", "main moves during the page"):
            with self.subTest(stop):
                origin = self.new_origin()
                self.pages.clear()
                if stop == "the page fails":
                    self.stop_a_release(origin, fail)
                else:
                    message = self.stop_a_release(origin, main_moves(origin))
                    self.assertRegex(message, "(?i)previous version")
                    self.assertRegex(message, "(?i)again")
                self.assertEqual(served(origin), ("0.19.0", "./"))
                tag = tag_of("0.19.1")
                stopped = git(origin, "rev-parse", f"refs/tags/{tag}")
                # Next to `version` and `source`: a plain merge would conflict.
                self.merge_work(origin, "Text merged after the stop.")

                self.start(self.clone(origin), "major")

                self.assertEqual(served(origin), ("0.19.1", source_of("0.19.1")))
                self.assertEqual(self.pages, [tag])
                self.assertEqual(git(origin, "tag", "--merged", "main"), tag)
                self.assertEqual(git(origin, "tag"), tag)
                self.assertEqual(git(origin, "rev-parse", f"refs/tags/{tag}"), stopped)
                self.assertEqual(descriptions(origin, tag), ("First text.", "First text."))
                self.assertEqual(descriptions(origin, "main"), ("Text merged after the stop.",) * 2)

    def test_the_second_of_two_runs_publishes_nothing(self):
        origin = self.new_origin()
        first, second = self.clone(origin), self.clone(origin)
        self.start(first, "patch")
        self.pages.clear()
        before = references(origin)
        with self.assertRaises(SystemExit) as refusal:
            self.start(second, "patch")
        self.assertRegex(str(refusal.exception), r"(?s)\bmain\b.*\bmoved\b")
        self.assertEqual(self.pages, [])
        self.assertEqual(references(origin), before)

    def test_a_version_changed_outside_a_release_is_a_fault(self):
        other = source_of("0.18.0")
        # No case below pushes: they share these origins.
        origins = {released: self.new_origin(released) for released in (None, "0.19.1")}
        for released, change in ((None, {"version": "0.20.0"}),
                                 (None, {"source": other}),
                                 (None, {"version": "0.18.0", "source": other}),
                                 ("0.19.1", {"version": "0.20.0"}),
                                 ("0.19.1", {"source": other}),
                                 ("0.19.1", {"version": "0.18.0", "source": other}),
                                 ("0.19.1", {"source": {**source_of("0.19.1"), "url": f"{SERVER}/another/copy.git"}}),
                                 ("0.19.1", {"source": {**source_of("0.19.1"), "sha": "0" * 40}}),
                                 ("0.19.1", {"without": "version"}),
                                 ("0.19.1", {"without": "source"})):
            with self.subTest(released=released, change=change):
                clone = self.clone(origins[released])
                commit(clone, "Contribution", **change)
                self.assertRegex(version_fault(clone), "(?i)only a release changes")

        origin = origins["0.19.1"]
        with self.subTest("a clone without tags"):
            fault = version_fault(self.clone(origin, "--no-tags"))
            self.assertRegex(fault, "(?i)only a release changes")
            self.assertIn("git fetch --tags", fault)
        with self.subTest("the release itself"):
            self.assertEqual(version_fault(self.clone(origin)), "")
        with self.subTest("a branch older than the release"):
            clone = self.clone(origin)
            git(clone, "switch", "--quiet", "--create", "older", "HEAD~1")
            self.assertEqual(version_fault(clone), "")
        with self.subTest("main after a finished stopped run"):
            origin = self.new_origin()
            self.stop_a_release(origin, lambda tag: self.merge_work(origin, "Text merged during the page."))
            self.start(self.clone(origin), "patch")
            self.assertEqual(served(origin), ("0.19.1", source_of("0.19.1")))
            self.assertEqual(version_fault(self.clone(origin)), "")


class ThisRepository(unittest.TestCase):
    @unittest.skipUnless((ROOT / ".git").exists(), "a source archive has no tag to compare with")
    def test_only_a_release_changes_the_version(self):
        self.assertEqual(version_fault(ROOT), "")


if __name__ == "__main__":
    unittest.main()
