import base64
import contextlib
import http.server
import io
import json
import os
import subprocess
import tempfile
import threading
import unittest
from pathlib import Path
from typing import ClassVar
from unittest import mock

import release


class Fake:
    def __init__(self, outputs):
        self.outputs = outputs
        self.calls = []

    def __call__(self, *cmd, env=None):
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
    def test_pushes_commit_and_tag_together(self):
        fake = Fake({})
        with mock.patch.object(release, "run", fake):
            release.push("0.10.0", "tok", "https://github.com", "o/r", "main")
        self.assertEqual(
            fake.calls[-1],
            (
                "git",
                "push",
                "--atomic",
                "https://github.com/o/r",
                "HEAD:refs/heads/main",
                "refs/tags/0.10.0",
            ),
        )
        commit = next(c for c in fake.calls if "commit" in c)
        self.assertIn("chore(release): 0.10.0 [skip ci]", commit)


class FirstReleaseTest(InDir):
    def test_tags_a_version_that_the_files_already_have(self):
        def git(*args):
            return subprocess.run(
                ["git", *args], check=True, capture_output=True, text=True
            ).stdout.strip()

        env = {
            "GIT_CONFIG_GLOBAL": os.devnull,
            "GIT_AUTHOR_NAME": "t",
            "GIT_AUTHOR_EMAIL": "t@example.com",
            "GIT_COMMITTER_NAME": "t",
            "GIT_COMMITTER_EMAIL": "t@example.com",
        }
        with mock.patch.dict(os.environ, env):
            git("init", "-q", "--bare", "remote/o/r")
            git("init", "-q")
            git("add", "manifest.json", "package.json")
            git("commit", "-q", "-m", "feat: first")
            release.apply("0.9.0")
            release.push(
                "0.9.0", "tok", Path("remote").resolve().as_uri(), "o/r", "main"
            )
            refs = git("-C", "remote/o/r", "for-each-ref", "--format=%(refname)")

        self.assertEqual(refs.splitlines(), ["refs/heads/main", "refs/tags/0.9.0"])


class GitServer(http.server.BaseHTTPRequestHandler):
    """Records the Authorization headers git sends, then refuses the push."""

    seen: ClassVar[list[list[str]]] = []

    def do_GET(self):
        self.seen.append(self.headers.get_all("Authorization") or [])
        self.send_response(404)
        self.end_headers()

    def log_message(self, format, *args):
        pass


class FailedPushTest(InDir):
    def test_sends_only_the_push_token_and_does_not_print_it(self):
        GitServer.seen.clear()
        server = http.server.HTTPServer(("127.0.0.1", 0), GitServer)
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        url = f"http://127.0.0.1:{server.server_port}"
        env = {
            "VERSION": "0.10.0",
            "PUSH_TOKEN": "s3cret",
            "GITHUB_SERVER_URL": url,
            "GITHUB_REPOSITORY": "o/r",
            "GITHUB_REF_NAME": "main",
            "GITHUB_STEP_SUMMARY": "summary.md",
            "GIT_CONFIG_GLOBAL": os.devnull,
            "NO_PROXY": "127.0.0.1",
            "no_proxy": "127.0.0.1",
        }
        out = io.StringIO()
        with mock.patch.dict(os.environ, env):
            subprocess.run(["git", "init", "-q"], check=True)
            # What actions/checkout leaves behind by default.
            header = "AUTHORIZATION: basic old"
            subprocess.run(
                ["git", "config", f"http.{url}/.extraheader", header], check=True
            )
            with (
                contextlib.redirect_stdout(out),
                self.assertRaises(SystemExit) as exit_,
            ):
                release.main()

        self.assertEqual(exit_.exception.code, 1)
        self.assertEqual(
            out.getvalue(),
            "::error title=obsidian-release::"
            "pushing 0.10.0 to main failed (see above)\n",
        )
        self.assertFalse(Path("summary.md").exists())
        credentials = base64.b64encode(b"x-access-token:s3cret").decode()
        self.assertTrue(GitServer.seen)
        for headers in GitServer.seen:
            self.assertEqual(headers, [f"basic {credentials}"])
        config = Path(".git/config").read_text()
        self.assertNotIn("s3cret", config)
        self.assertNotIn(credentials, config)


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
