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


if __name__ == "__main__":
    unittest.main()
