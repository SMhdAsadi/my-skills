#!/usr/bin/env python3
"""Stateless GitLab MR comment CLI: `verify` and `post [--dry-run]`."""

from __future__ import annotations

import argparse
import difflib
import json
import re
import sys
from pathlib import Path
from urllib.parse import quote

from _common import (
    ScriptError,
    detect_base,
    discover_iid,
    git_head,
    glab_available,
    glab_json,
    is_gitlab_host,
    remote_info,
    repo_root,
)
import verify_anchors

_NON_GITLAB_MARKERS = ("github", "bitbucket", "gitea", "azure")


def _hard_stop_gitlab(host: str) -> ScriptError:
    return ScriptError(
        f"to-mr-comments is GitLab-only. The remote {host!r} is not a confirmed "
        "GitLab instance. Stopping without posting comments."
    )


def _require_gitlab(host: str, *, offline: bool = False, explicit_host: bool = False) -> None:
    lowered = (host or "").lower()
    if not lowered or any(marker in lowered for marker in _NON_GITLAB_MARKERS):
        raise _hard_stop_gitlab(host)
    if offline:
        if "gitlab" in lowered or explicit_host:
            return
        raise _hard_stop_gitlab(host)
    if not is_gitlab_host(host):
        raise _hard_stop_gitlab(host)


def _load_comments_input(source: str | None) -> list[dict]:
    if not source or source == "-":
        raw = sys.stdin.read()
    else:
        raw = Path(source).read_text(encoding="utf-8")
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise ScriptError(f"Invalid JSON input: {exc}") from exc
    if not isinstance(data, list):
        raise ScriptError("Input JSON must be an array of comment objects.")
    comments: list[dict] = []
    for idx, item in enumerate(data, start=1):
        if not isinstance(item, dict):
            raise ScriptError(f"Comment entry #{idx} must be a JSON object.")
        cid = str(item.get("id") or f"C{idx}").strip().upper()
        if cid.isdigit():
            cid = f"C{cid}"
        path = item.get("path")
        line = item.get("line")
        end_line = item.get("end_line") if item.get("end_line") is not None else item.get("endLine")
        kind = item.get("kind")
        if not kind:
            if path and line is not None:
                kind = "inline"
            elif path:
                kind = "file"
            else:
                kind = "mr"
        comments.append(
            {
                "id": cid,
                "kind": kind,
                "path": path,
                "old_path": item.get("old_path") or item.get("oldPath"),
                "line": line,
                "end_line": end_line,
                "body": item.get("body") or "",
            }
        )
    return comments


def _normalize_id(cid: str | None) -> str | None:
    if not cid:
        return None
    text = cid.strip().upper()
    return text if text.startswith("C") else f"C{text}"


def _filter_one(comments: list[dict], one: str | None) -> list[dict]:
    wanted = _normalize_id(one)
    if not wanted:
        return comments
    selected = [c for c in comments if c["id"] == wanted]
    if not selected:
        raise ScriptError(f"Comment {wanted} was not found in input.")
    return selected


def _resolve_repo_and_head(expected_head: str | None = None) -> tuple[Path, str]:
    root = repo_root()
    if root is None:
        raise ScriptError("Not inside a git repository.")
    live_head = git_head(root)
    if expected_head and live_head != expected_head:
        raise ScriptError(
            f"HEAD moved from {expected_head[:7]} to {live_head[:7]}. "
            "Re-read target lines and re-verify before continuing."
        )
    return root, live_head


def _resolve_host_project(root: Path, host: str | None, project: str | None) -> tuple[str, str]:
    inferred = remote_info(root)
    resolved_host = host or (inferred[0] if inferred else "")
    resolved_project = project or (inferred[1] if inferred else "")
    if not resolved_host or not resolved_project:
        raise ScriptError(
            "Could not infer GitLab host and project from `origin`. "
            "Pass --host and --project explicitly."
        )
    return resolved_host, resolved_project


def _mr_endpoint(project: str, iid: str | int, suffix: str = "") -> str:
    return f"projects/{quote(project, safe='')}/merge_requests/{iid}{suffix}"


def _fetch_mr(host: str, project: str, iid: str | int) -> dict:
    data = glab_json(host, "GET", _mr_endpoint(project, iid))
    if not isinstance(data, dict):
        raise ScriptError(f"Unexpected MR response for {project}!{iid}.")
    return data


def _parse_diff_refs(raw: str | None) -> dict | None:
    if not raw:
        return None
    candidate = Path(raw)
    text = candidate.read_text(encoding="utf-8") if candidate.is_file() else raw
    try:
        parsed = json.loads(text)
    except json.JSONDecodeError as exc:
        raise ScriptError(f"Invalid --diff-refs JSON: {exc}") from exc
    if isinstance(parsed, dict) and isinstance(parsed.get("diff_refs"), dict):
        parsed = parsed["diff_refs"]
    if not isinstance(parsed, dict):
        raise ScriptError("--diff-refs must be a JSON object.")
    missing = [k for k in ("base_sha", "start_sha", "head_sha") if not parsed.get(k)]
    if missing:
        raise ScriptError(f"--diff-refs is missing required keys: {', '.join(missing)}")
    return parsed


def _verify_all(comments: list[dict], base: str, head: str, root: Path) -> tuple[bool, list[dict]]:
    ranges, renames = verify_anchors.parse_diff_changes(base, head, root)
    results: list[dict] = []
    all_ok = True
    for comment in comments:
        status, detail = verify_anchors.verify_anchor(comment, ranges, root)
        if status != "ok":
            all_ok = False
        old_path = comment.get("old_path")
        if not old_path and comment["kind"] in ("inline", "file") and comment.get("path"):
            old_path = renames.get(comment["path"])
        if old_path:
            comment["old_path"] = old_path
        results.append(
            {
                "id": comment["id"],
                "kind": comment["kind"],
                "path": comment.get("path"),
                "old_path": old_path,
                "line": comment.get("line"),
                "end_line": comment.get("end_line"),
                "status": status,
                "detail": detail,
            }
        )
    return all_ok, results


# ---------------------------------------------------------------------------
# Payloads & deduplication
# ---------------------------------------------------------------------------


def build_discussion_payload(comment: dict, diff_refs: dict) -> dict | None:
    kind = comment.get("kind")
    if kind == "mr":
        return None
    position = {
        "base_sha": diff_refs["base_sha"],
        "start_sha": diff_refs["start_sha"],
        "head_sha": diff_refs["head_sha"],
    }
    path = comment["path"]
    old_path = comment.get("old_path")
    if kind == "inline":
        position.update(
            {
                "position_type": "text",
                "old_path": old_path or path,
                "new_path": path,
                "new_line": comment["line"],
            }
        )
    elif kind == "file":
        position.update({"position_type": "file", "new_path": path})
        if old_path and old_path != path:
            position["old_path"] = old_path
    else:
        return None
    return {"body": comment["body"], "position": position}


def build_note_payload(comment: dict) -> dict:
    return {"body": comment["body"]}


def build_payload(comment: dict, project: str, iid: str | int, diff_refs: dict) -> tuple[str, dict]:
    if comment["kind"] == "mr":
        return _mr_endpoint(project, iid, "/notes"), build_note_payload(comment)
    payload = build_discussion_payload(comment, diff_refs)
    assert payload is not None
    return _mr_endpoint(project, iid, "/discussions"), payload


def normalize_text(text: str) -> str:
    text = (text or "").lower()
    text = re.sub(r"[#*`_>\[\]()!~]", "", text)
    text = re.sub(r"[^\w\s\u0600-\u06FF]", " ", text)
    return " ".join(text.split())


def note_anchor(note: dict) -> tuple[str | None, int | None]:
    position = note.get("position") or {}
    path = position.get("new_path") or position.get("old_path")
    line = position.get("new_line") or position.get("old_line")
    return path, line


def find_duplicate_note(comment: dict, notes: list[dict]) -> dict | None:
    target_path = comment.get("path") if comment["kind"] != "mr" else None
    target_line = comment.get("line") if comment["kind"] == "inline" else None
    candidate = normalize_text(comment.get("body") or "")
    if not candidate:
        return None
    for note in notes:
        if note.get("system"):
            continue
        note_path, note_line = note_anchor(note)
        if note_path != target_path or note_line != target_line:
            continue
        existing = normalize_text(note.get("body") or "")
        if existing and difflib.SequenceMatcher(None, candidate, existing).ratio() >= 0.9:
            return note
    return None


def list_notes(host: str, project: str, iid: str | int) -> list[dict]:
    notes: list[dict] = []
    for page in range(1, 21):
        data = glab_json(
            host,
            "GET",
            _mr_endpoint(project, iid, f"/discussions?per_page=100&page={page}"),
        )
        if not isinstance(data, list) or not data:
            break
        for discussion in data:
            for note in discussion.get("notes") or []:
                note.setdefault("discussion_id", discussion.get("id"))
                notes.append(note)
        if len(data) < 100:
            break
    return notes


def note_ids(response) -> tuple[int | None, str | None]:
    if not isinstance(response, dict):
        return None, None
    notes = response.get("notes")
    if isinstance(notes, list):
        return (notes[0].get("id") if notes else None), response.get("id")
    return response.get("id"), None


# ---------------------------------------------------------------------------
# Subcommands
# ---------------------------------------------------------------------------


def cmd_verify(args: argparse.Namespace) -> int:
    root, live_head = _resolve_repo_and_head(args.head)
    base = args.base or detect_base(root)
    comments = _load_comments_input(args.input)
    all_ok, results = _verify_all(comments, base, live_head, root)
    report = {
        "head_sha": live_head,
        "base": base,
        "ok": all_ok,
        "results": results,
    }
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return 0 if all_ok else 1


def cmd_post(args: argparse.Namespace) -> int:
    root, live_head = _resolve_repo_and_head(args.head)
    host, project = _resolve_host_project(root, args.host, args.project)
    diff_refs = _parse_diff_refs(args.diff_refs)
    offline_dry_run = args.dry_run and diff_refs is not None and bool(args.iid)
    _require_gitlab(host, offline=offline_dry_run, explicit_host=bool(args.host and args.project))

    comments = _filter_one(_load_comments_input(args.input), args.one)
    if not comments:
        print("Nothing to post.")
        return 0

    iid = str(args.iid) if args.iid else None
    web_url = ""
    base = args.base
    if not offline_dry_run:
        if not glab_available():
            raise ScriptError("`glab` is not installed or not on PATH.")
        if not iid:
            iid = discover_iid(host, project, root)
        mr = _fetch_mr(host, project, iid)
        web_url = mr.get("web_url") or ""
        if diff_refs is None:
            diff_refs = mr.get("diff_refs") or {}
        if not base:
            base = mr.get("target_branch")
    if not base:
        base = detect_base(root)

    missing = [k for k in ("base_sha", "start_sha", "head_sha") if not (diff_refs or {}).get(k)]
    if missing:
        raise ScriptError(f"MR diff_refs missing required keys: {', '.join(missing)}")

    all_ok, results = _verify_all(comments, base, live_head, root)
    if not all_ok:
        failed = [f"{r['id']} ({r['status']}: {r['detail']})" for r in results if r["status"] != "ok"]
        raise ScriptError("Anchor verification failed: " + "; ".join(failed))

    assert iid is not None and diff_refs is not None
    if args.dry_run:
        entries = []
        for comment in comments:
            endpoint, payload = build_payload(comment, project, iid, diff_refs)
            entries.append(
                {
                    "id": comment["id"],
                    "kind": comment["kind"],
                    "method": "POST",
                    "endpoint": endpoint,
                    "payload": payload,
                }
            )
            print(f"{comment['id']}  {comment['kind']:<7} POST {endpoint}")
        print("\nPayloads:\n")
        print(json.dumps(entries, indent=2, ensure_ascii=False))
        print("\nDry run only. Nothing was sent.")
        return 0

    notes = list_notes(host, project, iid)
    posted_ids: list[str] = []
    skipped: list[str] = []

    for comment in comments:
        duplicate = find_duplicate_note(comment, notes)
        if duplicate:
            skipped.append(comment["id"])
            print(f"{comment['id']}  skipped-duplicate  existing note {duplicate.get('id')}")
            continue

        endpoint, payload = build_payload(comment, project, iid, diff_refs)
        try:
            response = glab_json(host, "POST", endpoint, payload)
        except ScriptError as error:
            done = ", ".join(posted_ids) if posted_ids else "none"
            raise ScriptError(
                f"Posting {comment['id']} failed. Posted before the failure: {done}. "
                f"Retry just this comment with `--one {comment['id']}`.\n{error}"
            ) from error

        note_id, _ = note_ids(response)
        posted_ids.append(comment["id"])
        link = f"{web_url}#note_{note_id}" if (web_url and note_id) else ""
        print(f"{comment['id']}  posted  {link}" if link else f"{comment['id']}  posted")

    if posted_ids:
        print(f"\nPosted {len(posted_ids)} comment(s) at {live_head[:7]}.")
    else:
        print("No new comments were posted.")
    if skipped:
        print(f"Skipped {len(skipped)} duplicate(s): {', '.join(skipped)}.")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Stateless GitLab MR comment CLI.")
    sub = parser.add_subparsers(dest="command", required=True)

    p_verify = sub.add_parser("verify", help="Verify comment anchors against base...HEAD.")
    p_verify.add_argument("--base")
    p_verify.add_argument("--head")
    p_verify.add_argument("--input", default="-")

    p_post = sub.add_parser("post", help="Post (or dry-run) GitLab MR comments.")
    p_post.add_argument("--dry-run", action="store_true")
    p_post.add_argument("--host")
    p_post.add_argument("--project")
    p_post.add_argument("--iid")
    p_post.add_argument("--base")
    p_post.add_argument("--head")
    p_post.add_argument("--diff-refs")
    p_post.add_argument("--input", default="-")
    p_post.add_argument("--one")

    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.command == "verify":
        return cmd_verify(args)
    return cmd_post(args)


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except ScriptError as error:
        print(f"error: {error}", file=sys.stderr)
        raise SystemExit(1) from error
