#!/usr/bin/env python3
"""Write VERSION to manifest.json and package.json and, when PUSH_TOKEN is set,
commit, tag and push it.
"""

from __future__ import annotations

import base64
import os
import re
import subprocess
import sys
from pathlib import Path

_VERSION = re.compile(r"\d+\.\d+\.\d+")
_FILES = ("manifest.json", "package.json")
_BOT = "obsidian-release[bot]"


class PushError(Exception):
    pass


def run(*cmd: str, env: dict[str, str] | None = None) -> str:
    return subprocess.run(
        cmd, check=True, text=True, stdout=subprocess.PIPE, env=env
    ).stdout


def push_env(token: str, server: str) -> dict[str, str]:
    """Git config, as environment, that authenticates one command with `token`.

    This keeps the token out of the process arguments and error messages. The
    empty value first drops any header actions/checkout persisted, which git
    would otherwise send too.
    """
    credentials = base64.b64encode(f"x-access-token:{token}".encode()).decode()
    env = dict(os.environ)
    count = int(env.get("GIT_CONFIG_COUNT") or 0)
    for value in ("", f"AUTHORIZATION: basic {credentials}"):
        env[f"GIT_CONFIG_KEY_{count}"] = f"http.{server}/.extraheader"
        env[f"GIT_CONFIG_VALUE_{count}"] = value
        count += 1
    env["GIT_CONFIG_COUNT"] = str(count)
    return env


def apply(version: str) -> None:
    if not _VERSION.fullmatch(version):
        raise ValueError(f"not a version: {version!r}")
    for name in _FILES:
        path = Path(name)
        text, count = re.subn(
            r'("version"\s*:\s*")[^"]*(")',
            rf"\g<1>{version}\g<2>",
            path.read_text(encoding="utf-8"),
            count=1,
        )
        if not count:
            raise ValueError(f"no version field in {name}")
        path.write_text(text, encoding="utf-8")


def push(version: str, token: str, server: str, repository: str, branch: str) -> None:
    run("git", "add", *_FILES)
    run(
        "git",
        "-c",
        f"user.name={_BOT}",
        "-c",
        f"user.email={_BOT}@users.noreply.github.com",
        "commit",
        # A new plugin's files can already have the version of its first release.
        "--allow-empty",
        "-m",
        f"chore(release): {version} [skip ci]",
    )
    run("git", "tag", version)
    # Atomic: if the branch moved, no tag is left behind and the next run releases.
    try:
        run(
            "git",
            "push",
            "--atomic",
            f"{server}/{repository}",
            f"HEAD:refs/heads/{branch}",
            f"refs/tags/{version}",
            env=push_env(token, server),
        )
    except subprocess.CalledProcessError as error:
        raise PushError(f"pushing {version} to {branch} failed (see above)") from error


def summarize(version: str) -> None:
    env = os.environ
    url = (
        f"{env['GITHUB_SERVER_URL']}/{env['GITHUB_REPOSITORY']}/releases/tag/{version}"
    )
    line = (
        f"## ✅ obsidian-release: tagged [{version}]({url}) on {env['GITHUB_REF_NAME']}"
    )
    with Path(env["GITHUB_STEP_SUMMARY"]).open("a", encoding="utf-8") as summary:
        print(line, file=summary)


def main() -> None:
    env = os.environ
    version = env["VERSION"]
    apply(version)
    if token := env.get("PUSH_TOKEN"):
        try:
            push(
                version,
                token,
                env["GITHUB_SERVER_URL"],
                env["GITHUB_REPOSITORY"],
                env["GITHUB_REF_NAME"],
            )
        except PushError as error:
            print(f"::error title=obsidian-release::{error}")
            sys.exit(1)
        summarize(version)


if __name__ == "__main__":
    main()
