"""Run the "Create a GitHub release" step of release.yml against a fake `gh`."""

import os
import subprocess
from pathlib import Path

import pytest
import yaml

WORKFLOW = Path(__file__).parents[1] / ".github/workflows/release.yml"
FAKE_GH = """#!/usr/bin/env bash
echo "$*" >> "$GH_CALLS"
case "$1 $2" in
  "release view")
    [ "$RELEASE_STATE" != missing ] || exit 1
    echo "$RELEASE_STATE" ;;
  "api -X") [ -z "$API_FAILS" ] || exit 1 ;;
  "api repos/"*) echo sha ;;
esac
"""


@pytest.fixture
def create_release(tmp_path):
    steps = yaml.safe_load(WORKFLOW.read_text())["jobs"]["release"]["steps"]
    script = next(step["run"] for step in steps if step.get("id") == "release")
    gh = tmp_path / "gh"
    gh.write_text(FAKE_GH)
    gh.chmod(0o755)
    repo = tmp_path / "repo"
    repo.mkdir()

    def git(*args):
        identity = ["-c", "user.name=t", "-c", "user.email=t@example.com"]
        subprocess.run(["git", *identity, *args], cwd=repo, check=True)

    git("init", "-q")
    git("commit", "-q", "--allow-empty", "-m", "feat: x")

    def run(*, tags=(), state="missing", **env):
        for tag in tags:
            git("tag", "--no-sign", tag)
        subprocess.run(
            ["bash", "-c", script],
            cwd=repo,
            check=True,
            env={
                **os.environ,
                "PATH": f"{tmp_path}:{os.environ['PATH']}",
                "GH_CALLS": str(tmp_path / "calls"),
                "RELEASE_STATE": state,
                "GITHUB_OUTPUT": str(tmp_path / "output"),
                "GITHUB_STEP_SUMMARY": str(tmp_path / "summary"),
                "GITHUB_REPOSITORY": "o/r",
                "GITHUB_SERVER_URL": "https://github.com",
                "TAG": "",
                "DRY_RUN": "false",
                "EXISTING_TAG": "",
                "INPUT_NOTES": "",
                "COG_NOTES": "",
                "MAJOR_TAG": "false",
                "PACKAGE_COMMAND": "",
                "API_FAILS": "",
                **env,
            },
        )
        output, calls = tmp_path / "output", tmp_path / "calls"
        return (
            output.read_text() if output.exists() else "",
            calls.read_text() if calls.exists() else "",
        )

    return run


def test_a_rerun_creates_a_missing_release(create_release):
    output, calls = create_release(EXISTING_TAG="v1.0.0", tags=["v1.0.0"])

    assert output == "tag=v1.0.0\n"
    assert "release create v1.0.0" in calls


def test_a_rerun_finishes_a_draft_waiting_for_its_files(create_release):
    output, calls = create_release(
        EXISTING_TAG="v1.0.0", state="draft", PACKAGE_COMMAND="make"
    )

    assert output == "tag=v1.0.0\n"
    assert "release create" not in calls


@pytest.mark.parametrize(
    ("state", "package_command"), [("published", "make"), ("draft", "")]
)
def test_a_rerun_leaves_other_releases_alone(create_release, state, package_command):
    output, calls = create_release(
        EXISTING_TAG="v1.0.0", state=state, PACKAGE_COMMAND=package_command
    )

    assert output == ""
    assert "release create" not in calls


@pytest.mark.parametrize(
    ("tag", "moves"),
    [("v1.2.0", False), ("v1.10.0", True), ("v1.11.0", True), ("v1.12.0-rc.1", False)],
)
def test_the_major_tag_only_moves_to_the_newest_release(create_release, tag, moves):
    # v1.11.0 has no local tag, like one that the explicit version step creates.
    _, calls = create_release(
        TAG=tag, MAJOR_TAG="true", tags=["v1.2.0", "v1.9.0", "v1.10.0", "v1.99.0-rc.1"]
    )

    assert f"release create {tag}" in calls
    assert ("git/refs/tags/v1 " in calls) is moves


def test_a_failed_major_tag_move_leaves_the_release_to_a_rerun(
    create_release, tmp_path
):
    with pytest.raises(subprocess.CalledProcessError):
        create_release(TAG="v1.0.0", MAJOR_TAG="true", API_FAILS="1")

    assert "release create" not in (tmp_path / "calls").read_text()
