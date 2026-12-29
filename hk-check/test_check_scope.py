import os
import subprocess
import sys
from pathlib import Path

import check_scope
import pytest

LINT = ".config/mise/conf.d/lint.toml"
EMPTY_TOOLS = "[tools]\n"


def git(cwd, *args):
    return subprocess.run(
        ["git", *args], cwd=cwd, check=True, capture_output=True, text=True
    ).stdout.strip()


def write(repo, path, body):
    target = repo / path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(body)


def commit(repo):
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "test")
    return git(repo, "rev-parse", "HEAD")


@pytest.fixture
def repo(tmp_path, monkeypatch):
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", os.devnull)
    repo = tmp_path / "repo"
    repo.mkdir()
    git(repo, "init", "-q")
    git(repo, "config", "user.email", "t@example.com")
    git(repo, "config", "user.name", "t")
    for path in ("mise.toml", "mise.ci.toml", LINT):
        write(repo, path, EMPTY_TOOLS)
    for path in ("mise.lock", "hk.pkl", ".github/workflows/ci.yml", "README.md"):
        write(repo, path, "before\n")
    monkeypatch.chdir(repo)
    monkeypatch.setenv("MISE_TRUSTED_CONFIG_PATHS", str(tmp_path.resolve()))
    monkeypatch.setenv("MISE_ENV", "ci")
    monkeypatch.delenv("GITHUB_TOKEN", raising=False)
    return repo


def scope(monkeypatch, tmp_path, base):
    output = tmp_path / "output"
    monkeypatch.setenv("GITHUB_OUTPUT", str(output))
    monkeypatch.setattr(sys, "argv", ["check_scope.py", base])
    check_scope.main()
    return output.read_text()


def test_ordinary_change_checks_changed_files(repo, monkeypatch, tmp_path):
    base = commit(repo)
    write(repo, "README.md", "after\n")
    write(repo, "docs/mise.md", "new\n")
    commit(repo)

    assert scope(monkeypatch, tmp_path, base) == "files=changed\n"


@pytest.mark.parametrize("path", ["mise.toml", "mise.ci.toml", LINT])
def test_mise_config_change_checks_all(repo, monkeypatch, tmp_path, capsys, path):
    base = commit(repo)
    write(repo, path, '[env]\nA = "1"\n')
    commit(repo)

    assert scope(monkeypatch, tmp_path, base) == "files=all\n"
    assert path in capsys.readouterr().out


@pytest.mark.parametrize(
    "path", ["mise.lock", "hk.pkl", ".config/hk.pkl", ".github/workflows/ci.yml"]
)
def test_lock_hk_or_workflow_change_checks_all(repo, monkeypatch, tmp_path, path):
    base = commit(repo)
    write(repo, path, "after\n")
    commit(repo)

    assert scope(monkeypatch, tmp_path, base) == "files=all\n"


@pytest.mark.parametrize("path", ["mise.toml", "mise.ci.toml", LINT])
def test_deleted_mise_config_checks_all(repo, monkeypatch, tmp_path, path):
    base = commit(repo)
    (repo / path).unlink()
    commit(repo)

    assert scope(monkeypatch, tmp_path, base) == "files=all\n"


def test_renamed_mise_config_checks_all(repo, monkeypatch, tmp_path):
    base = commit(repo)
    (repo / LINT).rename(repo / "lint.toml")
    commit(repo)

    assert scope(monkeypatch, tmp_path, base) == "files=all\n"


@pytest.mark.parametrize("base", ["", "0" * 40, "deadbeef" * 5])
def test_missing_base_checks_all(repo, monkeypatch, tmp_path, base):
    commit(repo)

    assert scope(monkeypatch, tmp_path, base) == "files=all\n"


def test_base_is_fetched_into_a_shallow_checkout(repo, monkeypatch, tmp_path):
    base = commit(repo)
    write(repo, "README.md", "after\n")
    commit(repo)
    clone = tmp_path / "clone"
    git(tmp_path, "clone", "-q", "--depth=1", repo.as_uri(), str(clone))
    monkeypatch.chdir(clone)

    assert scope(monkeypatch, tmp_path, base) == "files=changed\n"


def test_failing_mise_checks_all(repo, monkeypatch, tmp_path):
    base = commit(repo)
    write(repo, "README.md", "after\n")
    commit(repo)
    write(tmp_path, "bin/mise", "#!/bin/sh\nexit 1\n")
    (tmp_path / "bin/mise").chmod(0o755)
    monkeypatch.setenv("PATH", f"{tmp_path / 'bin'}{os.pathsep}{os.environ['PATH']}")

    assert scope(monkeypatch, tmp_path, base) == "files=all\n"


def test_token_is_sent_only_to_the_github_server(monkeypatch):
    monkeypatch.delenv("GIT_CONFIG_COUNT", raising=False)
    monkeypatch.setenv("GITHUB_TOKEN", "secret")
    monkeypatch.setenv("GITHUB_SERVER_URL", "https://github.example")

    env = check_scope.fetch_env()

    assert env["GIT_CONFIG_COUNT"] == "2"
    assert env["GIT_CONFIG_KEY_1"] == "http.https://github.example/.extraheader"
    assert env["GIT_CONFIG_VALUE_1"] == (
        "AUTHORIZATION: basic eC1hY2Nlc3MtdG9rZW46c2VjcmV0"
    )


def test_token_replaces_a_persisted_header_and_keeps_other_config(repo, monkeypatch):
    url = "https://github.example"
    git(repo, "config", f"http.{url}/.extraheader", "AUTHORIZATION: basic old")
    monkeypatch.setenv("GITHUB_TOKEN", "secret")
    monkeypatch.setenv("GITHUB_SERVER_URL", url)
    monkeypatch.setenv("GIT_CONFIG_COUNT", "1")
    monkeypatch.setenv("GIT_CONFIG_KEY_0", "test.kept")
    monkeypatch.setenv("GIT_CONFIG_VALUE_0", "yes")

    env = check_scope.fetch_env()

    def config(*args):
        return check_scope.run("git", "config", *args, env=env).splitlines()

    # git drops the values that come before an empty one.
    assert config("--get-urlmatch", "http.extraheader", f"{url}/o/r") == [
        "AUTHORIZATION: basic eC1hY2Nlc3MtdG9rZW46c2VjcmV0"
    ]
    assert config("--get-all", f"http.{url}/.extraheader") == [
        "AUTHORIZATION: basic old",
        "",
        "AUTHORIZATION: basic eC1hY2Nlc3MtdG9rZW46c2VjcmV0",
    ]
    assert config("--get", "test.kept") == ["yes"]


def test_rejects_wrong_arg_count(monkeypatch):
    monkeypatch.setattr(sys, "argv", ["check_scope.py"])

    with pytest.raises(SystemExit, match="usage"):
        check_scope.main()


def test_paths_outside_the_repo_are_ignored(tmp_path):
    configs = [tmp_path / "repo/mise.toml", tmp_path / "home/config.toml"]

    assert check_scope.inside(tmp_path / "repo", configs) == {"mise.toml"}


def test_helper_is_beside_the_action():
    assert Path(check_scope.__file__).with_name("action.yml").exists()
