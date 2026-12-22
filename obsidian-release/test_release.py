import json
import os
import tempfile
import unittest
from pathlib import Path
from typing import ClassVar
from unittest import mock

import release


class Fake:
    def __init__(self, outputs):
        self.outputs = outputs
        self.calls = []

    def __call__(self, *cmd):
        self.calls.append(cmd)
        return self.outputs.get(cmd[:2], "")


class InDir(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.addCleanup(os.chdir, os.getcwd())
        os.chdir(tmp.name)
        Path("manifest.json").write_text('{\n\t"id": "x",\n\t"version": "0.9.0"\n}\n')
        Path("package.json").write_text('{\n  "name": "é",\n  "version": "0.9.0"\n}\n')


class ApplyTest(InDir):
    def test_sets_the_version_and_keeps_the_formatting(self):
        release.apply("0.10.0")
        self.assertEqual(
            Path("manifest.json").read_text(),
            '{\n\t"id": "x",\n\t"version": "0.10.0"\n}\n',
        )
        self.assertEqual(
            json.loads(Path("package.json").read_text())["version"], "0.10.0"
        )
        self.assertIn('  "name": "é"', Path("package.json").read_text())

    def test_rejects_anything_but_a_plain_version(self):
        with self.assertRaises(ValueError):
            release.apply('1.0.0"; rm')


class PushTest(InDir):
    def test_pushes_commit_and_tag_together_with_the_token(self):
        fake = Fake({})
        with mock.patch.object(release, "run", fake):
            release.push("0.10.0", "tok", "o/r", "main")
        self.assertEqual(
            fake.calls[-1],
            (
                "git",
                "push",
                "--atomic",
                "https://x-access-token:tok@github.com/o/r",
                "HEAD:refs/heads/main",
                "refs/tags/0.10.0",
            ),
        )
        commit = next(c for c in fake.calls if "commit" in c)
        self.assertIn("chore(release): 0.10.0 [skip ci]", commit)


class MainTest(InDir):
    def test_only_writes_the_files_without_a_token(self):
        fake = Fake({})
        with (
            mock.patch.object(release, "run", fake),
            mock.patch.dict(os.environ, {"VERSION": "0.10.0"}, clear=True),
        ):
            release.main()
        self.assertEqual(
            json.loads(Path("manifest.json").read_text())["version"], "0.10.0"
        )
        self.assertEqual(fake.calls, [])


class SummaryTest(InDir):
    ENV: ClassVar[dict[str, str]] = {
        "VERSION": "0.10.0",
        "GITHUB_REPOSITORY": "o/r",
        "GITHUB_REF_NAME": "main",
        "GITHUB_SERVER_URL": "https://github.com",
        "GITHUB_STEP_SUMMARY": "summary.md",
    }

    def release(self, **env):
        with (
            mock.patch.object(release, "run", Fake({})),
            mock.patch.dict(os.environ, {**self.ENV, **env}, clear=True),
        ):
            release.main()

    def test_links_the_release_once_it_is_tagged(self):
        self.release(PUSH_TOKEN="tok")
        self.assertEqual(
            Path("summary.md").read_text(),
            "## ✅ obsidian-release: tagged "
            "[0.10.0](https://github.com/o/r/releases/tag/0.10.0) on main\n",
        )

    def test_says_nothing_when_it_only_writes_the_files(self):
        self.release()
        self.assertFalse(Path("summary.md").exists())


if __name__ == "__main__":
    unittest.main()
