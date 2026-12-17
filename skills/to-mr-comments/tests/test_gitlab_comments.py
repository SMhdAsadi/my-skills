#!/usr/bin/env python3
"""Tests for gitlab_comments.py (`verify` and `post [--dry-run]`, stdlib, no network)."""

from __future__ import annotations

import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "scripts"))

import _common  # noqa: E402
import gitlab_comments as gc  # noqa: E402
import helpers  # noqa: E402


DIFF_REFS = {
    "base_sha": "1" * 40,
    "start_sha": "2" * 40,
    "head_sha": "3" * 40,
}


def run_cli(argv: list[str], stdin_data: str = "") -> tuple[int, str]:
    buf = io.StringIO()
    with mock.patch.object(sys, "stdin", io.StringIO(stdin_data)):
        with contextlib.redirect_stdout(buf):
            code = gc.main(argv)
    return code, buf.getvalue()


class VerifyTests(unittest.TestCase, helpers.RepoCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.prepare_repo(Path(self.tmp.name))

    def tearDown(self):
        self.cleanup_repo()
        self.tmp.cleanup()

    def test_verify_auto_detects_base_when_omitted_and_attaches_rename_old_path(self):
        # build_repo creates `master` or `main` as initial branch; ensure `main` exists.
        helpers.git(self.root, "branch", "-f", "main", self.base)
        payload = json.dumps(
            [
                {"id": "C1", "path": "a.txt", "line": 3, "body": "inline ok"},
                {"id": "C2", "path": "renamed.txt", "body": "file rename ok"},
                {"id": "C3", "path": "gone.txt", "body": "deleted file ok"},
                {"id": "C4", "body": "mr level ok"},
            ]
        )
        with mock.patch.object(gc, "glab_json", side_effect=AssertionError("no network")):
            code, out = run_cli(["verify", "--head", self.head], payload)
        self.assertEqual(code, 0)
        report = json.loads(out)
        self.assertTrue(report["ok"])
        self.assertEqual(report["base"], "main")
        by_id = {r["id"]: r for r in report["results"]}
        self.assertEqual(by_id["C1"]["kind"], "inline")
        self.assertEqual(by_id["C1"]["status"], "ok")
        self.assertEqual(by_id["C2"]["kind"], "file")
        self.assertEqual(by_id["C2"]["old_path"], "old.txt")
        self.assertEqual(by_id["C3"]["status"], "ok")
        self.assertEqual(by_id["C4"]["kind"], "mr")

    def test_verify_explicit_base_returns_nonzero_on_out_of_diff_or_missing(self):
        payload = json.dumps(
            [
                {"id": "C1", "path": "a.txt", "line": 12, "body": "outside hunk"},
                {"id": "C2", "path": "nope.txt", "line": 1, "body": "missing file"},
            ]
        )
        code, out = run_cli(["verify", "--base", self.base], payload)
        self.assertEqual(code, 1)
        report = json.loads(out)
        self.assertFalse(report["ok"])
        self.assertEqual(report["results"][0]["status"], "out-of-diff")
        self.assertEqual(report["results"][1]["status"], "out-of-diff")

    def test_verify_refuses_when_head_moved(self):
        payload = json.dumps([{"id": "C1", "body": "hi"}])
        with self.assertRaises(_common.ScriptError) as ctx:
            run_cli(["verify", "--base", self.base, "--head", "0" * 40], payload)
        self.assertIn("HEAD moved", str(ctx.exception))


class PostTests(unittest.TestCase, helpers.RepoCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.prepare_repo(Path(self.tmp.name))
        helpers.git(self.root, "remote", "add", "origin", "git@gitlab.example.com:team/api.git")
        self.refs_file = self.files / "refs.json"
        self.refs_file.write_text(json.dumps(DIFF_REFS), encoding="utf-8")

    def tearDown(self):
        self.cleanup_repo()
        self.tmp.cleanup()

    def test_post_rejects_non_gitlab_hosts(self):
        for url in (
            "git@github.com:org/repo.git",
            "https://bitbucket.org/org/repo.git",
            "https://gitea.example.com/org/repo.git",
            "https://dev.azure.com/org/proj/_git/repo",
        ):
            helpers.git(self.root, "remote", "set-url", "origin", url)
            with self.assertRaises(_common.ScriptError) as ctx:
                run_cli(
                    ["post", "--dry-run", "--iid", "42", "--base", self.base, "--diff-refs", str(self.refs_file)],
                    json.dumps([{"id": "C1", "body": "hi"}]),
                )
            self.assertIn("GitLab-only", str(ctx.exception))

    def test_post_dry_run_makes_zero_network_calls_and_builds_exact_payloads(self):
        comments = json.dumps(
            [
                {"id": "C1", "path": "a.txt", "line": 3, "body": "Inline issue"},
                {"id": "C2", "path": "renamed.txt", "body": "Renamed file note"},
                {"id": "C3", "body": "MR-level question"},
            ]
        )
        with mock.patch.object(gc, "glab_json", side_effect=AssertionError("no network")):
            code, out = run_cli(
                [
                    "post",
                    "--dry-run",
                    "--iid",
                    "42",
                    "--base",
                    self.base,
                    "--head",
                    self.head,
                    "--diff-refs",
                    str(self.refs_file),
                ],
                comments,
            )
        self.assertEqual(code, 0)
        self.assertIn("Dry run only. Nothing was sent.", out)
        json_blob = out.split("Payloads:\n\n", 1)[1].split("\n\nDry run only.", 1)[0]
        entries = json.loads(json_blob)
        self.assertEqual(len(entries), 3)

        self.assertEqual(entries[0]["endpoint"], "projects/team%2Fapi/merge_requests/42/discussions")
        self.assertEqual(set(entries[0]["payload"]), {"body", "position"})
        self.assertEqual(entries[0]["payload"]["position"]["position_type"], "text")
        self.assertEqual(entries[0]["payload"]["position"]["new_line"], 3)

        self.assertEqual(entries[1]["endpoint"], "projects/team%2Fapi/merge_requests/42/discussions")
        self.assertEqual(entries[1]["payload"]["position"]["position_type"], "file")
        self.assertEqual(entries[1]["payload"]["position"]["old_path"], "old.txt")
        self.assertEqual(entries[1]["payload"]["position"]["new_path"], "renamed.txt")

        self.assertEqual(entries[2]["endpoint"], "projects/team%2Fapi/merge_requests/42/notes")
        self.assertEqual(entries[2]["payload"], {"body": "MR-level question"})

    def test_post_aborts_before_first_write_if_head_moved_or_anchor_fails(self):
        with (
            mock.patch.object(gc, "glab_available", return_value=True),
            mock.patch.object(gc, "is_gitlab_host", return_value=True),
            mock.patch.object(gc, "glab_json") as mocked_glab,
        ):
            with self.assertRaises(_common.ScriptError):
                run_cli(
                    ["post", "--iid", "42", "--base", self.base, "--head", "0" * 40],
                    json.dumps([{"id": "C1", "path": "a.txt", "line": 3, "body": "x"}]),
                )
            mocked_glab.assert_not_called()

            mocked_glab.return_value = {
                "web_url": "https://gitlab.example.com/team/api/-/merge_requests/42",
                "target_branch": self.base,
                "diff_refs": DIFF_REFS,
            }
            with self.assertRaises(_common.ScriptError) as ctx:
                run_cli(
                    ["post", "--iid", "42", "--base", self.base, "--head", self.head],
                    json.dumps([{"id": "C1", "path": "a.txt", "line": 12, "body": "bad line"}]),
                )
            self.assertIn("out-of-diff", str(ctx.exception))
            self.assertEqual([call.args[1] for call in mocked_glab.call_args_list], ["GET"])

    def test_post_skips_live_duplicates_and_supports_one_filter(self):
        live_discussions = [
            {
                "id": "d10",
                "notes": [
                    {
                        "id": 900,
                        "system": False,
                        "body": "Blocking: Inline issue on line three!",
                        "position": {"new_path": "a.txt", "new_line": 3},
                    }
                ],
            }
        ]
        calls = []

        def fake_glab(host, method, endpoint, payload=None):
            calls.append((method, endpoint, payload))
            if method == "GET" and endpoint.endswith("/42"):
                return {
                    "web_url": "https://gitlab.example.com/team/api/-/merge_requests/42",
                    "target_branch": self.base,
                    "diff_refs": DIFF_REFS,
                }
            if method == "GET" and "discussions" in endpoint:
                return live_discussions
            return {"id": "d11", "notes": [{"id": 901}]}

        comments = json.dumps(
            [
                {"id": "C1", "path": "a.txt", "line": 3, "body": "Blocking: Inline issue on line three"},
                {"id": "C2", "body": "Fresh MR question"},
            ]
        )
        with (
            mock.patch.object(gc, "glab_available", return_value=True),
            mock.patch.object(gc, "is_gitlab_host", return_value=True),
            mock.patch.object(gc, "glab_json", side_effect=fake_glab),
        ):
            code, out = run_cli(
                ["post", "--iid", "42", "--base", self.base, "--head", self.head],
                comments,
            )
            self.assertEqual(code, 0)
            self.assertIn("C1  skipped-duplicate", out)
            self.assertIn("C2  posted  https://gitlab.example.com/team/api/-/merge_requests/42#note_901", out)
            post_calls = [c for c in calls if c[0] == "POST"]
            self.assertEqual(len(post_calls), 1)
            self.assertTrue(post_calls[0][1].endswith("/notes"))

            calls.clear()
            code_one, out_one = run_cli(
                ["post", "--iid", "42", "--base", self.base, "--head", self.head, "--one", "C2"],
                comments,
            )
            self.assertEqual(code_one, 0)
            self.assertNotIn("C1", out_one)
            self.assertIn("C2  posted", out_one)

    def test_glab_json_treats_204_empty_post_as_success_without_retry(self):
        proc = mock.Mock(returncode=0, stdout="", stderr="")
        with mock.patch.object(_common, "run", return_value=proc) as mocked_run:
            result = _common.glab_json("gitlab.example.com", "POST", "projects/1/merge_requests/2/notes", {"body": "hi"})
        self.assertEqual(result, {})
        self.assertEqual(mocked_run.call_count, 1)


if __name__ == "__main__":
    unittest.main()
