"""Decide whether hk can check only the changed files, or needs to check all.

A change to the lint tools or their configuration can break files it didn't
touch. When in doubt (no base commit, mise fails), the answer is `all`.
"""

import base64
import json
import os
import re
import subprocess
import sys
from collections.abc import Iterable
from pathlib import Path

ALWAYS_ALL = re.compile(
    r"(\.config/)?hk\.pkl"
    r"|\.github/workflows/.+"
    r"|(.+/)?\.?mise(\.[^/]+)?\.lock"
    r"|(.+/)?\.?mise/.+\.lock"
)
# mise can't report a file that is gone
DELETED_MISE_CONFIG = re.compile(
    r"(.+/)?\.?mise(\.[^/]+)?\.toml|(.+/)?\.?mise/.+\.toml|(.+/)?\.tool-versions"
)


class UnknownScopeError(Exception):
    pass


def run(*cmd: str, env: dict[str, str] | None = None) -> str:
    try:
        return subprocess.run(
            cmd, check=True, capture_output=True, text=True, env=env
        ).stdout
    except (OSError, subprocess.CalledProcessError) as error:
        detail = (getattr(error, "stderr", None) or str(error)).strip()
        raise UnknownScopeError(f"`{' '.join(cmd[:2])}` failed: {detail}") from error


def fetch_env() -> dict[str, str]:
    env = dict(os.environ)
    if token := env.get("GITHUB_TOKEN"):
        server = env.get("GITHUB_SERVER_URL", "https://github.com")
        credentials = base64.b64encode(f"x-access-token:{token}".encode()).decode()
        count = int(env.get("GIT_CONFIG_COUNT") or 0)
        # The empty value first drops any header actions/checkout persisted,
        # which git would otherwise send too.
        for value in ("", f"AUTHORIZATION: basic {credentials}"):
            env[f"GIT_CONFIG_KEY_{count}"] = f"http.{server}/.extraheader"
            env[f"GIT_CONFIG_VALUE_{count}"] = value
            count += 1
        env["GIT_CONFIG_COUNT"] = str(count)
    return env


def ensure_commit(ref: str) -> None:
    if not ref.strip("0"):
        raise UnknownScopeError("there is no base commit to compare with")
    try:
        run("git", "cat-file", "-e", f"{ref}^{{commit}}")
    except UnknownScopeError:
        shallow = run("git", "rev-parse", "--is-shallow-repository").strip() == "true"
        depth = ["--depth=1"] if shallow else []
        run(
            *("git", "fetch", "--quiet", "--no-tags", *depth, "origin", ref),
            env=fetch_env(),
        )


def changed_files(base: str) -> dict[str, str]:
    out = run("git", "diff", "--name-status", "--no-renames", "-z", base, "HEAD")
    fields = out.split("\0")
    return dict(zip(fields[1::2], fields[::2], strict=False))


def inside(root: Path, paths: Iterable[Path]) -> set[str]:
    return {
        path.relative_to(root).as_posix() for path in paths if path.is_relative_to(root)
    }


def mise_configs() -> set[str]:
    root = Path(run("git", "rev-parse", "--show-toplevel").strip()).resolve()
    configs = json.loads(run("mise", "config", "ls", "--json"))
    return inside(root, (Path(config["path"]).resolve() for config in configs))


def tooling_changes(base: str) -> list[str]:
    ensure_commit(base)
    configs = mise_configs()
    return sorted(
        path
        for path, status in changed_files(base).items()
        if path in configs
        or ALWAYS_ALL.fullmatch(path)
        or (status == "D" and DELETED_MISE_CONFIG.fullmatch(path))
    )


def main() -> None:
    if len(sys.argv) != 2:
        sys.exit("usage: check_scope.py <base-ref>")
    try:
        tooling = tooling_changes(sys.argv[1])
        reason = f"these changed: {', '.join(tooling)}" if tooling else ""
    except UnknownScopeError as error:
        reason = str(error)
    if reason:
        print(f"Checking all files: {reason}")
    else:
        print("Checking only the changed files: no lint tool or config changed")
    with Path(os.environ["GITHUB_OUTPUT"]).open("a", encoding="utf-8") as output:
        output.write(f"files={'all' if reason else 'changed'}\n")


if __name__ == "__main__":
    main()
