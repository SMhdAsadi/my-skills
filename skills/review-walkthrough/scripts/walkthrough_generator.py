"""Deterministic generator for review walkthrough deliverables.

Renders both review-walkthrough.md and review-walkthrough.html from a single
validated Schema v3 review-walkthrough.json file in milliseconds.
"""

import copy
import json
import os
import re
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Union

from walkthrough_schema import ValidationError, validate_walkthrough

HERE = Path(__file__).resolve().parent
DEFAULT_TEMPLATE_PATH = HERE.parent / "assets" / "walkthrough-template.html"

MAX_FILE_DIFF_LINES = 400
MAX_FILE_DIFF_BYTES = 32 * 1024
MAX_TOTAL_DIFF_BYTES = 300 * 1024
HUNK_HEADER_RE = re.compile(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@")


class CompileError(Exception):
    """Raised when walkthrough compilation cannot proceed."""

    pass


@dataclass
class CompileResult:
    """Outcome of compiling a review walkthrough."""

    markdown: str
    html: str
    data: Dict[str, Any]
    stats: Dict[str, Any]
    md_path: Optional[Path] = None
    html_path: Optional[Path] = None
    elapsed_ms: float = 0.0


DATA_BLOCK_RE = re.compile(
    r'(<script\s+type="application/json"\s+id="walkthrough-data">)(.*?)(</script>)',
    re.DOTALL,
)

LOCALIZED_LABELS = {
    "en": {
        "title_prefix": "Review Walkthrough:",
        "branch": "Branch:",
        "affects": "Affects:",
        "split": "Split Recommendation",
        "overview": "Overview",
        "heads_up": "Heads Up",
        "files_section": "Core Files",
        "supporting_tests": "Supporting & Tests",
        "skim": "Skim",
        "test": "What to Test",
        "files": "files",
        "file_singular": "file",
        "check": "Check:",
        "cross_cutting": "Cross-Cutting",
    },
    "fa": {
        "title_prefix": "راهنمای بررسی:",
        "branch": "برنچ:",
        "affects": "بخش‌های تحت‌تأثیر:",
        "split": "پیشنهاد تفکیک برنچ",
        "overview": "خلاصه تغییرات",
        "heads_up": "نکات حساس و ریسک‌ها",
        "files_section": "فایل‌های اصلی",
        "supporting_tests": "فایل‌های پشتیبان و تست‌ها",
        "skim": "بررسی گذرا",
        "test": "مواردی که باید تست شوند",
        "files": "فایل",
        "file_singular": "فایل",
        "check": "بررسی کنید:",
        "cross_cutting": "نکات مشترک بین بخش‌ها",
    },
    "de": {
        "title_prefix": "Review-Überblick:",
        "branch": "Branch:",
        "affects": "Betrifft:",
        "split": "Aufteilungsempfehlung",
        "overview": "Überblick",
        "heads_up": "Achtung: Risiken & Fallstricke",
        "files_section": "Kerndateien",
        "supporting_tests": "Unterstützung & Tests",
        "skim": "Überfliegen",
        "test": "Was getestet werden sollte",
        "files": "Dateien",
        "file_singular": "Datei",
        "check": "Prüfen:",
        "cross_cutting": "Übergreifend",
    },
    "es": {
        "title_prefix": "Guía de Revisión:",
        "branch": "Rama:",
        "affects": "Afecta:",
        "split": "Sugerencia de División",
        "overview": "Resumen",
        "heads_up": "Puntos Críticos y Riesgos",
        "files_section": "Archivos Principales",
        "supporting_tests": "Soporte y Pruebas",
        "skim": "Vistazo rápido",
        "test": "Qué Probar",
        "files": "archivos",
        "file_singular": "archivo",
        "check": "Verificar:",
        "cross_cutting": "Aspectos Transversales",
    },
}

PERSIAN_DIGITS_TRANS = str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹")


def to_persian_digits(n: int) -> str:
    return str(n).translate(PERSIAN_DIGITS_TRANS)


def get_labels(lang: str) -> Dict[str, str]:
    base = (lang or "en").split("-")[0].lower()
    return LOCALIZED_LABELS.get(base, LOCALIZED_LABELS["en"])


def format_ref_anchor(ref: Dict[str, Any]) -> str:
    path = ref["path"]
    start = ref["startLine"]
    end = ref.get("endLine")
    loc = f"{path}:{start}-{end}" if (end and end != start) else f"{path}:{start}"
    return f"([{loc}](#))"


def _resolve_heads_up_refs(hu_list: Any, resolve: Any) -> None:
    for hu in hu_list or []:
        if isinstance(hu, dict):
            for ref in hu.get("refs") or []:
                if isinstance(ref, dict) and isinstance(ref.get("path"), str):
                    ref["path"] = resolve(ref["path"])


def resolve_paths_against_diff(
    data: Dict[str, Any], diff_files: List[str]
) -> Dict[str, Any]:
    """Resolve bare basenames in Schema v3 data to full repo-relative paths found in diff_files."""
    if not diff_files:
        return data

    by_basename: Dict[str, List[str]] = {}
    for f in diff_files:
        f = f.strip()
        if f:
            base = f.rsplit("/", 1)[-1]
            by_basename.setdefault(base, []).append(f)

    def resolve(path: str) -> str:
        if "/" in path:
            return path
        matches = by_basename.get(path, [])
        return matches[0] if len(matches) == 1 else path

    data = json.loads(json.dumps(data))

    overview = data.get("overview")
    if isinstance(overview, dict) and isinstance(overview.get("skim"), list):
        overview["skim"] = [
            resolve(p) if isinstance(p, str) else p for p in overview["skim"]
        ]

    slices = data.get("slices")
    if isinstance(slices, list):
        for sl in slices:
            if not isinstance(sl, dict):
                continue
            for item in sl.get("files") or []:
                if isinstance(item, dict) and isinstance(item.get("path"), str):
                    item["path"] = resolve(item["path"])
            _resolve_heads_up_refs(sl.get("headsUp"), resolve)

    cc = data.get("crossCutting")
    if isinstance(cc, dict):
        _resolve_heads_up_refs(cc.get("headsUp"), resolve)

    return data


def fix_rtl_arrows(text: str, is_rtl: bool) -> str:
    """Normalize progression arrows in RTL text from rightwards to leftwards outside code spans."""
    if not is_rtl or not text:
        return text
    parts = re.split(r"(`[^`]+`)", text)
    for i in range(0, len(parts), 2):
        parts[i] = re.sub(r"[→➔➜]|->", "←", parts[i])
    return "".join(parts)


def _render_heads_up_items(
    lines: List[str], heads_up: List[Dict[str, Any]], labels: Dict[str, str], is_rtl: bool
) -> None:
    for hu in heads_up:
        refs = hu.get("refs") or []
        anchor_part = (
            " " + " ".join(format_ref_anchor(r) for r in refs) if refs else ""
        )
        h_title = fix_rtl_arrows(hu["title"], is_rtl)
        h_body = fix_rtl_arrows(hu["body"], is_rtl)
        lines.append(f"- **{h_title}**{anchor_part}: {h_body}")
        for extra_p in hu.get("extra") or []:
            lines.append(f"  - {fix_rtl_arrows(extra_p, is_rtl)}")
        if hu.get("lookFor"):
            look_for = fix_rtl_arrows(hu["lookFor"], is_rtl)
            lines.append(f"  - *{labels['check']} {look_for}*")


def _format_file_item(item: Dict[str, Any], is_rtl: bool, checkbox: bool) -> str:
    anchor = format_ref_anchor(item)
    role = fix_rtl_arrows(item["role"], is_rtl)
    summary = fix_rtl_arrows(item["summary"], is_rtl)
    prefix = "- [ ] " if checkbox else "- "
    return f"{prefix}**{role}** {anchor}: {summary}"


def _render_qa_items(
    lines: List[str], qa: List[str], labels: Dict[str, str], is_rtl: bool
) -> None:
    lines.append(f"### {labels['test']}")
    for t in qa:
        lines.append(f"- [ ] {fix_rtl_arrows(t, is_rtl)}")
    lines.append("")


def _render_heads_up_and_qa(
    lines: List[str], section: Dict[str, Any], labels: Dict[str, str], is_rtl: bool
) -> None:
    heads_up = section.get("headsUp") or []
    if heads_up:
        lines.append(f"### {labels['heads_up']}")
        _render_heads_up_items(lines, heads_up, labels, is_rtl)
        lines.append("")

    qa = section.get("qa") or []
    if qa:
        _render_qa_items(lines, qa, labels, is_rtl)


def render_markdown(data: Dict[str, Any]) -> str:
    """Deterministically render a vertical, anti-fatigue Markdown review walkthrough."""
    lang = data.get("lang", "en")
    base_lang = (lang or "en").split("-")[0].lower()
    is_fa = base_lang == "fa"
    is_rtl = base_lang in {"fa", "ar", "he", "ur", "ps", "ku", "yi", "dv"}
    labels = get_labels(lang)
    meta = data["meta"]
    stats = meta["stats"]
    overview = data["overview"]

    n_files = stats["files"]
    if is_fa:
        files_str = f"{to_persian_digits(n_files)} {labels['files']}"
    else:
        unit = labels["file_singular"] if n_files == 1 else labels["files"]
        files_str = f"{n_files} {unit}"

    lines: List[str] = []

    # Header
    branch_arrow = "←" if is_rtl else "→"
    lines.append(f"# {labels['title_prefix']} {fix_rtl_arrows(meta['title'], is_rtl)}")
    lines.append("")
    lines.append(
        f"**{labels['branch']}** `{meta['branch']}` {branch_arrow} `{meta['base']}` • "
        f"**{files_str} (+{stats['added']} / -{stats['removed']})**"
    )
    lines.append(
        f"**{labels['affects']}** {fix_rtl_arrows(overview.get('affects', ''), is_rtl)}"
    )
    lines.append("")

    # Overview optional Split Recommendation
    split = overview.get("split")
    if split:
        lines.append(f"### {labels['split']}")
        lines.append(fix_rtl_arrows(split.get("recommendation", ""), is_rtl))
        boundaries = split.get("boundaries") or []
        if boundaries:
            lines.append("")
            for b in boundaries:
                lines.append(f"- {fix_rtl_arrows(b, is_rtl)}")
        lines.append("")

    # Overview optional summary
    ov_summary = overview.get("summary") or []
    if ov_summary:
        lines.append(f"### {labels['overview']}")
        for idx_p, p in enumerate(ov_summary):
            if idx_p > 0:
                lines.append("")
            lines.append(fix_rtl_arrows(p, is_rtl))
        lines.append("")

    # Overview optional collapsed Skim List
    skim = overview.get("skim") or []
    if skim:
        skim_count = to_persian_digits(len(skim)) if is_fa else str(len(skim))
        skim_unit = labels["file_singular"] if len(skim) == 1 else labels["files"]
        lines.append("<details>")
        lines.append(f"<summary>{labels['skim']} ({skim_count} {skim_unit})</summary>")
        lines.append("")
        for s in skim:
            lines.append(f"- `{s}`")
        lines.append("")
        lines.append("</details>")
        lines.append("")

    # Numbered Vertical Slices
    for slice_num, sl in enumerate(data["slices"], 1):
        lines.append(f"## {slice_num}. {fix_rtl_arrows(sl['title'], is_rtl)}")
        lines.append("")
        for idx_p, p in enumerate(sl["summary"]):
            if idx_p > 0:
                lines.append("")
            lines.append(fix_rtl_arrows(p, is_rtl))
        lines.append("")

        heads_up = sl.get("headsUp") or []
        if heads_up:
            lines.append(f"### {labels['heads_up']}")
            _render_heads_up_items(lines, heads_up, labels, is_rtl)
            lines.append("")

        core_files = [
            it for it in sl["files"] if (it.get("tier") or "core") == "core"
        ]
        sup_files = [
            it for it in sl["files"] if it.get("tier") in ("supporting", "test")
        ]

        # Core Files checklist
        if core_files:
            lines.append(f"### {labels['files_section']}")
            for item in core_files:
                lines.append(_format_file_item(item, is_rtl, True))
            lines.append("")

        # Collapsed Supporting & Tests drawer
        test_summary = sl.get("testSummary")
        if sup_files or test_summary:
            if sup_files:
                sup_count = (
                    to_persian_digits(len(sup_files)) if is_fa else str(len(sup_files))
                )
                sup_unit = (
                    labels["file_singular"] if len(sup_files) == 1 else labels["files"]
                )
                drawer_title = (
                    f"{labels['supporting_tests']} ({sup_count} {sup_unit})"
                )
            else:
                drawer_title = labels["supporting_tests"]
            lines.append("<details>")
            lines.append(f"<summary>{drawer_title}</summary>")
            lines.append("")
            if test_summary:
                lines.append(fix_rtl_arrows(test_summary, is_rtl))
                lines.append("")
            if sup_files:
                for item in sup_files:
                    lines.append(_format_file_item(item, is_rtl, False))
                lines.append("")
            lines.append("</details>")
            lines.append("")

        qa = sl.get("qa") or []
        if qa:
            _render_qa_items(lines, qa, labels, is_rtl)

    # Optional Cross-Cutting section
    cc = data.get("crossCutting")
    if cc:
        cc_title = cc.get("title") or labels["cross_cutting"]
        lines.append(f"## {fix_rtl_arrows(cc_title, is_rtl)}")
        lines.append("")
        _render_heads_up_and_qa(lines, cc, labels, is_rtl)

    return "\n".join(lines).strip() + "\n"


def render_html(data: Dict[str, Any], template_html: str) -> str:
    """Inject JSON payload into the HTML companion template safely."""
    payload = (
        json.dumps(data, ensure_ascii=False, separators=(",", ":"))
        .replace("<", "\\u003c")
        .replace("\u2028", "\\u2028")
        .replace("\u2029", "\\u2029")
    )
    if not DATA_BLOCK_RE.search(template_html):
        raise ValueError("HTML template missing #walkthrough-data script block")

    return DATA_BLOCK_RE.sub(
        lambda m: m.group(1) + payload + m.group(3), template_html, count=1
    )


def _git_bytes(root: str, *args: str) -> tuple[int, bytes]:
    """Run git and return (returncode, stdout_bytes)."""
    try:
        cmd = ["git"]
        if root:
            cmd.extend(["-C", root])
        cmd.extend(args)
        out = subprocess.run(cmd, capture_output=True, timeout=15)
        return out.returncode, out.stdout
    except Exception:
        return 1, b""


def _git(root: str, *args: str) -> str:
    """Internal Git execution helper behind the compiler seam."""
    rc, raw = _git_bytes(root, *args)
    return raw.decode("utf-8", errors="replace").strip() if rc == 0 else ""


def _collect_diff_targets(data: Dict[str, Any]) -> tuple[List[str], set[str]]:
    """Collect deduplicated repo-relative target paths in display order, excluding Skim List."""
    skim_set = set(data.get("overview", {}).get("skim") or [])
    ordered: List[str] = []
    seen: set[str] = set()

    def add_path(p: Optional[str]) -> None:
        if isinstance(p, str) and p and p not in skim_set and p not in seen:
            seen.add(p)
            ordered.append(p)

    for sl in data.get("slices") or []:
        for item in sl.get("files") or []:
            add_path(item.get("path"))
        for hu in sl.get("headsUp") or []:
            for ref in hu.get("refs") or []:
                add_path(ref.get("path"))

    cc = data.get("crossCutting") or {}
    for hu in cc.get("headsUp") or []:
        for ref in hu.get("refs") or []:
            add_path(ref.get("path"))

    return ordered, skim_set


def _parse_name_status_z(raw: bytes) -> Dict[str, tuple[str, Optional[str]]]:
    """Parse `git diff --name-status -M -z` output into path -> (status_code, old_path)."""
    tokens = raw.split(b"\x00")
    mapping: Dict[str, tuple[str, Optional[str]]] = {}
    i = 0
    while i < len(tokens):
        status_b = tokens[i]
        if not status_b:
            i += 1
            continue
        status = status_b.decode("utf-8", errors="replace")
        if status.startswith(("R", "C")) and i + 2 < len(tokens):
            old_p = tokens[i + 1].decode("utf-8", errors="replace")
            new_p = tokens[i + 2].decode("utf-8", errors="replace")
            mapping[new_p] = (status, old_p)
            i += 3
        elif i + 1 < len(tokens):
            p = tokens[i + 1].decode("utf-8", errors="replace")
            mapping[p] = (status, None)
            i += 2
        else:
            break
    return mapping


def _strip_diff_prefix(raw_path: str, prefix: str) -> str:
    path = raw_path.split("\t", 1)[0]
    if path.startswith(prefix):
        return path[len(prefix) :]
    return path


def _parse_unified_diff(diff_text: str) -> Dict[str, Dict[str, Any]]:
    """Parse `git diff -U3 -M` output into a path-keyed structured diff map."""
    if not diff_text:
        return {}

    parsed: Dict[str, Dict[str, Any]] = {}
    blocks = re.split(r"(?m)^diff --git ", diff_text)
    for block in blocks:
        if not block.strip():
            continue
        lines = block.splitlines()
        header_line = lines[0]

        old_path: Optional[str] = None
        new_path: Optional[str] = None
        status = "modified"
        binary = False
        renamed_from: Optional[str] = None
        hunks: List[Dict[str, Any]] = []
        current_hunk: Optional[Dict[str, Any]] = None

        # Best-effort fallback from `diff --git a/... b/...`
        m_hdr = re.match(r"^a/(.+?) b/(.+)$", header_line)
        if m_hdr:
            old_path = m_hdr.group(1)
            new_path = m_hdr.group(2)

        for line in lines[1:]:
            if current_hunk is not None:
                if line.startswith("@@ "):
                    current_hunk = None
                elif line.startswith((" ", "-", "+")):
                    current_hunk["lines"].append({"t": line[0], "c": line[1:]})
                    continue
                elif line.startswith("\\ No newline at end of file"):
                    continue
                else:
                    current_hunk = None

            m_hunk = HUNK_HEADER_RE.match(line)
            if m_hunk:
                current_hunk = {
                    "oldStart": int(m_hunk.group(1)),
                    "oldCount": int(m_hunk.group(2)) if m_hunk.group(2) is not None else 1,
                    "newStart": int(m_hunk.group(3)),
                    "newCount": int(m_hunk.group(4)) if m_hunk.group(4) is not None else 1,
                    "header": line,
                    "lines": [],
                }
                hunks.append(current_hunk)
                continue

            if line.startswith("new file mode "):
                status = "added"
            elif line.startswith("deleted file mode "):
                status = "deleted"
            elif line.startswith("rename from "):
                renamed_from = line[len("rename from ") :]
                old_path = renamed_from
            elif line.startswith("rename to "):
                new_path = line[len("rename to ") :]
            elif line.startswith("--- "):
                raw_p = line[4:]
                if raw_p == "/dev/null":
                    status = "added"
                else:
                    old_path = _strip_diff_prefix(raw_p, "a/")
            elif line.startswith("+++ "):
                raw_p = line[4:]
                if raw_p == "/dev/null":
                    status = "deleted"
                else:
                    new_path = _strip_diff_prefix(raw_p, "b/")
            elif line.startswith("Binary files ") or line == "GIT binary patch":
                binary = True

        key = old_path if status == "deleted" else (new_path or old_path)
        if not key:
            continue

        entry: Dict[str, Any] = {
            "status": status,
            "hunks": [] if binary else hunks,
        }
        if binary:
            entry["binary"] = True
        else:
            entry["truncated"] = False
        if renamed_from and renamed_from != key:
            entry["renamedFrom"] = renamed_from
        parsed[key] = entry

    return parsed


def _json_byte_len(obj: Any) -> int:
    return len(json.dumps(obj, ensure_ascii=False, separators=(",", ":")).encode("utf-8"))


def _truncated_entry(
    status: str, renamed_from: Optional[str], reason: str = "too_large"
) -> Dict[str, Any]:
    entry: Dict[str, Any] = {
        "status": status,
        "truncated": True,
        "reason": reason,
        "hunks": [],
    }
    if renamed_from:
        entry["renamedFrom"] = renamed_from
    return entry


def _apply_diff_caps(
    raw_diffs: Dict[str, Any], ordered_targets: List[str], skim_set: set[str]
) -> Dict[str, Any]:
    """Filter out Skim List entries and enforce per-file and total size caps."""
    if not raw_diffs:
        return {}

    ordered_keys = [p for p in ordered_targets if p in raw_diffs and p not in skim_set]
    seen = set(ordered_keys)
    for k in sorted(raw_diffs.keys()):
        if k not in seen and k not in skim_set:
            ordered_keys.append(k)

    prepared: List[tuple[str, Dict[str, Any], int, Dict[str, Any], int]] = []
    for path in ordered_keys:
        src = raw_diffs[path]
        if not isinstance(src, dict):
            continue
        status = src.get("status", "modified")
        renamed_from = src.get("renamedFrom")
        stub = _truncated_entry(status, renamed_from)
        # `{path: val}` minus `{}` (2 bytes) + 1 byte for separating comma
        stub_cost = _json_byte_len({path: stub}) - 1

        if src.get("binary"):
            entry: Dict[str, Any] = {"status": status, "binary": True, "hunks": []}
            if renamed_from:
                entry["renamedFrom"] = renamed_from
        elif src.get("truncated"):
            entry = _truncated_entry(status, renamed_from, src.get("reason", "too_large"))
        else:
            hunks = copy.deepcopy(src.get("hunks") or [])
            total_lines = sum(len(h.get("lines") or []) for h in hunks)
            entry = {"status": status, "truncated": False, "hunks": hunks}
            if renamed_from:
                entry["renamedFrom"] = renamed_from
            if total_lines > MAX_FILE_DIFF_LINES or _json_byte_len(entry) > MAX_FILE_DIFF_BYTES:
                entry = stub

        entry_cost = _json_byte_len({path: entry}) - 1
        prepared.append((path, entry, entry_cost, stub, stub_cost))

    capped: Dict[str, Any] = {}
    used_bytes = 2  # outer `{}`
    reserved_stub_bytes = sum(item[4] for item in prepared)

    for path, entry, entry_cost, stub, stub_cost in prepared:
        reserved_stub_bytes -= stub_cost
        if not entry.get("binary") and not entry.get("truncated"):
            if used_bytes + entry_cost + reserved_stub_bytes > MAX_TOTAL_DIFF_BYTES:
                entry = stub
                entry_cost = stub_cost
        used_bytes += entry_cost
        capped[path] = entry

    return capped


def _extract_git_diffs(
    repo_root: str, base: str, ordered_targets: List[str]
) -> Dict[str, Any]:
    """Extract unified diffs from Git for ordered_targets against base."""
    if not repo_root or not base or not ordered_targets:
        return {}

    diff_range = f"{base}...HEAD"
    rc, ns_raw = _git_bytes(
        repo_root, "-c", "core.quotePath=false", "diff", "--name-status", "-M", "-z", diff_range
    )
    if rc != 0 or not ns_raw:
        diff_range = base
        rc, ns_raw = _git_bytes(
            repo_root, "-c", "core.quotePath=false", "diff", "--name-status", "-M", "-z", diff_range
        )
    if rc != 0 or not ns_raw:
        return {}

    name_status = _parse_name_status_z(ns_raw)
    pathspecs: List[str] = []
    seen_specs: set[str] = set()
    for p in ordered_targets:
        if p not in seen_specs:
            seen_specs.add(p)
            pathspecs.append(p)
        ns_entry = name_status.get(p)
        if ns_entry and ns_entry[1] and ns_entry[1] not in seen_specs:
            seen_specs.add(ns_entry[1])
            pathspecs.append(ns_entry[1])

    cmd_args = [
        "-c",
        "core.quotePath=false",
        "diff",
        "-U3",
        "-M",
        "--no-color",
        "--no-ext-diff",
        diff_range,
    ]
    if len(pathspecs) <= 200:
        cmd_args.append("--")
        cmd_args.extend(pathspecs)

    rc, diff_raw = _git_bytes(repo_root, *cmd_args)
    if rc != 0 or not diff_raw:
        return {}

    diff_text = diff_raw.decode("utf-8", errors="replace")
    parsed = _parse_unified_diff(diff_text)
    target_set = set(ordered_targets)
    return {k: v for k, v in parsed.items() if k in target_set}


def _parse_numstat_z(raw: bytes) -> List[tuple[int, int, str, Optional[str]]]:
    """Parse `git diff --numstat -M -z` output into (added, removed, new_path, old_path)."""
    tokens = raw.split(b"\x00")
    entries: List[tuple[int, int, str, Optional[str]]] = []
    i = 0
    n = len(tokens)
    while i < n:
        tok = tokens[i]
        if not tok:
            i += 1
            continue
        parts = tok.split(b"\t", 2)
        if len(parts) != 3:
            i += 1
            continue
        added_b, removed_b, path_b = parts
        added = 0 if added_b == b"-" else int(added_b)
        removed = 0 if removed_b == b"-" else int(removed_b)
        if path_b == b"":
            # Rename/copy: next two NUL-delimited tokens are old_path and new_path
            if i + 2 >= n:
                break
            old_path = tokens[i + 1].decode("utf-8", errors="replace")
            new_path = tokens[i + 2].decode("utf-8", errors="replace")
            entries.append((added, removed, new_path, old_path))
            i += 3
        else:
            new_path = path_b.decode("utf-8", errors="replace")
            entries.append((added, removed, new_path, None))
            i += 1
    return entries


def _compute_git_stats(
    repo_root: str, base: str, skim_paths: List[str]
) -> Optional[tuple[Dict[str, int], Dict[str, int]]]:
    """Compute (code_stats, raw_stats) from `git diff --numstat -M -z`."""
    if not repo_root or not base:
        return None

    rc, raw = _git_bytes(
        repo_root,
        "-c",
        "core.quotePath=false",
        "diff",
        "--numstat",
        "-M",
        "-z",
        f"{base}...HEAD",
    )
    if rc != 0:
        rc, raw = _git_bytes(
            repo_root,
            "-c",
            "core.quotePath=false",
            "diff",
            "--numstat",
            "-M",
            "-z",
            base,
        )
    if rc != 0:
        return None

    skim_set = set(skim_paths)
    raw_files = raw_added = raw_removed = 0
    code_files = code_added = code_removed = 0
    for added, removed, new_path, old_path in _parse_numstat_z(raw):
        raw_files += 1
        raw_added += added
        raw_removed += removed
        if new_path in skim_set or (old_path is not None and old_path in skim_set):
            continue
        code_files += 1
        code_added += added
        code_removed += removed

    return (
        {"files": code_files, "added": code_added, "removed": code_removed},
        {"files": raw_files, "added": raw_added, "removed": raw_removed},
    )


def compile_walkthrough(
    spec: Union[Dict[str, Any], str, Path],
    *,
    out_dir: Optional[Union[str, Path]] = None,
    md_path: Optional[Union[str, Path]] = None,
    html_path: Optional[Union[str, Path]] = None,
    editor: Optional[str] = None,
    lang: Optional[str] = None,
    base_ref: Optional[str] = None,
    diff_files: Optional[List[str]] = None,
    diffs: Optional[Dict[str, Any]] = None,
    template_path: Optional[Union[str, Path]] = None,
    write_files: Optional[bool] = None,
) -> CompileResult:
    """Compile a review walkthrough specification into Markdown and HTML deliverables.

    Encapsulates input ingestion, Git context enrichment, diff path resolution,
    Schema v3 validation, vertical Markdown generation, and companion HTML template injection.
    """
    start_time = time.perf_counter()

    # 1. Load data from dict, JSON file, or JSON string
    input_file_path: Optional[Path] = None
    if isinstance(spec, (str, Path)):
        p = Path(spec)
        if p.exists() and p.is_file():
            input_file_path = p.resolve()
            try:
                data = json.loads(p.read_text(encoding="utf-8"))
            except json.JSONDecodeError as e:
                raise CompileError(f"Invalid JSON in {p}: {e}") from e
        else:
            try:
                data = json.loads(str(spec))
            except json.JSONDecodeError:
                raise CompileError(f"Walkthrough file not found: {spec}")
    elif isinstance(spec, dict):
        data = json.loads(json.dumps(spec))
    else:
        raise CompileError(f"Unsupported spec type: {type(spec)}")

    if not isinstance(data, dict):
        raise CompileError("Walkthrough data must be a dictionary")

    if lang:
        data["lang"] = lang

    meta = data.setdefault("meta", {})
    repo = data.setdefault("repo", {})

    if editor:
        repo["defaultEditor"] = editor

    # 2. Git enrichment if missing and root exists
    repo_root = repo.get("root") or _git("", "rev-parse", "--show-toplevel")
    if repo_root:
        repo_root = os.path.abspath(os.path.expanduser(repo_root))
        repo["root"] = repo_root

    if not meta.get("headSha") or meta.get("headSha") == "HEAD":
        head = _git(repo_root, "rev-parse", "--short", "HEAD") if repo_root else ""
        if head:
            meta["headSha"] = head

    # 3. Diff-aware path resolution
    base = base_ref or meta.get("base")
    if diff_files is not None:
        data = resolve_paths_against_diff(data, diff_files)
    elif repo_root and base:
        diff_out = _git(repo_root, "diff", "--name-only", f"{base}...HEAD")
        if not diff_out:
            diff_out = _git(repo_root, "diff", "--name-only", base)
        if diff_out:
            resolved_diff_files = diff_out.splitlines()
            data = resolve_paths_against_diff(data, resolved_diff_files)

    # 4. Schema validation (fail fast before either deliverable is rendered)
    try:
        data = validate_walkthrough(data)
    except ValidationError as e:
        if input_file_path:
            raise ValidationError(f"{input_file_path}: {e}") from e
        raise

    # 4b. Compute code-only meta.stats (and meta.rawStats when skim differs) from Git
    if repo_root and base:
        skim_paths = list(data.get("overview", {}).get("skim") or [])
        computed = _compute_git_stats(repo_root, base, skim_paths)
        if computed is not None:
            code_stats, raw_stats = computed
            data["meta"]["stats"] = code_stats
            if raw_stats != code_stats:
                data["meta"]["rawStats"] = raw_stats
            else:
                data["meta"].pop("rawStats", None)

    # 5. Determine if files should be written and target paths
    should_write = write_files
    if should_write is None:
        should_write = bool(out_dir or md_path or html_path or input_file_path)

    resolved_md_path: Optional[Path] = None
    resolved_html_path: Optional[Path] = None

    if should_write:
        stem = "review-walkthrough"
        if input_file_path:
            base_dir = Path(out_dir).resolve() if out_dir else input_file_path.parent
            stem = input_file_path.stem
            if stem.endswith(".json"):
                stem = stem[:-5]
        else:
            base_dir = Path(out_dir).resolve() if out_dir else Path.cwd()

        resolved_md_path = Path(md_path).resolve() if md_path else base_dir / f"{stem}.md"
        resolved_html_path = (
            Path(html_path).resolve() if html_path else base_dir / f"{stem}.html"
        )

        data["meta"]["markdownPath"] = str(resolved_md_path)

    # 6. Render Markdown
    md_content = render_markdown(data)

    # 7. Extract and cap Inline Diffs for HTML companion only
    ordered_targets, skim_set = _collect_diff_targets(data)
    if diffs is not None:
        raw_diffs = diffs
    elif repo_root and base:
        raw_diffs = _extract_git_diffs(repo_root, base, ordered_targets)
    else:
        raw_diffs = {}
    capped_diffs = _apply_diff_caps(raw_diffs, ordered_targets, skim_set)
    html_data = dict(data)
    if capped_diffs:
        html_data["diffs"] = capped_diffs

    # 8. Render HTML
    tpl = Path(template_path) if template_path else DEFAULT_TEMPLATE_PATH
    if not tpl.exists():
        raise CompileError(f"HTML template not found: {tpl}")
    try:
        template_content = tpl.read_text(encoding="utf-8")
        html_content = render_html(html_data, template_content)
    except Exception as e:
        if isinstance(e, CompileError):
            raise
        raise CompileError(f"Error rendering HTML companion: {e}") from e

    # 9. Write files if requested
    if should_write and resolved_md_path and resolved_html_path:
        resolved_md_path.parent.mkdir(parents=True, exist_ok=True)
        resolved_md_path.write_text(md_content, encoding="utf-8")
        resolved_html_path.parent.mkdir(parents=True, exist_ok=True)
        resolved_html_path.write_text(html_content, encoding="utf-8")

    elapsed_ms = (time.perf_counter() - start_time) * 1000

    slices = data.get("slices", [])
    cc = data.get("crossCutting") or {}
    heads_up_count = sum(len(s.get("headsUp") or []) for s in slices) + len(
        cc.get("headsUp") or []
    )
    files_count = sum(len(s.get("files", [])) for s in slices)
    qa_count = sum(len(s.get("qa") or []) for s in slices) + len(cc.get("qa") or [])

    stats_dict = {
        "slices": len(slices),
        "heads_up": heads_up_count,
        "files": files_count,
        "qa_items": qa_count,
        "elapsed_ms": elapsed_ms,
    }

    return CompileResult(
        markdown=md_content,
        html=html_content,
        data=data,
        stats=stats_dict,
        md_path=resolved_md_path,
        html_path=resolved_html_path,
        elapsed_ms=elapsed_ms,
    )
