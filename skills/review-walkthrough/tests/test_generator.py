import copy
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent.parent / "scripts"
sys.path.insert(0, str(SCRIPTS_DIR))

from walkthrough_generator import (
    CompileError,
    CompileResult,
    compile_walkthrough,
    fix_rtl_arrows,
    render_html,
    render_markdown,
    resolve_paths_against_diff,
)
from walkthrough_schema import ValidationError


def make_sample_en():
    return {
        "schemaVersion": 3,
        "lang": "en",
        "meta": {
            "title": "Token Refresh Flow",
            "branch": "feat/token-refresh",
            "base": "main",
            "headSha": "a1b2c3d",
            "stats": {"files": 3, "added": 50, "removed": 10},
            "markdownPath": "/path/to/walkthrough.md",
        },
        "repo": {
            "root": "/Users/developer/project",
            "defaultEditor": "vscode",
        },
        "overview": {
            "title": "Deduplicated token refresh & session eviction",
            "summary": [
                "Updates token expiration handling across API clients.",
                "Ensures expired tokens trigger a clean single-flight refresh.",
            ],
            "affects": "User authentication and session lifecycle",
            "split": {
                "recommendation": "Separate Dockerfile updates if deploying independently.",
                "boundaries": ["Token refresh lock", "Container build"],
            },
            "skim": ["README.md", "package-lock.json"],
        },
        "slices": [
            {
                "id": "token-refresh",
                "title": "Deduplicate concurrent token refresh",
                "summary": [
                    "Coordinates parallel 401 responses behind a single refresh promise."
                ],
                "files": [
                    {
                        "role": "Token Service",
                        "path": "src/auth/token.ts",
                        "startLine": 1,
                        "endLine": 80,
                        "status": "modified",
                        "summary": "Core token parsing and validation routines.",
                    },
                    {
                        "role": "Container Config",
                        "path": "Dockerfile",
                        "startLine": 1,
                        "status": "added",
                        "summary": "Build environment updates.",
                    },
                ],
                "headsUp": [
                    {
                        "title": "Parallel refresh race window",
                        "body": "Multiple concurrent API calls can trigger parallel refresh requests before lock is acquired.",
                        "refs": [
                            {"path": "src/auth/token.ts", "startLine": 42, "endLine": 50}
                        ],
                        "lookFor": "Check if an in-flight refresh promise is deduplicated.",
                    }
                ],
                "qa": [
                    "Test token expiry with expired JWT.",
                    "Verify simultaneous API calls share a single refresh promise.",
                ],
            },
            {
                "id": "session-eviction",
                "title": "Evict stale credentials on failure",
                "summary": ["Clears cached tokens when refresh fails with 401."],
                "files": [
                    {
                        "role": "Eviction Handler",
                        "path": "src/auth/token.ts",
                        "startLine": 90,
                        "endLine": 120,
                        "summary": "Clears storage and resets client state.",
                    }
                ],
                "headsUp": [],
                "qa": [],
            },
        ],
        "crossCutting": {
            "title": "Cross-Cutting Notes",
            "headsUp": [
                {
                    "title": "Session cleanup ordering",
                    "body": "Queued callers must reject cleanly when eviction runs.",
                    "refs": [],
                    "lookFor": "Confirm no caller hangs forever.",
                }
            ],
            "qa": ["Expire refresh token mid-flight and confirm redirect to login."],
        },
    }


def make_sample_fa():
    return {
        "schemaVersion": 3,
        "lang": "fa",
        "meta": {
            "title": "مدیریت توکن احراز هویت",
            "branch": "feat/token-refresh",
            "base": "main",
            "headSha": "a1b2c3d",
            "stats": {"files": 2, "added": 50, "removed": 10},
        },
        "repo": {
            "root": "/Users/developer/project",
            "defaultEditor": "vscode",
        },
        "overview": {
            "title": "به‌روزرسانی منطق تازه‌سازی توکن",
            "summary": ["این تغییر منطق تازه‌سازی توکن را یکپارچه می‌کند."],
            "affects": "ماژول احراز هویت و مدیریت نشست‌ها",
            "skim": ["README.md"],
        },
        "slices": [
            {
                "id": "token-refresh",
                "title": "همگام‌سازی تازه‌سازی توکن",
                "summary": ["درخواست‌های همزمان به یک پرامیس مشترک وصل می‌شوند."],
                "files": [
                    {
                        "role": "سرویس توکن",
                        "path": "src/auth/token.ts",
                        "startLine": 1,
                        "endLine": 80,
                        "summary": "توابع اعتبارسنجی و پارس توکن.",
                    }
                ],
                "headsUp": [
                    {
                        "title": "همزمانی در تازه‌سازی توکن",
                        "body": "چندین فراخوانی همزمان ممکن است درخواست‌های موازی تازه‌سازی ارسال کنند.",
                        "refs": [
                            {"path": "src/auth/token.ts", "startLine": 42, "endLine": 50}
                        ],
                    }
                ],
                "qa": [
                    "تست انقضای توکن با JWT منقضی.",
                    "بررسی اشتراک پرامیس تازه‌سازی در فراخوانی‌های همزمان.",
                ],
            }
        ],
    }


class TestWalkthroughGenerator(unittest.TestCase):
    def setUp(self):
        self.sample_data_en = make_sample_en()
        self.sample_data_fa = make_sample_fa()

    def test_render_markdown_english(self):
        md = render_markdown(self.sample_data_en)
        self.assertIn("# Review Walkthrough: Token Refresh Flow", md)
        self.assertIn(
            "**Branch:** `feat/token-refresh` → `main` • **3 files (+50 / -10)**",
            md,
        )
        self.assertIn("**Affects:** User authentication and session lifecycle", md)
        self.assertIn("### Split Recommendation", md)
        self.assertIn("### Overview", md)
        self.assertIn("<details>", md)
        self.assertIn("Skim (2 files)", md)
        self.assertIn("## 1. Deduplicate concurrent token refresh", md)
        self.assertIn("### Heads Up", md)
        self.assertIn("### Core Files", md)
        self.assertIn(
            "- [ ] **Token Service** ([src/auth/token.ts:1-80](#)): Core token parsing and validation routines.",
            md,
        )
        # Verify Heads Up renders before Core Files and Core Files before What to Test
        s1_pos = md.index("## 1. Deduplicate concurrent token refresh")
        s1_hu = md.index("### Heads Up", s1_pos)
        s1_cf = md.index("### Core Files", s1_pos)
        s1_qa = md.index("### What to Test", s1_pos)
        self.assertLess(s1_hu, s1_cf)
        self.assertLess(s1_cf, s1_qa)
        self.assertIn(
            "- **Parallel refresh race window** ([src/auth/token.ts:42-50](#)): Multiple concurrent API calls can trigger parallel refresh requests before lock is acquired.",
            md,
        )
        self.assertIn("  - *Check: Check if an in-flight refresh promise is deduplicated.*", md)
        self.assertIn("### What to Test", md)
        self.assertIn("- [ ] Test token expiry with expired JWT.", md)

        # Slice 2 has 0 headsUp and 0 qa: verify no empty subheadings after Slice 2
        slice2_pos = md.index("## 2. Evict stale credentials on failure")
        cc_pos = md.index("## Cross-Cutting Notes")
        slice2_block = md[slice2_pos:cc_pos]
        self.assertIn("### Core Files", slice2_block)
        self.assertNotIn("### Heads Up", slice2_block)
        self.assertNotIn("### What to Test", slice2_block)

        # Cross-Cutting zero-refs headsUp renders cleanly without empty parens
        cc_block = md[cc_pos:]
        self.assertIn(
            "- **Session cleanup ordering**: Queued callers must reject cleanly when eviction runs.",
            cc_block,
        )
        self.assertIn(
            "- [ ] Expire refresh token mid-flight and confirm redirect to login.",
            cc_block,
        )

    def test_render_markdown_omits_empty_optional_sections(self):
        minimal = {
            "schemaVersion": 3,
            "lang": "en",
            "meta": {
                "title": "Rename Helper",
                "branch": "refactor/helper",
                "base": "main",
                "headSha": "abc1234",
                "stats": {"files": 1, "added": 2, "removed": 2},
            },
            "overview": {
                "title": "Single helper rename",
                "affects": "String utilities",
            },
            "slices": [
                {
                    "id": "rename-helper",
                    "title": "Rename formatSlug",
                    "summary": ["Renames formatSlug to normalizeSlug."],
                    "files": [
                        {
                            "role": "Helper",
                            "path": "src/slug.ts",
                            "startLine": 5,
                            "summary": "Updates function name.",
                        }
                    ],
                }
            ],
        }
        md = render_markdown(minimal)
        self.assertIn("## 1. Rename formatSlug", md)
        self.assertNotIn("### Overview", md)
        self.assertNotIn("### Split Recommendation", md)
        self.assertNotIn("<details>", md)
        self.assertNotIn("### Heads Up", md)
        self.assertNotIn("### What to Test", md)
        self.assertNotIn("Cross-Cutting", md)

    def test_render_markdown_persian(self):
        md = render_markdown(self.sample_data_fa)
        self.assertIn("# راهنمای بررسی: مدیریت توکن احراز هویت", md)
        self.assertIn("**برنچ:** `feat/token-refresh` ← `main` • **۲ فایل (+50 / -10)**", md)
        self.assertIn("**بخش‌های تحت‌تأثیر:** ماژول احراز هویت و مدیریت نشست‌ها", md)
        self.assertIn("### خلاصه تغییرات", md)
        self.assertIn("بررسی گذرا (۱ فایل)", md)
        self.assertIn("## 1. همگام‌سازی تازه‌سازی توکن", md)
        self.assertIn("### نکات حساس و ریسک‌ها", md)
        self.assertIn("### فایل‌های اصلی", md)
        self.assertIn("### مواردی که باید تست شوند", md)
        self.assertIn("- [ ] تست انقضای توکن با JWT منقضی.", md)

    def test_render_markdown_branch_arrow_direction_by_lang(self):
        for rtl_lang in ("fa", "fa-IR", "ar", "he", "ur", "ps", "ku"):
            data = copy.deepcopy(self.sample_data_en)
            data["lang"] = rtl_lang
            md = render_markdown(data)
            self.assertIn("`feat/token-refresh` ← `main`", md, f"Expected ← for {rtl_lang}")
            self.assertNotIn("`feat/token-refresh` → `main`", md)

        for ltr_lang in ("en", "en-US", "de", "es"):
            data = copy.deepcopy(self.sample_data_en)
            data["lang"] = ltr_lang
            md = render_markdown(data)
            self.assertIn("`feat/token-refresh` → `main`", md, f"Expected → for {ltr_lang}")
            self.assertNotIn("`feat/token-refresh` ← `main`", md)

    def test_render_html_inlines_json(self):
        fake_template = (
            '<!doctype html><html><head>'
            '<script type="application/json" id="walkthrough-data">{}</script>'
            '</head><body><div id="app"></div></body></html>'
        )
        html = render_html(self.sample_data_en, fake_template)
        self.assertIn('<script type="application/json" id="walkthrough-data">', html)
        self.assertIn('"schemaVersion":3', html)
        self.assertIn('"Token Refresh Flow"', html)
        self.assertNotIn("</script><script>", html)

    def test_resolve_paths_against_diff_v3(self):
        diff_files = [
            "src/auth/token.ts",
            "src/api/client.ts",
            "docs/README.md",
            "src/a/dup.ts",
            "src/b/dup.ts",
        ]
        data = copy.deepcopy(self.sample_data_en)
        data["overview"]["skim"] = ["README.md", "dup.ts"]
        data["slices"][0]["files"][0]["path"] = "token.ts"
        data["slices"][0]["headsUp"][0]["refs"] = [{"path": "client.ts", "startLine": 12}]
        data["crossCutting"]["headsUp"][0]["refs"] = [{"path": "token.ts", "startLine": 95}]

        resolved = resolve_paths_against_diff(data, diff_files)
        self.assertEqual(resolved["overview"]["skim"], ["docs/README.md", "dup.ts"])
        self.assertEqual(resolved["slices"][0]["files"][0]["path"], "src/auth/token.ts")
        self.assertEqual(
            resolved["slices"][0]["headsUp"][0]["refs"][0]["path"],
            "src/api/client.ts",
        )
        self.assertEqual(
            resolved["crossCutting"]["headsUp"][0]["refs"][0]["path"],
            "src/auth/token.ts",
        )

    def test_cli_end_to_end(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            json_path = Path(tmpdir) / "walkthrough.json"
            json_path.write_text(json.dumps(self.sample_data_en), encoding="utf-8")

            cli_script = SCRIPTS_DIR / "build-walkthrough.py"
            res = subprocess.run(
                [sys.executable, str(cli_script), str(json_path), "--out-dir", tmpdir],
                capture_output=True,
                text=True,
            )
            self.assertEqual(res.returncode, 0, f"CLI failed: {res.stderr}")
            self.assertIn("2 slices", res.stdout)
            self.assertIn("2 heads-up", res.stdout)
            self.assertIn("3 files", res.stdout)
            self.assertIn("3 qa", res.stdout)

            md_file = Path(tmpdir) / "walkthrough.md"
            html_file = Path(tmpdir) / "walkthrough.html"

            self.assertTrue(md_file.exists(), "Markdown file was not created")
            self.assertTrue(html_file.exists(), "HTML file was not created")
            self.assertIn("Token Refresh Flow", md_file.read_text(encoding="utf-8"))
            self.assertIn("walkthrough-data", html_file.read_text(encoding="utf-8"))

    def test_cli_rejects_invalid_v2_and_writes_nothing(self):
        bad_v2 = {
            "schemaVersion": 2,
            "lang": "en",
            "meta": {
                "title": "Legacy v2",
                "branch": "feat/x",
                "base": "main",
                "headSha": "abc1234",
                "stats": {"files": 1, "added": 1, "removed": 0},
            },
            "steps": [],
        }

        with tempfile.TemporaryDirectory() as tmpdir:
            json_path = Path(tmpdir) / "walkthrough.json"
            json_path.write_text(json.dumps(bad_v2), encoding="utf-8")

            cli_script = SCRIPTS_DIR / "build-walkthrough.py"
            res = subprocess.run(
                [sys.executable, str(cli_script), str(json_path), "--out-dir", tmpdir],
                capture_output=True,
                text=True,
            )

            self.assertNotEqual(res.returncode, 0)
            self.assertIn("schemaVersion", res.stderr)
            self.assertIn(str(json_path.resolve()), res.stderr)
            self.assertFalse((Path(tmpdir) / "walkthrough.md").exists())
            self.assertFalse((Path(tmpdir) / "walkthrough.html").exists())

    def test_shim_delegates_to_build_walkthrough(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            json_path = Path(tmpdir) / "walkthrough.json"
            json_path.write_text(json.dumps(self.sample_data_en), encoding="utf-8")

            shim_script = SCRIPTS_DIR / "build-html.py"
            out_html = Path(tmpdir) / "out.html"
            res = subprocess.run(
                [sys.executable, str(shim_script), str(json_path), "--out", str(out_html)],
                capture_output=True,
                text=True,
            )
            self.assertEqual(res.returncode, 0, f"Shim failed: {res.stderr}")
            self.assertTrue(out_html.exists(), "Shim did not produce HTML output")

    def test_fix_rtl_arrows_helper(self):
        self.assertEqual(
            fix_rtl_arrows("ترتیب بررسی: بخش اول → بخش دوم -> بخش سوم ➔ بخش چهارم", is_rtl=True),
            "ترتیب بررسی: بخش اول ← بخش دوم ← بخش سوم ← بخش چهارم",
        )
        self.assertEqual(
            fix_rtl_arrows("بررسی تابع `a -> b` و مدل داده → کنترلر", is_rtl=True),
            "بررسی تابع `a -> b` و مدل داده ← کنترلر",
        )
        self.assertEqual(
            fix_rtl_arrows("Read in order: A → B -> C", is_rtl=False),
            "Read in order: A → B -> C",
        )

    def test_render_markdown_persian_normalizes_arrows(self):
        data = copy.deepcopy(self.sample_data_fa)
        data["meta"]["title"] = "مدیریت توکن: احراز هویت → لایه نشست"
        data["slices"][0]["title"] = "مسیر درخواست → قفل همزمانی"
        data["slices"][0]["headsUp"][0]["title"] = "نکته: ریکوئست → کش"
        md = render_markdown(data)
        self.assertIn("مدیریت توکن: احراز هویت ← لایه نشست", md)
        self.assertIn("مسیر درخواست ← قفل همزمانی", md)
        self.assertIn("نکته: ریکوئست ← کش", md)

    def test_compile_walkthrough_in_memory(self):
        result = compile_walkthrough(self.sample_data_en, write_files=False)
        self.assertIsInstance(result, CompileResult)
        self.assertIn("# Review Walkthrough: Token Refresh Flow", result.markdown)
        self.assertIn('<script type="application/json" id="walkthrough-data">', result.html)
        self.assertIn('"Token Refresh Flow"', result.html)
        self.assertEqual(result.stats["slices"], 2)
        self.assertEqual(result.stats["heads_up"], 2)
        self.assertEqual(result.stats["files"], 3)
        self.assertEqual(result.stats["qa_items"], 3)
        self.assertGreaterEqual(result.elapsed_ms, 0.0)
        self.assertIsNone(result.md_path)
        self.assertIsNone(result.html_path)

    def test_compile_walkthrough_writes_files(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            json_path = Path(tmpdir) / "walkthrough.json"
            json_path.write_text(json.dumps(self.sample_data_en), encoding="utf-8")

            result = compile_walkthrough(json_path, out_dir=tmpdir)
            self.assertIsNotNone(result.md_path)
            self.assertIsNotNone(result.html_path)
            self.assertTrue(result.md_path.exists())
            self.assertTrue(result.html_path.exists())
            self.assertIn("Token Refresh Flow", result.md_path.read_text(encoding="utf-8"))
            self.assertIn("walkthrough-data", result.html_path.read_text(encoding="utf-8"))

    def test_compile_walkthrough_with_diff_files(self):
        spec = copy.deepcopy(self.sample_data_en)
        spec["slices"][0]["headsUp"][0]["refs"] = [{"path": "token.ts", "startLine": 42}]
        diff_files = ["src/auth/token.ts", "README.md"]
        result = compile_walkthrough(spec, diff_files=diff_files, write_files=False)
        self.assertEqual(
            result.data["slices"][0]["headsUp"][0]["refs"][0]["path"],
            "src/auth/token.ts",
        )

    def test_compile_walkthrough_raises_on_invalid_schema(self):
        with self.assertRaises(ValidationError):
            compile_walkthrough({"schemaVersion": 3, "meta": {}}, write_files=False)

    def test_compile_walkthrough_raises_on_missing_file(self):
        with self.assertRaises(CompileError):
            compile_walkthrough("/non/existent/path/walkthrough.json", write_files=False)

    def _extract_html_payload(self, html: str) -> dict:
        import re

        m = re.search(
            r'<script\s+type="application/json"\s+id="walkthrough-data">(.*?)</script>',
            html,
            re.DOTALL,
        )
        self.assertIsNotNone(m, "Expected #walkthrough-data script block in HTML")
        return json.loads(m.group(1))

    def test_compile_walkthrough_extracts_git_diff_only_into_html(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            repo = Path(tmpdir) / "repo"
            repo.mkdir()

            def run_git(*args):
                res = subprocess.run(
                    ["git", "-C", str(repo), *args],
                    capture_output=True,
                    text=True,
                )
                self.assertEqual(res.returncode, 0, f"git {' '.join(args)} failed: {res.stderr}")
                return res.stdout

            run_git("init", "-b", "main")
            run_git("config", "user.email", "test@example.com")
            run_git("config", "user.name", "Test User")

            (repo / "src").mkdir()
            (repo / "src" / "app.ts").write_text(
                "const a = 1;\nconst b = 2;\nreturn a + b;\n", encoding="utf-8"
            )
            (repo / "src" / "old_name.ts").write_text(
                "export function greet() {\n  return 'hi';\n}\n", encoding="utf-8"
            )
            (repo / "src" / "obsolete.ts").write_text(
                "export const dead = true;\n", encoding="utf-8"
            )
            (repo / "logo.bin").write_bytes(b"\x89PNG\r\n\x1a\n\x00\x00\x00\x01")
            (repo / "package-lock.json").write_text('{"lock": 1}\n', encoding="utf-8")
            run_git("add", ".")
            run_git("commit", "-m", "base")

            run_git("checkout", "-b", "feat/diff-test")
            (repo / "src" / "app.ts").write_text(
                "const a = 1;\nconst b = 3;\nreturn a + b;\n", encoding="utf-8"
            )
            (repo / "src" / "added.ts").write_text(
                "export const added = 42;\n", encoding="utf-8"
            )
            run_git("mv", "src/old_name.ts", "src/new_name.ts")
            (repo / "src" / "new_name.ts").write_text(
                "export function greet(name: string) {\n  return 'hi ' + name;\n}\n",
                encoding="utf-8",
            )
            run_git("rm", "src/obsolete.ts")
            (repo / "logo.bin").write_bytes(b"\x89PNG\r\n\x1a\n\x00\x00\x00\x02")
            (repo / "package-lock.json").write_text('{"lock": 2}\n', encoding="utf-8")
            run_git("add", ".")
            run_git("commit", "-m", "feature changes")

            spec = {
                "schemaVersion": 3,
                "lang": "en",
                "meta": {
                    "title": "Inline Diff Extraction",
                    "branch": "feat/diff-test",
                    "base": "main",
                    "headSha": "HEAD",
                    "stats": {"files": 6, "added": 10, "removed": 5},
                },
                "repo": {"root": str(repo), "defaultEditor": "vscode"},
                "overview": {
                    "title": "Extracts diffs cleanly",
                    "affects": "Core module",
                    "skim": ["package-lock.json"],
                },
                "slices": [
                    {
                        "id": "core-changes",
                        "title": "Core changes",
                        "summary": ["Updates app, renames helper, adds and removes files."],
                        "files": [
                            {
                                "role": "App",
                                "path": "src/app.ts",
                                "startLine": 1,
                                "endLine": 3,
                                "status": "modified",
                                "summary": "Updates b value.",
                            },
                            {
                                "role": "Added",
                                "path": "src/added.ts",
                                "startLine": 1,
                                "status": "added",
                                "summary": "Adds constant.",
                            },
                            {
                                "role": "Renamed",
                                "path": "src/new_name.ts",
                                "startLine": 1,
                                "endLine": 3,
                                "status": "modified",
                                "summary": "Renames and adds parameter.",
                            },
                            {
                                "role": "Deleted",
                                "path": "src/obsolete.ts",
                                "startLine": 1,
                                "status": "deleted",
                                "summary": "Removes dead export.",
                            },
                            {
                                "role": "Logo",
                                "path": "logo.bin",
                                "startLine": 1,
                                "status": "modified",
                                "summary": "Updates binary asset.",
                            },
                        ],
                        "headsUp": [
                            {
                                "title": "Check app math",
                                "body": "Verify updated constant.",
                                "refs": [{"path": "src/app.ts", "startLine": 2}],
                            }
                        ],
                    }
                ],
            }

            json_path = repo / "walkthrough.json"
            original_json = json.dumps(spec)
            json_path.write_text(original_json, encoding="utf-8")

            result = compile_walkthrough(json_path, out_dir=repo)

            # JSON on disk, CompileResult.data, and Markdown remain diff-free
            self.assertEqual(json_path.read_text(encoding="utf-8"), original_json)
            self.assertNotIn("diffs", result.data)
            self.assertNotIn("@@ -1,3 +1,3 @@", result.markdown)
            self.assertNotIn("const b = 3;", result.markdown)

            # HTML payload carries deduplicated diffs and skips Skim List
            html_payload = self._extract_html_payload(result.html)
            diffs = html_payload.get("diffs")
            self.assertIsInstance(diffs, dict)
            self.assertNotIn("package-lock.json", diffs)

            self.assertIn("src/app.ts", diffs)
            app_diff = diffs["src/app.ts"]
            self.assertEqual(app_diff["status"], "modified")
            self.assertFalse(app_diff.get("truncated", False))
            self.assertTrue(len(app_diff["hunks"]) >= 1)
            app_lines = app_diff["hunks"][0]["lines"]
            self.assertIn({"t": "-", "c": "const b = 2;"}, app_lines)
            self.assertIn({"t": "+", "c": "const b = 3;"}, app_lines)

            self.assertIn("src/added.ts", diffs)
            self.assertEqual(diffs["src/added.ts"]["status"], "added")
            self.assertIn(
                {"t": "+", "c": "export const added = 42;"},
                diffs["src/added.ts"]["hunks"][0]["lines"],
            )

            self.assertIn("src/new_name.ts", diffs)
            self.assertTrue(len(diffs["src/new_name.ts"]["hunks"]) >= 1)

            self.assertIn("src/obsolete.ts", diffs)
            self.assertEqual(diffs["src/obsolete.ts"]["status"], "deleted")
            self.assertIn(
                {"t": "-", "c": "export const dead = true;"},
                diffs["src/obsolete.ts"]["hunks"][0]["lines"],
            )

            self.assertIn("logo.bin", diffs)
            self.assertTrue(diffs["logo.bin"].get("binary"))
            self.assertEqual(diffs["logo.bin"]["hunks"], [])

    def test_compile_walkthrough_enforces_per_file_and_total_diff_caps(self):
        spec = copy.deepcopy(self.sample_data_en)
        spec["slices"] = [
            {
                "id": "caps-slice",
                "title": "Caps test",
                "summary": ["Tests diff caps."],
                "files": [
                    {"role": "Many lines", "path": "src/many_lines.ts", "startLine": 1, "summary": "Over 400 lines."},
                    {"role": "Big bytes", "path": "src/big_bytes.ts", "startLine": 1, "summary": "Over 32 KB."},
                    {"role": "Chunk 1", "path": "src/c1.ts", "startLine": 1, "summary": "Chunk 1."},
                    {"role": "Chunk 2", "path": "src/c2.ts", "startLine": 1, "summary": "Chunk 2."},
                ],
            }
        ]
        # Add enough 28 KB files to exceed 300 KB total
        for i in range(3, 15):
            spec["slices"][0]["files"].append(
                {"role": f"Chunk {i}", "path": f"src/c{i}.ts", "startLine": 1, "summary": f"Chunk {i}."}
            )

        overrides = {
            "README.md": {
                "status": "modified",
                "hunks": [{"oldStart": 1, "oldCount": 1, "newStart": 1, "newCount": 1, "header": "@@ -1 +1 @@", "lines": [{"t": "+", "c": "skim"}]}],
            },
            "src/many_lines.ts": {
                "status": "modified",
                "hunks": [
                    {
                        "oldStart": 1,
                        "oldCount": 0,
                        "newStart": 1,
                        "newCount": 405,
                        "header": "@@ -1,0 +1,405 @@",
                        "lines": [{"t": "+", "c": f"line {n}"} for n in range(405)],
                    }
                ],
            },
            "src/big_bytes.ts": {
                "status": "modified",
                "hunks": [
                    {
                        "oldStart": 1,
                        "oldCount": 0,
                        "newStart": 1,
                        "newCount": 2,
                        "header": "@@ -1,0 +1,2 @@",
                        "lines": [{"t": "+", "c": "x" * 34000}],
                    }
                ],
            },
        }
        for i in range(1, 15):
            overrides[f"src/c{i}.ts"] = {
                "status": "modified",
                "hunks": [
                    {
                        "oldStart": 1,
                        "oldCount": 0,
                        "newStart": 1,
                        "newCount": 10,
                        "header": "@@ -1,0 +1,10 @@",
                        "lines": [{"t": "+", "c": "y" * 2800} for _ in range(10)],
                    }
                ],
            }

        result = compile_walkthrough(spec, diffs=overrides, write_files=False)
        self.assertNotIn("diffs", result.data)
        payload = self._extract_html_payload(result.html)
        diffs = payload["diffs"]

        # Skim List file must still be excluded even with override
        self.assertNotIn("README.md", diffs)

        # Per-file line cap (> 400 lines)
        self.assertTrue(diffs["src/many_lines.ts"]["truncated"])
        self.assertEqual(diffs["src/many_lines.ts"]["hunks"], [])

        # Per-file byte cap (> 32 KB)
        self.assertTrue(diffs["src/big_bytes.ts"]["truncated"])
        self.assertEqual(diffs["src/big_bytes.ts"]["hunks"], [])

        # Total cap (<= 300 KB): earlier chunks kept, later chunks truncated
        self.assertFalse(diffs["src/c1.ts"].get("truncated", False))
        self.assertTrue(len(diffs["src/c1.ts"]["hunks"]) == 1)
        self.assertTrue(diffs["src/c14.ts"]["truncated"])
        self.assertEqual(diffs["src/c14.ts"]["hunks"], [])
        total_bytes = len(json.dumps(diffs, ensure_ascii=False, separators=(",", ":")).encode("utf-8"))
        self.assertLessEqual(total_bytes, 300 * 1024)

    def test_render_markdown_tiered_files_and_supporting_drawer(self):
        data = copy.deepcopy(self.sample_data_en)
        sl = data["slices"][0]
        sl["testSummary"] = "Covers token expiry race -> retry backoff."
        sl["files"] = [
            {
                "role": "Token Service",
                "path": "src/auth/token.ts",
                "startLine": 1,
                "endLine": 80,
                "tier": "core",
                "summary": "Core token parsing.",
            },
            {
                "role": "Token Types",
                "path": "src/auth/types.ts",
                "startLine": 4,
                "endLine": 19,
                "tier": "supporting",
                "summary": "Shared interfaces.",
            },
            {
                "role": "Token Tests",
                "path": "src/auth/token.test.ts",
                "startLine": 1,
                "endLine": 100,
                "tier": "test",
                "summary": "Unit tests for refresh.",
            },
        ]

        md = render_markdown(data)
        s1_pos = md.index("## 1. Deduplicate concurrent token refresh")
        s2_pos = md.index("## 2. Evict stale credentials on failure")
        s1_block = md[s1_pos:s2_pos]

        # Exact order: summary -> Heads Up -> Core Files -> Supporting & Tests -> What to Test
        hu_pos = s1_block.index("### Heads Up")
        cf_pos = s1_block.index("### Core Files")
        sup_pos = s1_block.index("<details>\n<summary>Supporting & Tests (2 files)</summary>")
        qa_pos = s1_block.index("### What to Test")
        self.assertLess(hu_pos, cf_pos)
        self.assertLess(cf_pos, sup_pos)
        self.assertLess(sup_pos, qa_pos)

        # Core Files has checkbox; Supporting & Tests does NOT have checkboxes
        cf_block = s1_block[cf_pos:sup_pos]
        self.assertIn("- [ ] **Token Service** ([src/auth/token.ts:1-80](#)): Core token parsing.", cf_block)
        self.assertNotIn("Token Types", cf_block)
        self.assertNotIn("Token Tests", cf_block)

        sup_block = s1_block[sup_pos:qa_pos]
        self.assertIn("Covers token expiry race -> retry backoff.", sup_block)
        self.assertIn("- **Token Types** ([src/auth/types.ts:4-19](#)): Shared interfaces.", sup_block)
        self.assertIn("- **Token Tests** ([src/auth/token.test.ts:1-100](#)): Unit tests for refresh.", sup_block)
        self.assertNotIn("- [ ]", sup_block)
        self.assertLess(
            sup_block.index("Covers token expiry race"),
            sup_block.index("Token Types"),
        )

        # Persian localization + testSummary-only drawer (no supporting/test files)
        fa_data = copy.deepcopy(self.sample_data_fa)
        fa_data["slices"][0]["testSummary"] = "بررسی انقضا -> تلاش مجدد."
        fa_md = render_markdown(fa_data)
        self.assertIn("<details>\n<summary>فایل‌های پشتیبان و تست‌ها</summary>", fa_md)
        self.assertIn("بررسی انقضا ← تلاش مجدد.", fa_md)

    def test_compile_walkthrough_extracts_diffs_for_all_file_tiers(self):
        spec = copy.deepcopy(self.sample_data_en)
        spec["slices"] = [
            {
                "id": "tiered-diffs",
                "title": "Tiered diffs",
                "summary": ["Checks diff extraction across tiers."],
                "files": [
                    {"role": "Core", "path": "src/core.ts", "startLine": 1, "tier": "core", "summary": "Core."},
                    {"role": "Sup", "path": "src/sup.ts", "startLine": 1, "tier": "supporting", "summary": "Sup."},
                    {"role": "Test", "path": "src/core.test.ts", "startLine": 1, "tier": "test", "summary": "Test."},
                ],
            }
        ]
        overrides = {
            p: {
                "status": "modified",
                "hunks": [{"oldStart": 1, "oldCount": 1, "newStart": 1, "newCount": 1, "header": "@@ -1 +1 @@", "lines": [{"t": "+", "c": p}]}],
            }
            for p in ("src/core.ts", "src/sup.ts", "src/core.test.ts")
        }
        result = compile_walkthrough(spec, diffs=overrides, write_files=False)
        payload = self._extract_html_payload(result.html)
        for p in ("src/core.ts", "src/sup.ts", "src/core.test.ts"):
            self.assertIn(p, payload["diffs"])

    def test_compile_walkthrough_computes_code_only_stats_and_raw_stats_from_git(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            repo = Path(tmpdir) / "repo"
            repo.mkdir()

            def run_git(*args):
                res = subprocess.run(
                    ["git", "-C", str(repo), *args],
                    capture_output=True,
                    text=True,
                )
                self.assertEqual(res.returncode, 0, f"git {' '.join(args)} failed: {res.stderr}")
                return res.stdout

            run_git("init", "-b", "main")
            run_git("config", "user.email", "test@example.com")
            run_git("config", "user.name", "Test User")

            (repo / "src").mkdir()
            (repo / "src" / "app.ts").write_text("const a = 1;\nconst b = 2;\n", encoding="utf-8")
            (repo / "src" / "old_skim.ts").write_text("export const x = 1;\n", encoding="utf-8")
            (repo / "package-lock.json").write_text('{"v":1}\n', encoding="utf-8")
            run_git("add", ".")
            run_git("commit", "-m", "base")

            run_git("checkout", "-b", "feat/stats")
            # Modified code file: +2 / -1
            (repo / "src" / "app.ts").write_text(
                "const a = 1;\nconst b = 20;\nconst c = 30;\n", encoding="utf-8"
            )
            # Renamed file listed in skim by old path: +1 / -0
            run_git("mv", "src/old_skim.ts", "src/new_skim.ts")
            (repo / "src" / "new_skim.ts").write_text(
                "export const x = 1;\nexport const y = 2;\n", encoding="utf-8"
            )
            # Skim lockfile: +3 / -1
            (repo / "package-lock.json").write_text(
                '{"v":2,\n"a":1,\n"b":2}\n', encoding="utf-8"
            )
            # Binary file in code (not in skim): 0 / 0, counted as 1 file
            (repo / "logo.bin").write_bytes(b"\x00\x01\x02\x03\xff\xfe")
            run_git("add", ".")
            run_git("commit", "-m", "feat")

            spec = {
                "schemaVersion": 3,
                "meta": {
                    "title": "Code-only stats",
                    "branch": "feat/stats",
                    "base": "main",
                    "headSha": "HEAD",
                    "stats": {"files": 999, "added": 999, "removed": 999},
                    "markdownPath": str(repo / "walkthrough.md"),
                },
                "lang": "en",
                "repo": {"name": "repo", "root": str(repo), "defaultEditor": "vscode"},
                "overview": {
                    "title": "Overview",
                    "summary": ["Tests code-only stats."],
                    "affects": "app",
                    "skim": [
                        "package-lock.json",
                        "src/old_skim.ts",
                    ],
                },
                "slices": [
                    {
                        "id": "s1",
                        "title": "App & Logo",
                        "summary": ["Updates app and logo."],
                        "files": [
                            {"role": "App", "path": "src/app.ts", "startLine": 1, "summary": "App."},
                            {"role": "Logo", "path": "logo.bin", "startLine": 1, "summary": "Logo."},
                        ],
                    }
                ],
            }

            result = compile_walkthrough(spec, out_dir=repo, write_files=False)
            # Raw totals across all 4 files: src/app.ts (+2/-1), src/new_skim.ts (+1/-0), package-lock.json (+3/-1), logo.bin (0/0)
            self.assertEqual(result.data["meta"]["rawStats"], {"files": 4, "added": 6, "removed": 2})
            # Code-only stats (excluding package-lock.json and renamed old_skim->new_skim): src/app.ts (+2/-1) + logo.bin (0/0)
            self.assertEqual(result.data["meta"]["stats"], {"files": 2, "added": 2, "removed": 1})
            self.assertIn("2 files (+2 / -1)", result.markdown)
            payload = self._extract_html_payload(result.html)
            self.assertEqual(payload["meta"]["stats"], {"files": 2, "added": 2, "removed": 1})
            self.assertEqual(payload["meta"]["rawStats"], {"files": 4, "added": 6, "removed": 2})
            self.assertIn("src/app.ts", payload["diffs"])
            self.assertNotIn("package-lock.json", payload["diffs"])
            self.assertNotIn("src/new_skim.ts", payload["diffs"])
            self.assertNotIn("src/old_skim.ts", payload["diffs"])

            # Empty skim -> stats == rawTotals and rawStats omitted (or equal)
            spec_no_skim = copy.deepcopy(spec)
            spec_no_skim["overview"]["skim"] = []
            res_no_skim = compile_walkthrough(spec_no_skim, out_dir=repo, write_files=False)
            self.assertEqual(res_no_skim.data["meta"]["stats"], {"files": 4, "added": 6, "removed": 2})
            self.assertNotIn("rawStats", res_no_skim.data["meta"])

            # Working-tree changes against base="HEAD" (HEAD...HEAD is empty -> fallback to HEAD)
            (repo / "src" / "app.ts").write_text(
                "const a = 1;\nconst b = 20;\nconst c = 30;\nconst d = 40;\n", encoding="utf-8"
            )
            (repo / "package-lock.json").write_text(
                '{"v":3,\n"a":1,\n"b":2}\n', encoding="utf-8"
            )
            spec_wt = copy.deepcopy(spec)
            spec_wt["meta"]["base"] = "HEAD"
            spec_wt["overview"]["skim"] = ["package-lock.json"]
            spec_wt["slices"][0]["files"] = [
                {"role": "App", "path": "src/app.ts", "startLine": 1, "summary": "App."},
            ]
            res_wt = compile_walkthrough(spec_wt, out_dir=repo, write_files=False)
            self.assertEqual(res_wt.data["meta"]["rawStats"], {"files": 2, "added": 2, "removed": 1})
            self.assertEqual(res_wt.data["meta"]["stats"], {"files": 1, "added": 1, "removed": 0})
            wt_payload = self._extract_html_payload(res_wt.html)
            self.assertIn("src/app.ts", wt_payload["diffs"])

    def test_compile_walkthrough_preserves_caller_stats_without_git_repo(self):
        spec = copy.deepcopy(self.sample_data_en)
        spec["meta"]["stats"] = {"files": 7, "added": 42, "removed": 9}
        result = compile_walkthrough(spec, write_files=False)
        self.assertEqual(result.data["meta"]["stats"], {"files": 7, "added": 42, "removed": 9})
        self.assertNotIn("rawStats", result.data["meta"])


if __name__ == "__main__":
    unittest.main()
