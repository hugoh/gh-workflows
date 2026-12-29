"""Authenticate a git command without putting the token in its arguments."""

import base64
import os


def token_env(token: str, server: str) -> dict[str, str]:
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
