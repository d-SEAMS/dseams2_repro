"""Stage the Voronoi engine from local repositories."""

import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import stage_voronoi_engine as stage


def git(repo, *args):
    done = subprocess.run(
        ["git", *args], cwd=repo, check=True, capture_output=True, text=True, env=stage.git_env()
    )
    return done.stdout.strip()


def commit(repo, message):
    git(repo, "commit", "-q", "--allow-empty", "-m", message)
    return git(repo, "rev-parse", "HEAD")


class VoronoiStaging(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name)
        self.remote = self.root / "remote"
        self.remote.mkdir()
        git(self.remote, "init", "-q", "-b", "develop")
        git(self.remote, "config", "uploadpack.allowAnySHA1InWant", "true")
        self.arm = commit(self.remote, "arm")
        self.base = commit(self.remote, "base")
        self.url = self.remote.as_uri()

    def test_shallow_stage_can_add_the_base_arm(self):
        dest = self.root / "engine"
        git(self.root, "clone", "-q", "--depth=1", self.url, str(dest))
        with self.assertRaises(subprocess.CalledProcessError):
            git(dest, "cat-file", "-e", self.arm)
        with mock.patch.multiple(stage, GITHUB=self.url, BASE_ARM=self.arm):
            stage.fetch_base_arm(dest)
        git(dest, "worktree", "add", "--detach", str(self.root / "arm"), self.arm)
        self.assertEqual(git(self.root / "arm", "rev-parse", "HEAD"), self.arm)

    def bundle(self, name, ref):
        """A bundle of one commit that the remote does not have."""
        work = self.root / f"{name}-work"
        git(self.root, "clone", "-q", self.url, str(work))
        git(work, "checkout", "-q", "-b", ref)
        base = git(work, "rev-parse", "HEAD")
        tip = commit(work, "tip")
        path = self.root / "kit" / f"{name}.bundle"
        path.parent.mkdir(exist_ok=True)
        git(work, "bundle", "create", "-q", str(path), ref, f"^{base}")
        return path, tip

    def from_bundle(self, path, tip, series):
        dest = self.root / "from-bundle"
        with (
            mock.patch.multiple(stage, GITHUB=self.url, SERIES=series),
            mock.patch.object(stage, "read_pin", return_value=self.base),
        ):
            stage.from_bundle(path, dest, tip)
        return git(dest, "log", "-1", "--format=%s")

    def test_bundle_stages_under_any_branch_name(self):
        path, tip = self.bundle("kit", "land/other")
        self.assertEqual(self.from_bundle(path, tip, self.root / "unused"), "tip")

    def test_bundle_on_a_later_base_falls_back_to_the_series(self):
        (self.remote / "file").write_text("later\n")
        git(self.remote, "add", "file")
        commit(self.remote, "later")
        series = self.root / "series.mbox"
        series.write_text(git(self.remote, "format-patch", "--stdout", "-1") + "\n")
        path, tip = self.bundle("kit", "land/v12")
        self.assertEqual(self.from_bundle(path, tip, series), "later")


if __name__ == "__main__":
    unittest.main()
