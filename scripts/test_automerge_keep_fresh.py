import os
import subprocess
from pathlib import Path

SCRIPT = Path(__file__).with_name("automerge-keep-fresh.sh")


def run_script(tmp_path, gh_script, *, pr_number="", **extra_env):
    gh = tmp_path / "gh"
    gh.write_text(gh_script)
    gh.chmod(0o755)
    env = {
        **os.environ,
        "GH_REPO": "owner/repo",
        "GH_TOKEN": "test-token",
        "PATH": f"{tmp_path}:{os.environ['PATH']}",
        "PR_NUMBER": pr_number,
        "GITHUB_STEP_SUMMARY": str(tmp_path / "summary.md"),
        **extra_env,
    }
    return subprocess.run(
        ["bash", SCRIPT],
        env=env,
        capture_output=True,
        text=True,
        check=True,
    )


def test_updates_all_behind_auto_merge_prs(tmp_path):
    result = run_script(
        tmp_path,
        """#!/usr/bin/env bash
set -e
if [[ "$1 $2" == "pr list" ]]; then
  printf '12 BEHIND\\n15 BEHIND\\n16 CLEAN\\n'
elif [[ "$1" == "api" ]]; then
  printf '%s\\n' "$*"
fi
""",
    )

    assert "Updating PR #12" in result.stdout
    assert "Updating PR #15" in result.stdout
    assert result.stdout.count("pulls/") == 2
    assert (tmp_path / "summary.md").read_text() == (
        "## ✅ automerge-keep-fresh: 2 PR(s) updated\n\n- #12\n- #15\n"
    )


def test_waits_until_every_merge_state_is_known(tmp_path):
    state = tmp_path / "state"
    state.write_text("0")
    result = run_script(
        tmp_path,
        """#!/usr/bin/env bash
set -e
state="${GH_TEST_STATE:?}"
if [[ "$1 $2" == "pr list" ]]; then
  count=$(cat "$state")
  printf '%s' "$((count + 1))" > "$state"
  echo "12 BEHIND"
  if [[ "$count" -ge 2 ]]; then echo "15 BEHIND"; else echo "15 UNKNOWN"; fi
fi
""",
        GH_TEST_STATE=str(state),
        MAX_ATTEMPTS="5",
        RETRY_SECONDS="0",
    )

    assert "Updating PR #12" in result.stdout
    assert "Updating PR #15" in result.stdout
    assert state.read_text() == "3"


def test_does_not_wait_when_no_pr_is_behind(tmp_path):
    calls = tmp_path / "calls"
    run_script(
        tmp_path,
        """#!/usr/bin/env bash
echo call >> "$GH_TEST_CALLS"
echo "12 CLEAN"
""",
        GH_TEST_CALLS=str(calls),
        RETRY_SECONDS="0",
    )

    assert calls.read_text() == "call\n"


def test_a_failed_update_does_not_stop_the_others(tmp_path):
    result = run_script(
        tmp_path,
        """#!/usr/bin/env bash
if [[ "$1 $2" == "pr list" ]]; then
  printf '12 BEHIND\\n15 BEHIND\\n'
elif [[ "$2" == */12/* ]]; then
  exit 1
fi
""",
    )

    assert "::warning title=automerge-keep-fresh::could not update PR #12" in (
        result.stdout
    )
    assert (tmp_path / "summary.md").read_text() == (
        "## ✅ automerge-keep-fresh: 1 PR(s) updated\n\n- #15\n"
    )


def test_updates_only_requested_pr(tmp_path):
    result = run_script(
        tmp_path,
        """#!/usr/bin/env bash
set -e
if [[ "$1 $2" == "pr view" ]]; then
  [[ "$3" == "12" ]] && printf '12 BEHIND\\n'
elif [[ "$1" == "api" ]]; then
  printf '%s\\n' "$*"
fi
""",
        pr_number="12",
    )

    assert "Updating PR #12" in result.stdout
    assert "pr list" not in result.stdout


def test_waits_for_the_requested_prs_merge_state(tmp_path):
    state = tmp_path / "state"
    state.write_text("0")
    result = run_script(
        tmp_path,
        """#!/usr/bin/env bash
set -e
state="${GH_TEST_STATE:?}"
if [[ "$1 $2" == "pr view" ]]; then
  count=$(cat "$state")
  printf '%s' "$((count + 1))" > "$state"
  if [[ "$count" -ge 2 ]]; then echo "12 BEHIND"; else echo "12 UNKNOWN"; fi
fi
""",
        pr_number="12",
        GH_TEST_STATE=str(state),
        MAX_ATTEMPTS="3",
        RETRY_SECONDS="0",
    )

    assert "Updating PR #12" in result.stdout


def test_warns_when_the_merge_state_stays_unknown(tmp_path):
    result = run_script(
        tmp_path,
        "#!/usr/bin/env bash\necho '12 UNKNOWN'\n",
        pr_number="12",
        MAX_ATTEMPTS="2",
        RETRY_SECONDS="0",
    )

    assert "::warning" in result.stdout
    assert "Updating" not in result.stdout


def test_summarizes_when_no_pr_is_updated(tmp_path):
    run_script(tmp_path, "#!/usr/bin/env bash\n", pr_number="12")

    assert (tmp_path / "summary.md").read_text() == (
        "## ✅ automerge-keep-fresh: no PR updated\n"
    )
