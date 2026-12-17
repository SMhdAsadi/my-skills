#!/usr/bin/env python3
"""Shared git and glab helpers for the to-mr-comments scripts."""

from __future__ import annotations

import json
import os
import re
import subprocess
from pathlib import Path
from urllib.parse import quote

_REMOTE_PATTERNS = (
    re.compile(r"^git@(?P<host>[^:]+):(?P<path>.+?)(?:\.git)?$"),
    re.compile(r"^ssh://[^@/]+@(?P<host>[^:/]+)(?::\d+)?/(?P<path>.+?)(?:\.git)?$"),
    re.compile(r"^https?://(?:[^@/]+@)?(?P<host>[^/]+)/(?P<path>.+?)(?:\.git)?/?$"),
)

_NON_GITLAB_MARKERS = ("github", "bitbucket", "gitea", "azure")


class ScriptError(RuntimeError):
    """A failure worth showing the user verbatim, with one actionable next step."""


def run(cmd, *, cwd=None, check=True, env=None, input_text=None):
    """Run a command, raising ScriptError with the first lines of stderr on failure."""
    merged_env = {**os.environ, **env} if env else None
    try:
        proc = subprocess.run(
            cmd,
            cwd=cwd,
            capture_output=True,
            text=True,
            check=False,
            env=merged_env,
            input=input_text,
        )
    except FileNotFoundError as exc:
        raise ScriptError(
            f"`{cmd[0]}` is not installed or not on PATH. Install it and try again."
        ) from exc
    if check and proc.returncode != 0:
        detail = (proc.stderr or proc.stdout or "").strip().splitlines()[:6]
        label = " ".join(cmd[:2])
        raise ScriptError(f"`{label}` failed:\n" + "\n".join(detail))
    return proc


def repo_root(start=None) -> Path | None:
    proc = run(["git", "rev-parse", "--show-toplevel"], cwd=start, check=False)
    if proc.returncode != 0:
        return None
    return Path(proc.stdout.strip())


def parse_remote(url: str) -> tuple[str, str] | None:
    """Split a git remote URL into (host, group/path), dropping any port."""
    url = url.strip()
    for pattern in _REMOTE_PATTERNS:
        match = pattern.match(url)
        if match:
            host = match.group("host").split(":")[0].lower()
            path = match.group("path").strip("/")
            if path:
                return host, path
    return None


def git_head(root: Path) -> str:
    proc = run(["git", "rev-parse", "HEAD"], cwd=root, check=False)
    if proc.returncode != 0:
        raise ScriptError("Could not resolve HEAD; run this inside the MR checkout.")
    return proc.stdout.strip()


def current_branch(root: Path) -> str:
    proc = run(["git", "rev-parse", "--abbrev-ref", "HEAD"], cwd=root, check=False)
    if proc.returncode != 0:
        raise ScriptError("Could not resolve the current branch.")
    return proc.stdout.strip()


def remote_info(root: Path) -> tuple[str, str] | None:
    proc = run(["git", "remote", "get-url", "origin"], cwd=root, check=False)
    if proc.returncode != 0:
        return None
    return parse_remote(proc.stdout.strip())


def detect_base(root: Path) -> str:
    proc = run(
        ["git", "rev-parse", "--abbrev-ref", "--symbolic-full-name", "@{upstream}"],
        cwd=root,
        check=False,
    )
    if proc.returncode == 0:
        upstream = proc.stdout.strip()
        return upstream.split("/", 1)[-1] if "/" in upstream else upstream
    for candidate in ("main", "master", "develop"):
        exists = run(
            ["git", "rev-parse", "--verify", "--quiet", candidate],
            cwd=root,
            check=False,
        )
        if exists.returncode == 0:
            return candidate
    raise ScriptError("Could not resolve a base branch. Pass --base <ref>.")


def glab_available() -> bool:
    try:
        proc = run(["glab", "--version"], check=False)
    except ScriptError:
        return False
    return proc.returncode == 0


def is_gitlab_host(host: str) -> bool:
    if not host:
        return False
    lowered = host.lower()
    if any(marker in lowered for marker in _NON_GITLAB_MARKERS):
        return False
    if "gitlab" in lowered:
        return True
    try:
        proc = run(["glab", "api", "--hostname", host, "version"], check=False)
    except ScriptError:
        return False
    return proc.returncode == 0


def glab_json(host: str, method: str, endpoint: str, payload=None):
    """Execute a `glab api` request and parse JSON, treating 204 writes as `{}`."""
    cmd = ["glab", "api", "--hostname", host]
    if method != "GET":
        cmd += ["--method", method]
    cmd.append(endpoint)
    input_text = None
    if payload is not None:
        input_text = json.dumps(payload)
        cmd += ["--input", "-"]
    try:
        proc = run(cmd, input_text=input_text)
    except ScriptError as error:
        message = str(error)
        if "not installed" in message:
            raise ScriptError(
                "`glab` is not installed or not on PATH. Install it from "
                "https://gitlab.com/gitlab-org/cli#installation."
            ) from error
        if any(
            marker in message.lower()
            for marker in ("401", "403", "unauthorized", "forbidden")
        ):
            raise ScriptError(
                f"`{' '.join(cmd)}` failed:\n{message}\n"
                f"The token for {host} needs `api` scope."
            ) from error
        raise ScriptError(f"`{' '.join(cmd)}` failed:\n{message}") from error

    stdout = (proc.stdout or "").strip()
    if not stdout:
        if method != "GET":
            return {}
        raise ScriptError(f"`{' '.join(cmd)}` returned an empty response.")
    try:
        return json.loads(stdout)
    except json.JSONDecodeError as error:
        raise ScriptError(
            f"`{' '.join(cmd)}` returned non-JSON output: {stdout[:200]!r}"
        ) from error


def discover_iid(host: str, project: str, root: Path) -> str:
    branch = current_branch(root)
    endpoint = (
        f"projects/{quote(project, safe='')}/merge_requests"
        f"?source_branch={quote(branch, safe='')}&state=opened&per_page=1"
    )
    data = glab_json(host, "GET", endpoint)
    if not isinstance(data, list) or not data:
        raise ScriptError(
            f"No open merge request found for branch {branch!r} in {project}. "
            "Pass --iid explicitly."
        )
    return str(data[0]["iid"])
