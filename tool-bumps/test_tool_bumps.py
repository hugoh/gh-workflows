import contextlib
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import tool_bumps


def git(cwd, *args):
    subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True)


def write_manifest(cwd, body):
    (Path(cwd) / "mise.toml").write_text(body)


def commit(cwd, message):
    git(cwd, "add", "-A")
    git(cwd, "commit", "-m", message)
    return subprocess.run(
        ["git", "rev-parse", "HEAD"],
        cwd=cwd,
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()


def run(cwd, base, *extra, summary=""):
    argv = ["tool_bumps.py", base, *extra]
    buf = io.StringIO()
    prev = os.getcwd()
    os.chdir(cwd)
    try:
        with (
            mock.patch.object(sys, "argv", argv),
            mock.patch.dict(os.environ, {"GITHUB_STEP_SUMMARY": str(summary)}),
            contextlib.redirect_stdout(buf),
        ):
            tool_bumps.main()
    finally:
        os.chdir(prev)
    return json.loads(buf.getvalue())


class ToolBumpsTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.repo = tmp.name
        git(self.repo, "init", "-q")
        git(self.repo, "config", "user.email", "t@example.com")
        git(self.repo, "config", "user.name", "t")

    def test_writes_a_summary_of_changed_tools(self):
        write_manifest(self.repo, '[tools]\nuv = "1"\nhk = "1"\n')
        base = commit(self.repo, "base")
        write_manifest(self.repo, '[tools]\nuv = "2"\nhk = "1"\n')
        commit(self.repo, "bump")
        summary = Path(self.repo) / "summary.md"

        run(self.repo, base, summary=summary)

        self.assertEqual(
            summary.read_text(),
            f"## ✅ tool-bumps: 1 tool(s) changed since `{base}`\n\n- `uv`\n",
        )

    def test_summary_when_nothing_changed(self):
        write_manifest(self.repo, '[tools]\nuv = "1"\n')
        base = commit(self.repo, "base")
        summary = Path(self.repo) / "summary.md"

        run(self.repo, base, summary=summary)

        self.assertEqual(
            summary.read_text(),
            f"## ✅ tool-bumps: 0 tool(s) changed since `{base}`\n",
        )

    def test_changed_removed_added_and_unchanged(self):
        write_manifest(
            self.repo,
            '[tools]\ncopier = "9.4.1"\nshellcheck = "0.10.0"\n',
        )
        base = commit(self.repo, "base")
        write_manifest(
            self.repo,
            '[tools]\ncopier = "9.5.0"\nhk = "1.0.0"\n',
        )
        commit(self.repo, "bump")

        self.assertEqual(
            run(self.repo, base),
            {"copier": True, "shellcheck": True, "hk": True},
        )

    def test_no_changes(self):
        body = '[tools]\ncopier = "9.4.1"\n'
        write_manifest(self.repo, body)
        base = commit(self.repo, "base")
        (Path(self.repo) / "other.txt").write_text("x")
        commit(self.repo, "unrelated")

        self.assertEqual(run(self.repo, base), {"copier": False})

    def test_manifest_absent_at_base(self):
        (Path(self.repo) / "other.txt").write_text("x")
        base = commit(self.repo, "base")
        write_manifest(self.repo, '[tools]\ncopier = "9.4.1"\n')
        commit(self.repo, "add manifest")

        self.assertEqual(run(self.repo, base), {"copier": True})

    def test_custom_manifest_name(self):
        (Path(self.repo) / "custom.toml").write_text('[tools]\nfoo = "1"\n')
        base = commit(self.repo, "base")
        (Path(self.repo) / "custom.toml").write_text('[tools]\nfoo = "2"\n')
        commit(self.repo, "bump")

        self.assertEqual(run(self.repo, base, "custom.toml"), {"foo": True})

    def test_rejects_a_manifest_missing_at_head(self):
        write_manifest(self.repo, '[tools]\nuv = "1"\n')
        base = commit(self.repo, "base")

        with self.assertRaisesRegex(SystemExit, "no mise.tml at HEAD"):
            run(self.repo, base, "mise.tml")

    def test_rejects_an_unknown_base(self):
        write_manifest(self.repo, '[tools]\nuv = "1"\n')
        commit(self.repo, "base")

        with self.assertRaisesRegex(SystemExit, "no commit deadbeef"):
            run(self.repo, "deadbeef")

    def test_marks_every_tool_changed_when_a_force_push_dropped_the_base(self):
        write_manifest(self.repo, '[tools]\nuv = "1"\nhk = "2"\n')
        commit(self.repo, "base")

        self.assertEqual(run(self.repo, "deadbeef" * 5), {"uv": True, "hk": True})

    def test_rejects_a_base_missing_from_a_shallow_checkout(self):
        write_manifest(self.repo, '[tools]\nuv = "1"\n')
        base = commit(self.repo, "base")
        write_manifest(self.repo, '[tools]\nuv = "2"\n')
        commit(self.repo, "bump")
        clone = Path(self.repo) / "clone"
        git(self.repo, "clone", "--depth=1", Path(self.repo).as_uri(), str(clone))

        with self.assertRaisesRegex(SystemExit, "fetch-depth: 0"):
            run(clone, base)

    def test_rejects_wrong_arg_count(self):
        with self.assertRaises(SystemExit):
            run(self.repo, "base", "manifest", "extra")


if __name__ == "__main__":
    unittest.main()
