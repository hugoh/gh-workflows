"""Emit a JSON map of which manifest [tools] entries changed since a git ref."""

import json
import os
import re
import subprocess
import sys
import tomllib
from pathlib import Path


def rev_parse(*args: str) -> str:
    return subprocess.run(
        ["git", "rev-parse", *args], capture_output=True, check=False, text=True
    ).stdout.strip()


def has_commit(ref: str) -> bool:
    if rev_parse("--verify", "--quiet", f"{ref}^{{commit}}"):
        return True
    # A force push drops the commit before it from the history.
    full_history = rev_parse("--is-shallow-repository") == "false"
    if full_history and re.fullmatch(r"[0-9a-f]{40}", ref):
        return False
    sys.exit(f"tool-bumps: no commit {ref}: check out with fetch-depth: 0")


def load_tools(ref: str, manifest: str) -> dict | None:
    proc = subprocess.run(
        ["git", "show", f"{ref}:{manifest}"], capture_output=True, check=False
    )
    if proc.returncode != 0:
        return None
    return tomllib.loads(proc.stdout.decode()).get("tools", {})


def write_summary(base_ref: str, changed: dict) -> None:
    path = os.environ.get("GITHUB_STEP_SUMMARY")
    if not path:
        return
    bumped = sorted(key for key, is_changed in changed.items() if is_changed)
    text = f"## ✅ tool-bumps: {len(bumped)} tool(s) changed since `{base_ref}`\n"
    if bumped:
        text += "\n" + "".join(f"- `{key}`\n" for key in bumped)
    with Path(path).open("a", encoding="utf-8") as summary:
        summary.write(text)


def main() -> None:
    if not 2 <= len(sys.argv) <= 3:
        sys.exit("usage: tool_bumps.py <base-ref> [manifest]")
    base_ref = sys.argv[1]
    manifest = sys.argv[2] if len(sys.argv) == 3 else "mise.toml"
    base_tools = (
        load_tools(base_ref, manifest) if has_commit(base_ref) else None
    ) or {}
    head_tools = load_tools("HEAD", manifest)
    if head_tools is None:
        sys.exit(f"tool-bumps: no {manifest} at HEAD")
    changed = {
        key: base_tools.get(key) != head_tools.get(key)
        for key in set(base_tools) | set(head_tools)
    }
    print(json.dumps(changed))
    write_summary(base_ref, changed)


if __name__ == "__main__":
    main()
