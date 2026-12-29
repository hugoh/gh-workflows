"""Run the release job's scripts of release.yml against a fake `gh`."""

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


def step_script(step_id):
    steps = yaml.safe_load(WORKFLOW.read_text())["jobs"]["release"]["steps"]
    return next(step["run"] for step in steps if step.get("id") == step_id)


def fake_repo(tmp_path):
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
    return repo, git


@pytest.fixture
def create_release(tmp_path):
    script = step_script("release")
    repo, git = fake_repo(tmp_path)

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


@pytest.fixture
def tag_version(tmp_path):
    repo, git = fake_repo(tmp_path)
    git("tag", "--no-sign", "v1.0.0")
    git("commit", "-q", "--allow-empty", "-m", "feat: y")
    git("tag", "--no-sign", "v1.1.0")

    def run(version, *, branch="main", is_draft="missing"):
        output, calls = tmp_path / "output", tmp_path / "calls"
        result = subprocess.run(
            ["bash", "-c", step_script("explicit")],
            cwd=repo,
            check=False,
            capture_output=True,
            text=True,
            env={
                **os.environ,
                "PATH": f"{tmp_path}:{os.environ['PATH']}",
                "GH_CALLS": str(calls),
                "RELEASE_STATE": is_draft,
                "API_FAILS": "",
                "GITHUB_OUTPUT": str(output),
                "GITHUB_REPOSITORY": "o/r",
                "GITHUB_REF": f"refs/heads/{branch}",
                "DEFAULT_BRANCH": "main",
                "VERSION": version,
                "DRY_RUN": "false",
            },
        )
        return (
            result,
            output.read_text() if output.exists() else "",
            calls.read_text() if calls.exists() else "",
        )

    return run


@pytest.mark.parametrize(
    ("version", "branch"), [("1.2.0", "main"), ("1.2.0-rc.1", "feature")]
)
def test_an_explicit_version_is_tagged(tag_version, version, branch):
    result, output, calls = tag_version(version, branch=branch)

    assert result.returncode == 0
    assert output == f"tag=v{version}\n"
    assert f"ref=refs/tags/v{version}" in calls


@pytest.mark.parametrize(
    ("version", "branch", "error"),
    [
        ("v1.2.0", "main", "invalid version"),
        ("1.2", "main", "invalid version"),
        ("01.2.0", "main", "invalid version"),
        ("1.2.0-rc.1; id", "main", "invalid version"),
        ("1.2.0", "feature", "a stable release must come from main"),
        ("1.0.0", "main", "v1.0.0 already exists"),
    ],
)
def test_a_wrong_explicit_version_is_refused(tag_version, version, branch, error):
    result, output, calls = tag_version(version, branch=branch)

    assert result.returncode == 1
    assert error in result.stdout
    assert output == calls == ""


@pytest.mark.parametrize("is_draft", ["missing", "true"])
def test_a_rerun_reuses_the_tag_of_an_unfinished_release(tag_version, is_draft):
    result, output, calls = tag_version("1.1.0", is_draft=is_draft)

    assert result.returncode == 0
    assert output == "tag=v1.1.0\n"
    assert "refs/tags" not in calls


def test_a_published_version_is_not_released_again(tag_version):
    result, output, _ = tag_version("1.1.0", is_draft="false")

    assert result.returncode == 1
    assert "v1.1.0 already exists" in result.stdout
    assert output == ""
