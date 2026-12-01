import json
import re
import subprocess
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
TEMPLATE_PATH = HERE.parent / "assets" / "walkthrough-template.html"


def extract_main_script(html: str) -> str:
    scripts = re.findall(r"<script(?![^>]*walkthrough-data)[^>]*>(.*?)</script>", html, re.DOTALL)
    assert scripts, "Expected inline runtime <script> in template"
    return scripts[-1]


NODE_DOM_PREAMBLE = """
function makeEl(tag) {
  let cls = '';
  const syncCls = () => { cls = Array.from(el.classList._set).join(' '); };
  const el = {
    tagName: String(tag || 'DIV').toUpperCase(),
    parentNode: null,
    children: [],
    attrs: {},
    get className() { return cls; },
    set className(v) {
      cls = String(v || '');
      el.classList._set = new Set(cls.split(/\\s+/).filter(Boolean));
    },
    textContent: '',
    value: '',
    selected: false,
    checked: false,
    indeterminate: false,
    disabled: false,
    hidden: false,
    offsetHeight: 0,
    getBoundingClientRect() { return this._rect || { top: 0, bottom: this.offsetHeight || 0 }; },
    classList: {
      _set: new Set(),
      add(c) { this._set.add(c); syncCls(); },
      remove(c) { this._set.delete(c); syncCls(); },
      toggle(c, f) { if (f === undefined) { if (this._set.has(c)) this._set.delete(c); else this._set.add(c); } else if (f) this._set.add(c); else this._set.delete(c); syncCls(); },
      contains(c) { return this._set.has(c); }
    },
    dataset: {},
    style: { setProperty(k, v) { this[k] = String(v); } },
    setAttribute(k, v) { this.attrs[k] = String(v); if (k === 'id') this.id = String(v); if (k === 'disabled') this.disabled = true; },
    getAttribute(k) { return Object.prototype.hasOwnProperty.call(this.attrs, k) ? this.attrs[k] : null; },
    removeAttribute(k) { delete this.attrs[k]; if (k === 'disabled') this.disabled = false; },
    append(...nodes) {
      for (const n of nodes) {
        if (n == null || n === false) continue;
        const ch = typeof n === 'string' ? { nodeType: 3, textContent: n, parentNode: this } : n;
        ch.parentNode = this;
        this.children.push(ch);
      }
    },
    replaceChildren(...nodes) {
      this.children = [];
      this.append(...nodes);
    },
    replaceWith(n) {
      if (!this.parentNode) return;
      const idx = this.parentNode.children.indexOf(this);
      if (idx >= 0) {
        n.parentNode = this.parentNode;
        this.parentNode.children[idx] = n;
        this.parentNode = null;
      }
    },
    querySelector(sel) { return this.querySelectorAll(sel)[0] || null; },
    querySelectorAll(sel) {
      const out = [];
      const match = (c) => {
        const cls = (c.className || '').split(/\\s+/);
        if (sel.startsWith('.')) return sel.slice(1).split('.').every(k => cls.includes(k));
        const dotIdx = sel.indexOf('.');
        if (dotIdx > 0) {
          return c.tagName.toLowerCase() === sel.slice(0, dotIdx) && sel.slice(dotIdx + 1).split('.').every(k => cls.includes(k));
        }
        return sel === c.tagName.toLowerCase();
      };
      const walk = (node) => {
        if (!node || !node.children) return;
        for (const c of node.children) {
          if (c.tagName) {
            if (match(c)) {
              out.push(c);
            }
            walk(c);
          }
        }
      };
      walk(this);
      return out;
    },
    addEventListener() {},
  };
  return el;
}

const rawText = (node) => {
  if (!node) return '';
  if (node.nodeType === 3) return node.textContent || '';
  return (node.textContent || '') + (node.children || []).map(rawText).join('');
};
const textDump = (node) => {
  if (!node) return '';
  if (node.nodeType === 3) return node.textContent || '';
  if ((node.className || '').split(/\\s+/).includes('df-cd')) return rawText(node);
  return (node.textContent || '') + ' ' + (node.children || []).map(textDump).join(' ');
};

const appEl = makeEl('div');
appEl.id = 'app';
const dataEl = makeEl('script');
dataEl.id = 'walkthrough-data';

const storage = new Map();
const _listeners = {};
const _scrollCalls = [];
const sandbox = {
  document: {
    documentElement: makeEl('html'),
    body: makeEl('body'),
    title: '',
    getElementById(id) { return id === 'walkthrough-data' ? dataEl : id === 'app' ? appEl : null; },
    createElement: (t) => makeEl(t),
    createElementNS: (_ns, t) => makeEl(t),
    createTextNode: (t) => ({ nodeType: 3, textContent: String(t) }),
    querySelectorAll: (sel) => appEl.querySelectorAll(sel),
  },
  localStorage: {
    getItem: (k) => storage.has(k) ? storage.get(k) : null,
    setItem: (k, v) => storage.set(k, String(v)),
    removeItem: (k) => storage.delete(k),
  },
  navigator: {},
  location: { hash: '' },
  history: { replaceState() {} },
  addEventListener(ev, fn) { (_listeners[ev] = _listeners[ev] || []).push(fn); },
  _emit(ev) { (_listeners[ev] || []).forEach(fn => fn()); },
  scrollY: 0,
  scrollTo(x, y) {
    const top = typeof x === 'object' && x ? x.top : y;
    sandbox.scrollY = top;
    _scrollCalls.push(top);
  },
  window: { scrollTo(x, y) { sandbox.scrollTo(x, y); } },
  setTimeout: () => 0,
  Error, Array, Object, String, Number, Boolean, Set, Map, JSON, RegExp, Math, encodeURIComponent,
};
"""


def valid_v3_payload():
    return {
        "schemaVersion": 3,
        "lang": "en",
        "meta": {
            "title": "Token Refresh Flow",
            "branch": "feat/token-refresh",
            "base": "main",
            "headSha": "a1b2c3d",
            "stats": {"files": 3, "added": 50, "removed": 10},
            "markdownPath": "/tmp/walkthrough.md",
        },
        "repo": {"root": "/Users/dev/project", "defaultEditor": "vscode"},
        "overview": {
            "title": "Deduplicated token refresh & session eviction",
            "summary": ["Updates token expiration handling across API clients."],
            "affects": "User authentication and session lifecycle",
            "split": {
                "recommendation": "Separate Dockerfile updates if deploying independently.",
                "boundaries": ["Token refresh lock", "Container build"],
            },
            "skim": ["README.md"],
        },
        "slices": [
            {
                "id": "token-refresh",
                "title": "Deduplicate concurrent token refresh",
                "summary": ["Coordinates parallel 401 responses behind a single refresh promise."],
                "files": [
                    {
                        "role": "Token Service",
                        "path": "src/auth/token.ts",
                        "startLine": 1,
                        "endLine": 80,
                        "status": "modified",
                        "summary": "Core token parsing and validation routines.",
                    }
                ],
                "headsUp": [
                    {
                        "title": "Parallel refresh race window",
                        "body": "Concurrent API calls can trigger parallel refresh requests before lock is acquired.",
                        "refs": [{"path": "src/auth/token.ts", "startLine": 42, "endLine": 50}],
                        "lookFor": "Check if an in-flight refresh promise is deduplicated.",
                    }
                ],
                "qa": ["Test token expiry with expired JWT."],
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
                }
            ],
            "qa": ["Expire refresh token mid-flight."],
        },
    }


class TestWalkthroughTemplate(unittest.TestCase):
    def setUp(self):
        self.assertTrue(TEMPLATE_PATH.exists(), "Template file must exist")
        self.content = TEMPLATE_PATH.read_text(encoding="utf-8")

    def test_template_size_is_lean(self):
        size_kb = len(self.content.encode("utf-8")) / 1024
        self.assertLess(
            size_kb,
            48,
            f"Template size is {size_kb:.1f} KB, expected < 48 KB without base64 bloat",
        )

    def test_no_embedded_base64_or_external_cdns(self):
        self.assertNotIn(";base64,d09GMgABAAAA", self.content)
        self.assertNotIn("data:font/woff2;base64", self.content)
        stripped = self.content.replace("http://www.w3.org/2000/svg", "")
        self.assertNotIn("https://", stripped)
        self.assertNotIn("http://", stripped)

    def test_local_vazirmatn_font_stack(self):
        self.assertIn('local("Vazirmatn")', self.content)
        self.assertIn('local("Vazir")', self.content)

    def test_one_light_and_one_dark_pro_tokens(self):
        for token in ("--bg:#fafafa", "--bg:#282c34", "--accent:#4078f2", "--accent:#61afef"):
            self.assertIn(token, self.content)

    def test_layout_sticky_section_headers_no_fixed_no_qj_and_prog_font(self):
        css = re.search(r"<style>(.*?)</style>", self.content, re.DOTALL).group(1)
        self.assertNotRegex(css, r"position\s*:\s*fixed")
        self.assertNotRegex(css, r"\.hdr\{[^}]*position\s*:\s*sticky")
        self.assertRegex(
            css,
            r"\.gl-strip\{[^}]*position\s*:\s*sticky[^}]*top\s*:\s*0[^}]*background\s*:\s*var\(--bg\)",
        )
        self.assertRegex(
            css,
            r"\.sl-h\{[^}]*position\s*:\s*sticky[^}]*top\s*:\s*var\(--gl-h,\s*0px\)[^}]*background\s*:\s*var\(--surface\)",
        )
        self.assertNotRegex(css, r"\.card\{[^}]*overflow\s*:\s*hidden")
        self.assertRegex(css, r"\.sl-prog\{[^}]*var\(--font\)")
        self.assertNotRegex(css, r"\.sl-prog\{[^}]*var\(--mono\)")
        self.assertNotIn(".qj", self.content)
        self.assertNotIn("qj-pill", self.content)
        self.assertNotIn("letter-spacing", css)
        self.assertNotIn("text-transform", css)
        self.assertIn("max-width:780px", css)
        self.assertNotIn("<footer", self.content)
        self.assertNotIn("h('footer'", self.content)
        self.assertNotIn(".card[hidden]", self.content)
        self.assertIn("shaHint", self.content)
        self.assertIn(".sl-body[hidden]{display:block!important}", css)
        self.assertIn(".sl-tog svg{display:none!important}", css)
        self.assertNotRegex(css, r"\.icon-btn\{")
        self.assertNotIn("browserCtl", self.content)
        self.assertNotIn("browserUrl", self.content)
        print_blocks = re.findall(r"@media print\{(.*)\}", css)
        self.assertTrue(print_blocks, "Expected @media print blocks")
        pb = "\n".join(print_blocks)
        self.assertRegex(pb, r"\.sl-h\{[^}]*position\s*:\s*static")
        self.assertRegex(pb, r"\.gl-strip\{[^}]*position\s*:\s*static")
        self.assertNotIn(".icon-btn", pb)

    def test_print_rules_allow_card_flow_and_keep_atomic_items(self):
        css = re.search(r"<style>(.*?)</style>", self.content, re.DOTALL).group(1)
        print_blocks = re.findall(r"@media print\{(.*)\}", css)
        self.assertTrue(print_blocks, "Expected @media print blocks")
        pb = "\n".join(print_blocks)
        self.assertNotRegex(pb, r"\.card\{[^}]*break-inside\s*:\s*avoid")
        self.assertRegex(pb, r"\.hu-item[^}]*break-inside\s*:\s*avoid")
        self.assertRegex(pb, r"\.co[^}]*break-inside\s*:\s*avoid")
        self.assertRegex(pb, r"ul\.chk li[^}]*break-inside\s*:\s*avoid")
        self.assertRegex(pb, r"break-after\s*:\s*avoid")

    def test_editor_schemes_supported(self):
        for ed in ["vscode", "cursor", "windsurf", "zed", "android-studio", "goland", "idea", "copy"]:
            self.assertIn(ed, self.content)
        self.assertIn("Android Studio", self.content)
        self.assertIn("GoLand", self.content)

    def test_copy_button_and_clipboard_support(self):
        self.assertIn("clipboard.writeText", self.content)
        self.assertIn("cp-btn", self.content)

    def test_rtl_branch_arrow_direction(self):
        self.assertIn("R?'←':'→'", self.content)

    def test_rtl_rich_arrow_normalization(self):
        self.assertIn("replace(/[→➔➜]|->/g,'←')", self.content)

    def test_mount_fallback_helper(self):
        self.assertIn(
            "const mount=(el,...ch)=>{if(el.replaceChildren)el.replaceChildren(...ch);else{",
            self.content,
        )

    def test_runtime_script_syntax_and_schema_v3_check_in_node(self):
        script = extract_main_script(self.content)
        # Extract check(d) and helpers by running the script inside a minimal DOM stub in Node
        # that also captures `check` and `build` behavior.
        valid = valid_v3_payload()
        minimal = {
            "schemaVersion": 3,
            "lang": "en",
            "meta": {
                "title": "A" * 220,
                "branch": "fix/single",
                "base": "main",
                "headSha": "deadbee",
                "stats": {"files": 1, "added": 5, "removed": 2},
            },
            "overview": {
                "title": "Single slice overview",
                "affects": "Core parser",
            },
            "slices": [
                {
                    "id": "only-slice",
                    "title": "Only slice",
                    "summary": ["One line summary."],
                    "files": [
                        {
                            "role": "Parser",
                            "path": "Dockerfile",
                            "startLine": 1,
                            "summary": "Updates base image.",
                        }
                    ],
                }
            ],
        }

        node_harness = f"""
const vm = require('vm');
const valid = {json.dumps(valid)};
const minimal = {json.dumps(minimal)};
{NODE_DOM_PREAMBLE}
dataEl.textContent = JSON.stringify(valid);

// Expose check and build for direct assertions by appending to a patched script copy
const rawScript = {json.dumps(script)};
const patched = rawScript.replace(
  'try{{D=JSON.parse',
  'globalThis.__rwCheck=check;globalThis.__rwBuild=build;globalThis.__rwFail=fail;try{{D=JSON.parse'
);
vm.runInNewContext(patched, sandbox);

const check = sandbox.__rwCheck;
if (typeof check !== 'function') throw new Error('check() missing');

// 1. Valid & minimal v3 pass
check(valid);
check(minimal);

// 2. Reject v2, missing overview, empty slices, duplicate/bad IDs, empty slice refs, empty crossCutting, prefix prose, bad paths
const expectFail = (name, mutator) => {{
  const copy = JSON.parse(JSON.stringify(valid));
  mutator(copy);
  let threw = false;
  try {{ check(copy); }} catch (e) {{ threw = true; }}
  if (!threw) throw new Error('Expected check() to fail for: ' + name);
}};

expectFail('v2', d => {{ d.schemaVersion = 2; }});
expectFail('missing overview', d => {{ delete d.overview; }});
expectFail('empty slices', d => {{ d.slices = []; }});
expectFail('non-kebab slice id', d => {{ d.slices[0].id = 'Bad_Id'; }});
expectFail('duplicate slice id', d => {{ d.slices[1].id = d.slices[0].id; }});
expectFail('empty slice files', d => {{ d.slices[0].files = []; }});
expectFail('empty slice summary', d => {{ d.slices[0].summary = []; }});
expectFail('empty slice headsUp refs', d => {{ d.slices[0].headsUp[0].refs = []; }});
expectFail('empty crossCutting', d => {{ d.crossCutting = {{ headsUp: [], qa: [] }}; }});
expectFail('prefix prose in file summary', d => {{ d.slices[0].files[0].summary = '(a.ts:1): Bad'; }});
expectFail('prefix prose in headsUp body', d => {{ d.slices[0].headsUp[0].body = '(a.ts:1) Bad'; }});
expectFail('traversal in skim', d => {{ d.overview.skim = ['../secret']; }});
expectFail('dot segment in ref', d => {{ d.slices[0].files[0].path = 'src/./a.ts'; }});
expectFail('empty markdownPath', d => {{ d.meta.markdownPath = ''; }});
expectFail('empty defaultEditor', d => {{ d.repo.defaultEditor = ''; }});

// 3. Verify rendered DOM structure in appEl (no footer, has header, overview, slices, crossCutting)
const tags = [];
const collectTags = (node) => {{
  if (!node || !node.children) return;
  for (const c of node.children) {{
    if (c.tagName) {{
      tags.push(c.tagName);
      collectTags(c);
    }}
  }}
}};
collectTags(appEl);
if (tags.includes('FOOTER')) throw new Error('Rendered DOM must not contain <footer>');
if (!tags.includes('HEADER')) throw new Error('Rendered DOM must contain <header>');
const dumped = textDump(appEl);
if (!dumped.includes('a1b2c3d')) throw new Error('Header missing headSha');
if (!dumped.includes('walkthrough.md')) throw new Error('Header missing markdown filename');
if (!dumped.includes('Token Refresh Flow')) throw new Error('Missing title');
if (!dumped.includes('Deduplicate concurrent token refresh')) throw new Error('Missing slice 1');
if (!dumped.includes('Evict stale credentials on failure')) throw new Error('Missing slice 2');
if (!dumped.includes('Cross-Cutting Notes')) throw new Error('Missing crossCutting');

// 3a. Quick-jump bar must NOT render even when slices.length > 2
if (appEl.querySelectorAll('.qj').length !== 0) {{
  throw new Error('Quick-jump bar must NOT render');
}}
const threeSlices = JSON.parse(JSON.stringify(valid));
threeSlices.slices.push({{
  id: 'audit-logging',
  title: 'Emit refresh audit logs',
  summary: ['Logs token refresh outcomes.'],
  files: [{{ role: 'Logger', path: 'src/audit.ts', startLine: 1, summary: 'Adds audit events.' }}]
}});
dataEl.textContent = JSON.stringify(threeSlices);
appEl.children = [];
vm.runInNewContext(patched, sandbox);
if (appEl.querySelectorAll('.qj').length !== 0 || appEl.querySelectorAll('.qj-pill').length !== 0) {{
  throw new Error('Quick-jump bar must NEVER render');
}}

// 3b. Slices collapsed by default, full-header button inside <h2 class="sl-h">, live progress, never auto-toggle, & rw-expanded persistence
storage.clear();
dataEl.textContent = JSON.stringify(valid);
appEl.children = [];
vm.runInNewContext(patched, sandbox);

const sliceEls = appEl.querySelectorAll('.slice');
if (sliceEls.length !== 2) throw new Error('Expected 2 slice elements');
const s1H = sliceEls[0].querySelector('h2.sl-h');
const s1Tog = s1H && s1H.querySelector('button.sl-tog');
const s1Body = sliceEls[0].querySelector('.sl-body');
const s1Prog = sliceEls[0].querySelector('.sl-prog');
const s2Tog = sliceEls[1].querySelector('h2.sl-h').querySelector('button.sl-tog');
const s2Body = sliceEls[1].querySelector('.sl-body');
const s2Prog = sliceEls[1].querySelector('.sl-prog');

if (!s1H || !s1Tog || !s1Body || !s1Prog) throw new Error('Slice 1 missing h2.sl-h / button.sl-tog / body / prog');
if (s1Tog.getAttribute('type') !== 'button') throw new Error('Slice toggle must be button[type=button]');
if (s1Tog.getAttribute('aria-controls') !== s1Body.getAttribute('id')) throw new Error('Slice toggle aria-controls must match body id');
if (s1Tog.getAttribute('aria-expanded') !== 'false' || s1Body.hidden !== true) {{
  throw new Error('Slice 1 must start collapsed by default');
}}
if (s2Tog.getAttribute('aria-expanded') !== 'false' || s2Body.hidden !== true) {{
  throw new Error('Slice 2 must start collapsed by default');
}}
if (s1Prog.textContent !== '0/1 core · 1 heads up') throw new Error('Expected Slice 1 progress "0/1 core · 1 heads up", got ' + s1Prog.textContent);
if (s2Prog.textContent !== '0/1 core') throw new Error('Expected Slice 2 progress "0/1 core", got ' + s2Prog.textContent);

// Expand Slice 1 -> persists in rw-expanded:a1b2c3d
s1Tog.onclick();
if (s1Tog.getAttribute('aria-expanded') !== 'true' || s1Body.hidden !== false) {{
  throw new Error('Slice 1 should be expanded after toggle');
}}
const savedExpanded = JSON.parse(storage.get('rw-expanded:a1b2c3d') || '[]');
if (savedExpanded.length !== 1 || savedExpanded[0] !== 'token-refresh') {{
  throw new Error('Unexpected rw-expanded persistence: ' + JSON.stringify(savedExpanded));
}}

// Check file 0 in Slice 1 -> updates progress, never auto-collapses, does not affect Slice 2
const s1Checks = sliceEls[0].querySelector('.sl-body').querySelectorAll('input');
s1Checks[0].checked = true;
s1Checks[0].onchange();
if (s1Prog.textContent !== '1/1 core · 1 heads up') throw new Error('Expected Slice 1 progress "1/1 core · 1 heads up" after check, got ' + s1Prog.textContent);
if (s1Tog.getAttribute('aria-expanded') !== 'true' || s1Body.hidden !== false) {{
  throw new Error('Checking item must NEVER auto-collapse slice');
}}
const savedFiles = JSON.parse(storage.get('rw-files:a1b2c3d') || '[]');
if (savedFiles.length !== 1 || savedFiles[0] !== 'token-refresh:0') {{
  throw new Error('Unexpected rw-files persistence: ' + JSON.stringify(savedFiles));
}}

// Reload with persisted storage -> Slice 1 stays expanded with 1/1 core · 1 heads up, Slice 2 stays collapsed & unchecked
appEl.children = [];
vm.runInNewContext(patched, sandbox);
const reloadedSlices = appEl.querySelectorAll('.slice');
if (reloadedSlices[0].querySelector('.sl-tog').getAttribute('aria-expanded') !== 'true' || reloadedSlices[0].querySelector('.sl-body').hidden !== false) {{
  throw new Error('Slice 1 expanded state did not persist across reload');
}}
if (reloadedSlices[0].querySelector('.sl-prog').textContent !== '1/1 core · 1 heads up') {{
  throw new Error('Slice 1 progress did not persist across reload');
}}
if (reloadedSlices[1].querySelector('.sl-tog').getAttribute('aria-expanded') !== 'false' || reloadedSlices[1].querySelector('.sl-body').hidden !== true) {{
  throw new Error('Slice 2 should remain collapsed');
}}
if (reloadedSlices[1].querySelector('.sl-body').querySelector('input').checked !== false) {{
  throw new Error('Slice 2 same-path file must remain unchecked');
}}
// Collapse Slice 1 again -> removes from rw-expanded:a1b2c3d
reloadedSlices[0].querySelector('.sl-tog').onclick();
const afterCollapse = JSON.parse(storage.get('rw-expanded:a1b2c3d') || '[]');
if (afterCollapse.length !== 0) {{
  throw new Error('Collapsing Slice 1 should remove it from rw-expanded, got ' + JSON.stringify(afterCollapse));
}}

// 3b2. Collapsible Overview & Cross-Cutting (open by default, rw-collapsed persistence, & Cross-Cutting .sl-prog)
storage.clear();
dataEl.textContent = JSON.stringify(valid);
appEl.children = [];
vm.runInNewContext(patched, sandbox);

const ovEl = appEl.querySelector('.ov');
const ovH = ovEl.querySelector('h2.sl-h');
const ovTog = ovH && ovH.querySelector('button.sl-tog');
const ovBody = ovEl.querySelector('.sl-body');
if (!ovH || !ovTog || !ovBody) throw new Error('Overview missing h2.sl-h / button.sl-tog / .sl-body');
if (ovTog.getAttribute('type') !== 'button') throw new Error('Overview toggle must be button[type=button]');
if (ovTog.getAttribute('aria-controls') !== ovBody.getAttribute('id')) throw new Error('Overview aria-controls mismatch');
if (ovTog.getAttribute('aria-expanded') !== 'true' || ovBody.hidden !== false) {{
  throw new Error('Overview must start expanded by default');
}}
if (ovEl.querySelector('.sl-prog')) throw new Error('Overview must not render .sl-prog');

const ccEl = appEl.querySelector('.cc');
const ccH = ccEl.querySelector('h2.sl-h');
const ccTog = ccH && ccH.querySelector('button.sl-tog');
const ccBody = ccEl.querySelector('.sl-body');
const ccProg = ccEl.querySelector('.sl-prog');
if (!ccH || !ccTog || !ccBody || !ccProg) throw new Error('Cross-Cutting missing h2.sl-h / button.sl-tog / .sl-body / .sl-prog');
if (ccTog.getAttribute('type') !== 'button') throw new Error('Cross-Cutting toggle must be button[type=button]');
if (ccTog.getAttribute('aria-controls') !== ccBody.getAttribute('id')) throw new Error('Cross-Cutting aria-controls mismatch');
if (ccTog.getAttribute('aria-expanded') !== 'true' || ccBody.hidden !== false) {{
  throw new Error('Cross-Cutting must start expanded by default');
}}
if (ccProg.textContent !== '0/1') throw new Error('Expected Cross-Cutting progress 0/1, got ' + ccProg.textContent);

// Toggling Cross-Cutting QA checkbox updates .sl-prog without collapsing
const ccQaBox = ccEl.querySelector('input');
ccQaBox.checked = true;
ccQaBox.onchange();
if (ccProg.textContent !== '1/1') throw new Error('Expected Cross-Cutting progress 1/1 after check, got ' + ccProg.textContent);
if (ccTog.getAttribute('aria-expanded') !== 'true' || ccBody.hidden !== false) {{
  throw new Error('Checking Cross-Cutting QA must not collapse section');
}}

// Collapse both Overview and Cross-Cutting -> persist in rw-collapsed:a1b2c3d
ovTog.onclick();
ccTog.onclick();
if (ovTog.getAttribute('aria-expanded') !== 'false' || ovBody.hidden !== true) {{
  throw new Error('Overview should collapse on click');
}}
if (ccTog.getAttribute('aria-expanded') !== 'false' || ccBody.hidden !== true) {{
  throw new Error('Cross-Cutting should collapse on click');
}}
const savedOvCcCollapsed = JSON.parse(storage.get('rw-collapsed:a1b2c3d') || '[]');
if (!savedOvCcCollapsed.includes('overview') || !savedOvCcCollapsed.includes('cross-cutting')) {{
  throw new Error('Unexpected rw-collapsed for overview/cross-cutting: ' + JSON.stringify(savedOvCcCollapsed));
}}

// Reload -> Overview and Cross-Cutting stay collapsed, and Cross-Cutting progress stays 1/1
appEl.children = [];
vm.runInNewContext(patched, sandbox);
if (appEl.querySelector('.ov').querySelector('.sl-tog').getAttribute('aria-expanded') !== 'false' || appEl.querySelector('.ov').querySelector('.sl-body').hidden !== true) {{
  throw new Error('Overview collapsed state did not persist across reload');
}}
if (appEl.querySelector('.cc').querySelector('.sl-tog').getAttribute('aria-expanded') !== 'false' || appEl.querySelector('.cc').querySelector('.sl-body').hidden !== true) {{
  throw new Error('Cross-Cutting collapsed state did not persist across reload');
}}
if (appEl.querySelector('.cc').querySelector('.sl-prog').textContent !== '1/1') {{
  throw new Error('Cross-Cutting progress did not persist across reload');
}}

// Re-expand Overview -> removes overview from rw-collapsed
appEl.querySelector('.ov').querySelector('.sl-tog').onclick();
const afterOvExpand = JSON.parse(storage.get('rw-collapsed:a1b2c3d') || '[]');
if (afterOvExpand.includes('overview') || !afterOvExpand.includes('cross-cutting')) {{
  throw new Error('Re-expanding Overview should remove only overview from rw-collapsed: ' + JSON.stringify(afterOvExpand));
}}

// Cross-Cutting without qa omits .sl-prog
const ccNoQaPayload = JSON.parse(JSON.stringify(valid));
ccNoQaPayload.crossCutting.qa = [];
storage.clear();
dataEl.textContent = JSON.stringify(ccNoQaPayload);
appEl.children = [];
vm.runInNewContext(patched, sandbox);
if (appEl.querySelector('.cc').querySelector('.sl-prog')) {{
  throw new Error('Cross-Cutting without QA items must not render .sl-prog');
}}

// Restore valid payload with clean storage for subsequent tests
storage.clear();
dataEl.textContent = JSON.stringify(valid);
appEl.children = [];
vm.runInNewContext(patched, sandbox);

// 3c. QA persistence across slice & crossCutting, duplicate basename disambiguation, IDE URLs, print beforeprint/afterprint, & RTL
const s1QaCheck = reloadedSlices[0].querySelector('.sl-body').querySelectorAll('input')[1];
s1QaCheck.checked = true;
s1QaCheck.onchange();
const ccQaCheck = appEl.querySelector('.cc').querySelector('input');
ccQaCheck.checked = true;
ccQaCheck.onchange();
const savedQa = JSON.parse(storage.get('rw-qa:a1b2c3d') || '[]');
if (!savedQa.includes('token-refresh:0') || !savedQa.includes('cross-cutting:0')) {{
  throw new Error('Unexpected rw-qa persistence: ' + JSON.stringify(savedQa));
}}

// Duplicate basename disambiguation across slice + crossCutting
const dupPayload = JSON.parse(JSON.stringify(valid));
dupPayload.slices[0].files.push({{ role: 'Index A', path: 'src/a/index.ts', startLine: 1, summary: 'Module A.' }});
dupPayload.crossCutting.headsUp[0].refs = [{{ path: 'src/b/index.ts', startLine: 5 }}];
dataEl.textContent = JSON.stringify(dupPayload);
appEl.children = [];
vm.runInNewContext(patched, sandbox);
const dupDump = textDump(appEl);
if (!dupDump.includes('…/a/index.ts:1') || !dupDump.includes('…/b/index.ts:5')) {{
  throw new Error('Duplicate basename disambiguation failed across slices/crossCutting');
}}

// Print beforeprint / afterprint opens & restores <details class="skim">
const skimEl = appEl.querySelector('details');
if (!skimEl) throw new Error('Expected <details class="skim">');
if (skimEl.open) throw new Error('Skim <details> must start closed');
const listeners = {{}};
const printSandbox = Object.assign({{}}, sandbox, {{
  addEventListener: (ev, fn) => {{ (listeners[ev] = listeners[ev] || []).push(fn); }},
}});
appEl.children = [];
vm.runInNewContext(patched, printSandbox);
const skimPrint = appEl.querySelector('details');
if (!listeners.beforeprint || !listeners.beforeprint.length) {{
  throw new Error('Expected beforeprint listener for auto-expanding skim details');
}}
listeners.beforeprint.forEach(fn => fn());
if (!skimPrint.open) throw new Error('beforeprint must open <details class="skim">');
if (listeners.afterprint) listeners.afterprint.forEach(fn => fn());
if (skimPrint.open) throw new Error('afterprint must restore closed <details class="skim">');

// RTL Persian rendering in Node
const faPayload = {{
  schemaVersion: 3,
  lang: 'fa',
  meta: {{ title: 'بازبینی review-walkthrough v4.0.0 و **Vertical Slice**', branch: 'feat/rtl', base: 'main', headSha: 'ff00aa1', stats: {{ files: 3, added: 5, removed: 1 }} }},
  overview: {{ title: 'نمای کلی Schema v3: خروجی HTML/Markdown', affects: 'بخش A → B، API, و `build()`', skim: ['README.md'] }},
  slices: [{{
    id: 'rtl-slice-1',
    title: 'بخش Vertical Slice اول',
    summary: ['توضیح Schema v3 در `build()` و جستجوی Ctrl+F برای بخش اول.'],
    files: [{{ role: 'سرویس', path: 'src/a.ts', startLine: 1, summary: 'تغییر A → B' }}],
    headsUp: [{{
      title: 'نکته review-walkthrough v4.0.0: ترتیب کلمات',
      body: 'این عبارت Schema v3 نباید برعکس بشه.',
      refs: [{{ path: 'src/a.ts', startLine: 1 }}],
      lookFor: 'بررسی Vertical Slice در خروجی'
    }}],
    qa: ['تست خروجی HTML/Markdown با `edUrl()`']
  }}, {{
    id: 'rtl-slice-2',
    title: 'بخش دوم',
    summary: ['خلاصه دوم'],
    files: [
      {{ role: 'دوم', path: 'src/b.ts', startLine: 1, status: 'added', summary: 'فایل دوم.' }},
      {{ role: 'حذف‌شده', path: 'src/old.ts', startLine: 1, status: 'deleted', summary: 'فایل قدیمی.' }}
    ]
  }}, {{
    id: 'rtl-slice-3',
    title: 'بخش سوم',
    summary: ['خلاصه سوم'],
    files: [{{ role: 'سوم', path: 'src/c.ts', startLine: 1, summary: 'فایل سوم.' }}]
  }}],
  crossCutting: {{
    headsUp: [{{ title: 'نکته سراسری', body: 'بررسی سراسری.', refs: [] }}],
    qa: ['بررسی کلی RTL']
  }}
}};
storage.clear();
dataEl.textContent = JSON.stringify(faPayload);
appEl.children = [];
vm.runInNewContext(patched, sandbox);
if (sandbox.document.documentElement.dir !== 'rtl') throw new Error('Expected dir=rtl for fa');
const faProg = appEl.querySelector('.sl-prog').textContent;
if (faProg !== '۰/۱ اصلی · ۱ نکته حساس') throw new Error('Expected Persian progress ۰/۱ اصلی · ۱ نکته حساس, got ' + faProg);
const faCcProg = appEl.querySelector('.cc').querySelector('.sl-prog');
if (!faCcProg || faCcProg.textContent !== '۰/۱') throw new Error('Expected Persian digits ۰/۱ in Cross-Cutting progress, got ' + (faCcProg && faCcProg.textContent));
const faDump = textDump(appEl);
if (!faDump.includes('←')) throw new Error('Expected RTL arrow ← in Persian render');

const bdiTexts = appEl.querySelectorAll('bdi').map(b => b.textContent);
const bdiDirs = appEl.querySelectorAll('bdi').map(b => b.getAttribute('dir'));
if (bdiDirs.some(d => d !== 'ltr')) {{
  throw new Error('Every <bdi> in RTL rich() must have dir="ltr", got: ' + JSON.stringify(bdiDirs));
}}
for (const phrase of ['review-walkthrough v4.0.0', 'Vertical Slice', 'Schema v3', 'HTML/Markdown', 'Ctrl+F']) {{
  if (!bdiTexts.includes(phrase)) {{
    throw new Error('Expected contiguous <bdi dir="ltr"> for "' + phrase + '", got: ' + JSON.stringify(bdiTexts));
  }}
}}
if (bdiTexts.some(t => /[:,]$/.test(t))) {{
  throw new Error('Trailing punctuation (: or ,) must stay outside <bdi>, got: ' + JSON.stringify(bdiTexts));
}}
const strongBdis = appEl.querySelector('h1').querySelectorAll('strong bdi').length
  ? appEl.querySelector('h1').querySelectorAll('strong bdi')
  : appEl.querySelector('h1').querySelector('strong').querySelectorAll('bdi');
if (!strongBdis.length || strongBdis[0].textContent !== 'Vertical Slice' || strongBdis[0].getAttribute('dir') !== 'ltr') {{
  throw new Error('Expected **Vertical Slice** to wrap <bdi dir="ltr"> inside <strong>');
}}
const codeEls = appEl.querySelectorAll('code').map(c => ({{ text: c.textContent, dir: c.getAttribute('dir') }}));
if (!codeEls.some(c => c.text === 'build()' && c.dir === 'ltr') || !codeEls.some(c => c.text === 'edUrl()' && c.dir === 'ltr')) {{
  throw new Error('Expected backticked code spans as <code dir="ltr">, got: ' + JSON.stringify(codeEls));
}}
const slice1Bdi = appEl.querySelector('.slice').querySelector('.sl-tit').querySelector('bdi');
if (!slice1Bdi || slice1Bdi.textContent !== 'Vertical Slice' || slice1Bdi.getAttribute('dir') !== 'ltr') {{
  throw new Error('Expected slice title to keep Vertical Slice in one <bdi dir="ltr">');
}}
const faEdSel = appEl.querySelector('.ed-sel');
if (faEdSel.getAttribute('aria-label') !== 'ویرایشگر') {{
  throw new Error('Expected Persian aria-label ویرایشگر on .ed-sel, got ' + faEdSel.getAttribute('aria-label'));
}}
if (appEl.querySelector('.hdr').querySelector('a.icon-btn')) {{
  throw new Error('Did not expect removed open-in-browser .hdr a.icon-btn');
}}
const faAddDot = appEl.querySelector('.std.add');
const faDelDot = appEl.querySelector('.std.del');
if (!faAddDot || faAddDot.getAttribute('title') !== 'اضافه‌شده') {{
  throw new Error('Expected localized added dot title اضافه‌شده, got ' + (faAddDot && faAddDot.getAttribute('title')));
}}
if (!faDelDot || faDelDot.getAttribute('title') !== 'حذف‌شده') {{
  throw new Error('Expected localized deleted dot title حذف‌شده, got ' + (faDelDot && faDelDot.getAttribute('title')));
}}

// 3d. Deleted file pill integrity on IDE switch
const delPayload = JSON.parse(JSON.stringify(valid));
delPayload.slices[0].files.push({{
  role: 'Removed helper',
  path: 'src/auth/legacy.ts',
  startLine: 10,
  status: 'deleted',
  summary: 'Legacy token helper removed.'
}}, {{
  role: 'Added helper',
  path: 'src/auth/fresh.ts',
  startLine: 5,
  status: 'added',
  summary: 'New token helper added.'
}});
storage.clear();
dataEl.textContent = JSON.stringify(delPayload);
appEl.children = [];
vm.runInNewContext(patched, sandbox);
const edSel = appEl.querySelector('.ed-sel');
if (!edSel) throw new Error('Expected .ed-sel');
if (edSel.getAttribute('aria-label') !== 'Editor') {{
  throw new Error('Expected English aria-label Editor on .ed-sel, got ' + edSel.getAttribute('aria-label'));
}}
if (appEl.querySelector('.hdr').querySelector('a.icon-btn')) {{
  throw new Error('Did not expect removed open-in-browser .hdr a.icon-btn');
}}
// 3e. rawStats validation, skim count indicator, and rawStats tooltip
const rawStatsPayload = JSON.parse(JSON.stringify(valid));
rawStatsPayload.meta.stats = {{ files: 2, added: 20, removed: 5 }};
rawStatsPayload.meta.rawStats = {{ files: 4, added: 120, removed: 15 }};
rawStatsPayload.overview.skim = ['package-lock.json', 'README.md'];
dataEl.textContent = JSON.stringify(rawStatsPayload);
appEl.children = [];
vm.runInNewContext(patched, sandbox);
const enMetaText = textDump(appEl.querySelector('.meta-line'));
if (!enMetaText.includes('2 files') || !enMetaText.includes('2 skim')) {{
  throw new Error('Expected code-only stats and 2 skim in .meta-line, got: ' + enMetaText);
}}
const enStatsSpan = appEl.querySelector('.meta-line').children[0];
if (!enStatsSpan || !String(enStatsSpan.getAttribute('title') || '').includes('4 files (+120 / -15)')) {{
  throw new Error('Expected rawStats tooltip on .meta-line stats span, got: ' + (enStatsSpan && enStatsSpan.getAttribute('title')));
}}
// Persian rawStats tooltip and skim indicator
const faRawPayload = JSON.parse(JSON.stringify(rawStatsPayload));
faRawPayload.lang = 'fa';
dataEl.textContent = JSON.stringify(faRawPayload);
appEl.children = [];
vm.runInNewContext(patched, sandbox);
const faMetaText = textDump(appEl.querySelector('.meta-line'));
if (!faMetaText.includes('۲ فایل') || !faMetaText.includes('۲')) {{
  throw new Error('Expected Persian stats and skim count in .meta-line, got: ' + faMetaText);
}}
const faStatsSpan = appEl.querySelector('.meta-line').children[0];
if (!faStatsSpan || !String(faStatsSpan.getAttribute('title') || '').includes('۴')) {{
  throw new Error('Expected Persian rawStats tooltip on .meta-line stats span, got: ' + (faStatsSpan && faStatsSpan.getAttribute('title')));
}}
// Empty skim omits skim indicator and identical rawStats omits tooltip
const noSkimPayload = JSON.parse(JSON.stringify(valid));
noSkimPayload.overview.skim = [];
noSkimPayload.meta.rawStats = JSON.parse(JSON.stringify(noSkimPayload.meta.stats));
dataEl.textContent = JSON.stringify(noSkimPayload);
appEl.children = [];
vm.runInNewContext(patched, sandbox);
const noSkimText = textDump(appEl.querySelector('.meta-line'));
if (noSkimText.includes('skim')) {{
  throw new Error('Did not expect skim indicator when overview.skim is empty: ' + noSkimText);
}}
if (appEl.querySelector('.meta-line').children[0].getAttribute('title')) {{
  throw new Error('Did not expect rawStats tooltip when rawStats equals stats');
}}
// Invalid rawStats triggers fail()
const badRawPayload = JSON.parse(JSON.stringify(valid));
badRawPayload.meta.rawStats = {{ files: -1, added: 0, removed: 0 }};
dataEl.textContent = JSON.stringify(badRawPayload);
appEl.children = [];
vm.runInNewContext(patched, sandbox);
if (!textDump(appEl).includes('Invalid walkthrough data')) {{
  throw new Error('Expected invalid rawStats to trigger fail()');
}}
dataEl.textContent = JSON.stringify(delPayload);
appEl.children = [];
vm.runInNewContext(patched, sandbox);
const enAddDot = appEl.querySelector('.std.add');
const enDelDot = appEl.querySelector('.std.del');
if (!enAddDot || enAddDot.getAttribute('title') !== 'Added') {{
  throw new Error('Expected English added dot title Added, got ' + (enAddDot && enAddDot.getAttribute('title')));
}}
if (!enDelDot || enDelDot.getAttribute('title') !== 'Deleted') {{
  throw new Error('Expected English deleted dot title Deleted, got ' + (enDelDot && enDelDot.getAttribute('title')));
}}
const checkDeletedPill = (expectedSchemePrefix) => {{
  const pills = appEl.querySelectorAll('.ref-pill');
  const modPill = pills.find(p => p.getAttribute('data-path') === 'src/auth/token.ts');
  const addPill = pills.find(p => p.getAttribute('data-path') === 'src/auth/fresh.ts');
  const delPill = pills.find(p => p.getAttribute('data-path') === 'src/auth/legacy.ts');
  if (!modPill || !addPill || !delPill) throw new Error('Missing expected ref pills');
  const modA = modPill.querySelector('a.ed-btn');
  const addA = addPill.querySelector('a.ed-btn');
  const delA = delPill.querySelector('a.ed-btn');
  if (!modA || modA.hidden || !String(modA.getAttribute('href') || '').startsWith(expectedSchemePrefix)) {{
    throw new Error('Expected modified pill .ed-btn href starting with ' + expectedSchemePrefix + ', got ' + (modA && modA.getAttribute('href')));
  }}
  if (!addA || addA.hidden || !String(addA.getAttribute('href') || '').startsWith(expectedSchemePrefix)) {{
    throw new Error('Expected added pill .ed-btn href starting with ' + expectedSchemePrefix + ', got ' + (addA && addA.getAttribute('href')));
  }}
  if (!delA || !delA.hidden || delA.getAttribute('href') !== null) {{
    throw new Error('Deleted file pill .ed-btn must be hidden without href');
  }}
  if (!delPill.querySelector('button.rf-trig') || !delPill.querySelector('button.cp-btn')) {{
    throw new Error('Deleted file pill must retain .rf-trig and .cp-btn');
  }}
}};
checkDeletedPill('vscode://file');
edSel.value = 'cursor';
edSel.onchange();
checkDeletedPill('cursor://file');
edSel.value = 'zed';
edSel.onchange();
checkDeletedPill('zed://file');

// 3e. Editor alias parity (webstorm, pycharm, vscode-insiders, vscodium, studio -> android-studio)
const assertActiveEditor = (ctx, expectedVal, expectedLabel, expectedPrefix) => {{
  const sel = appEl.querySelector('.ed-sel');
  const opt = sel.querySelectorAll('option').find(o => o.value === expectedVal || o.getAttribute('value') === expectedVal);
  if (!opt || !opt.selected || opt.textContent !== expectedLabel || sel.value !== expectedVal) {{
    throw new Error(ctx + ' failed select option/state check: ' + JSON.stringify({{ opt, selVal: sel.value }}));
  }}
  const href = appEl.querySelector('.ref-pill').querySelector('a.ed-btn').getAttribute('href');
  if (!href.startsWith(expectedPrefix)) {{
    throw new Error(ctx + ' expected href prefix ' + expectedPrefix + ', got ' + href);
  }}
}};
const aliasCases = [
  ['webstorm', 'webstorm', 'WebStorm', 'webstorm://open?file='],
  ['pycharm', 'pycharm', 'PyCharm', 'pycharm://open?file='],
  ['vscode-insiders', 'vscode-insiders', 'VS Code Insiders', 'vscode-insiders://file'],
  ['vscodium', 'vscodium', 'VSCodium', 'vscodium://file'],
  ['studio', 'android-studio', 'Android Studio', 'idea://open?file='],
];
for (const [inputEd, expectedVal, expectedLabel, expectedPrefix] of aliasCases) {{
  // Via repo.defaultEditor
  storage.clear();
  const p1 = JSON.parse(JSON.stringify(valid));
  p1.repo.defaultEditor = inputEd;
  dataEl.textContent = JSON.stringify(p1);
  appEl.children = [];
  vm.runInNewContext(patched, sandbox);
  assertActiveEditor('defaultEditor=' + inputEd, expectedVal, expectedLabel, expectedPrefix);

  // Via localStorage['rw-editor'] overriding defaultEditor='vscode'
  storage.clear();
  storage.set('rw-editor', inputEd);
  const p2 = JSON.parse(JSON.stringify(valid));
  p2.repo.defaultEditor = 'vscode';
  dataEl.textContent = JSON.stringify(p2);
  appEl.children = [];
  vm.runInNewContext(patched, sandbox);
  assertActiveEditor('localStorage rw-editor=' + inputEd, expectedVal, expectedLabel, expectedPrefix);
}}

// 4. Verify invalid payload renders invalid-data card without crashing
dataEl.textContent = JSON.stringify({{ schemaVersion: 2 }});
appEl.children = [];
vm.runInNewContext(patched, sandbox);
if (!textDump(appEl).includes('Invalid walkthrough data')) {{
  throw new Error('Malformed payload did not render invalid-data card');
}}
console.log('NODE_TEMPLATE_OK');
"""
        res = subprocess.run(
            ["node", "-e", node_harness],
            capture_output=True,
            text=True,
        )
        self.assertEqual(
            res.returncode,
            0,
            f"Node template check failed:\nSTDOUT:\n{res.stdout}\nSTDERR:\n{res.stderr}",
        )
        self.assertIn("NODE_TEMPLATE_OK", res.stdout)

    def test_inline_diff_slice_files_runtime_in_node(self):
        css = re.search(r"<style>(.*?)</style>", self.content, re.DOTALL).group(1)
        self.assertRegex(css, r"\.df-scroll\{[^}]*overflow-x\s*:\s*auto")
        self.assertRegex(css, r"\.df-tbl\{[^}]*white-space\s*:\s*pre")
        print_blocks = re.findall(r"@media print\{(.*)\}", css)
        pb = "\n".join(print_blocks)
        self.assertIn(".ed-btn", pb)
        self.assertIn(".cp-btn", pb)
        self.assertIn(".df-btn", pb)
        self.assertIn(".df-body[hidden]{display:none!important}", pb)

        script = extract_main_script(self.content)
        payload = valid_v3_payload()
        payload["slices"][0]["files"].extend(
            [
                {
                    "role": "Context-only item",
                    "path": "src/auth/context.ts",
                    "startLine": 10,
                    "endLine": 20,
                    "status": "modified",
                    "summary": "Points at unchanged lines.",
                },
                {
                    "role": "Deleted helper",
                    "path": "src/auth/old.ts",
                    "startLine": 1,
                    "endLine": 3,
                    "status": "deleted",
                    "summary": "Removed legacy helper.",
                },
                {
                    "role": "Large bundle",
                    "path": "dist/app.js",
                    "startLine": 1,
                    "status": "modified",
                    "summary": "Oversized output.",
                },
                {
                    "role": "Logo image",
                    "path": "assets/logo.png",
                    "startLine": 1,
                    "status": "modified",
                    "summary": "Updated PNG.",
                },
            ]
        )
        payload["diffs"] = {
            "src/auth/token.ts": {
                "status": "modified",
                "truncated": False,
                "hunks": [
                    {
                        "oldStart": 40,
                        "oldCount": 3,
                        "newStart": 40,
                        "newCount": 4,
                        "header": "@@ -40,3 +40,4 @@ function refresh()",
                        "lines": [
                            {"t": " ", "c": "const lock = getLock();"},
                            {"t": "-", "c": "if (busy) return;"},
                            {"t": "+", "c": "if (busy && !force) return;"},
                            {"t": "+", "c": "await lock.acquire();"},
                        ],
                    },
                    {
                        "oldStart": 95,
                        "oldCount": 3,
                        "newStart": 96,
                        "newCount": 3,
                        "header": "@@ -95,3 +96,3 @@ function evict()",
                        "lines": [
                            {"t": " ", "c": "cache.clear();"},
                            {"t": "-", "c": "emit('clear');"},
                            {"t": "+", "c": "emit('evict');"},
                        ],
                    },
                ],
            },
            "src/auth/context.ts": {
                "status": "modified",
                "truncated": False,
                "hunks": [
                    {
                        "oldStart": 60,
                        "oldCount": 2,
                        "newStart": 60,
                        "newCount": 2,
                        "header": "@@ -60,2 +60,2 @@",
                        "lines": [
                            {"t": "-", "c": "const x = 1;"},
                            {"t": "+", "c": "const x = 2;"},
                        ],
                    }
                ],
            },
            "src/auth/old.ts": {
                "status": "deleted",
                "truncated": False,
                "hunks": [
                    {
                        "oldStart": 1,
                        "oldCount": 2,
                        "newStart": 0,
                        "newCount": 0,
                        "header": "@@ -1,2 +0,0 @@",
                        "lines": [
                            {"t": "-", "c": "export const legacy = 1;"},
                            {"t": "-", "c": "export const legacy2 = 2;"},
                        ],
                    }
                ],
            },
            "dist/app.js": {
                "status": "modified",
                "truncated": True,
                "reason": "too_large",
                "hunks": [],
            },
            "assets/logo.png": {
                "status": "modified",
                "binary": True,
                "hunks": [],
            },
        }

        node_harness = f"""
const vm = require('vm');
const payload = {json.dumps(payload)};
{NODE_DOM_PREAMBLE}
dataEl.textContent = JSON.stringify(payload);

const rawScript = {json.dumps(script)};
vm.runInNewContext(rawScript, sandbox);

const slices = appEl.querySelectorAll('.slice');
const s1Files = slices[0].querySelectorAll('ul.chk')[0].querySelectorAll('li');
if (s1Files.length !== 5) throw new Error('Expected 5 file items in slice 1');

// 1. Collapsed by default & lazy DOM rendering
const f0Tog = s1Files[0].querySelector('.rf-trig');
const f0Body = s1Files[0].querySelector('.df-body');
if (!f0Tog || !f0Body) throw new Error('Slice file item missing .rf-trig or .df-body');
if (f0Tog.getAttribute('aria-expanded') !== 'false' || f0Body.hidden !== true) {{
  throw new Error('Inline Diff must start collapsed');
}}
if (f0Body.children.length !== 0) {{
  throw new Error('Inline Diff DOM must be lazily built (empty when collapsed)');
}}

// 2. Opening file 0 scopes to [1, 80] and excludes hunk at 96; Show full file diff expands it
f0Tog.onclick();
if (f0Tog.getAttribute('aria-expanded') !== 'true' || f0Body.hidden !== false) {{
  throw new Error('Inline Diff did not expand on click');
}}
const f0Scroll = f0Body.querySelector('.df-scroll');
if (!f0Scroll || f0Scroll.getAttribute('dir') !== 'ltr') {{
  throw new Error('Diff scroll container must enforce dir=ltr');
}}
const f0TextScoped = textDump(f0Body);
if (!f0TextScoped.includes('if (busy && !force) return;') || f0TextScoped.includes("emit('evict');")) {{
  throw new Error('Scoped diff did not filter hunks to [1, 80]: ' + f0TextScoped);
}}
const fullBtn = f0Body.querySelector('.df-btn');
if (!fullBtn || !fullBtn.textContent.includes('Show full file diff')) {{
  throw new Error('Expected Show full file diff button when outside hunks exist');
}}
fullBtn.onclick();
const f0TextFull = textDump(f0Body);
if (!f0TextFull.includes("emit('evict');")) {{
  throw new Error('Show full file diff did not reveal outside hunk');
}}

// 3. Slice 2 same-file item scopes to [90, 120] and shows only hunk 96
const s2File0 = slices[1].querySelectorAll('ul.chk')[0].querySelectorAll('li')[0];
s2File0.querySelector('.rf-trig').onclick();
const s2Text = textDump(s2File0.querySelector('.df-body'));
if (!s2Text.includes("emit('evict');") || s2Text.includes('if (busy && !force) return;')) {{
  throw new Error('Slice 2 file did not scope to [90, 120]: ' + s2Text);
}}

// 4. Context-only range shows No changed lines in this range + Show file diff
const ctxItem = s1Files[1];
ctxItem.querySelector('.rf-trig').onclick();
const ctxBody = ctxItem.querySelector('.df-body');
if (!textDump(ctxBody).includes('No changed lines in this range')) {{
  throw new Error('Expected empty-range notice');
}}
const showFileBtn = ctxBody.querySelector('.df-btn');
if (!showFileBtn || !showFileBtn.textContent.includes('Show file diff')) {{
  throw new Error('Expected Show file diff button');
}}
showFileBtn.onclick();
if (!textDump(ctxBody).includes('const x = 2;')) {{
  throw new Error('Show file diff did not render file hunks');
}}

// 5. Deleted file scopes against old lines and renders '-' lines
const delItem = s1Files[2];
delItem.querySelector('.rf-trig').onclick();
const delText = textDump(delItem.querySelector('.df-body'));
if (!delText.includes('export const legacy = 1;')) {{
  throw new Error('Deleted file diff did not render old lines: ' + delText);
}}

// 6. Truncated & Binary fallback notices + editor switcher updates .df-ide
const largeItem = s1Files[3];
largeItem.querySelector('.rf-trig').onclick();
if (!textDump(largeItem.querySelector('.df-body')).includes('Too large for inline preview')) {{
  throw new Error('Expected oversized notice');
}}
const largeIde = largeItem.querySelector('.df-ide');
if (!largeIde || !String(largeIde.getAttribute('href') || '').startsWith('vscode://')) {{
  throw new Error('Expected vscode:// IDE fallback link');
}}
const edSel = appEl.querySelector('.ed-sel');
edSel.value = 'copy';
edSel.onchange();
if (!largeIde.hidden || largeIde.getAttribute('href') !== null) {{
  throw new Error('Expected .df-ide link hidden & href cleared when editor is copy');
}}
edSel.value = 'cursor';
edSel.onchange();
if (largeIde.hidden || !String(largeIde.getAttribute('href') || '').startsWith('cursor://')) {{
  throw new Error('Expected .df-ide link restored for cursor');
}}
const binItem = s1Files[4];
binItem.querySelector('.rf-trig').onclick();
if (!textDump(binItem.querySelector('.df-body')).includes('Binary file')) {{
  throw new Error('Expected binary file notice');
}}

// 7. Ephemeral open state resets to collapsed on reload
appEl.children = [];
vm.runInNewContext(rawScript, sandbox);
const reloadedFirstTog = appEl.querySelectorAll('.slice')[0].querySelector('.rf-trig');
const reloadedFirstBody = appEl.querySelectorAll('.slice')[0].querySelector('.df-body');
if (reloadedFirstTog.getAttribute('aria-expanded') !== 'false' || reloadedFirstBody.hidden !== true || reloadedFirstBody.children.length !== 0) {{
  throw new Error('Inline Diff state must reset to collapsed on reload');
}}

// 8. RTL localization & dir=ltr isolation on diff frame
const faPayload = JSON.parse(JSON.stringify(payload));
faPayload.lang = 'fa';
dataEl.textContent = JSON.stringify(faPayload);
appEl.children = [];
vm.runInNewContext(rawScript, sandbox);
const faFile0 = appEl.querySelectorAll('.slice')[0].querySelectorAll('ul.chk')[0].querySelectorAll('li')[0];
const faTog = faFile0.querySelector('.rf-trig');
faTog.onclick();
const faBody = faFile0.querySelector('.df-body');
if (faBody.querySelector('.df-scroll').getAttribute('dir') !== 'ltr') {{
  throw new Error('RTL walkthrough diff scroll container must stay dir=ltr');
}}
if (faTog.textContent !== '' || !String(faTog.getAttribute('aria-label') || '').includes('نمایش تغییرات')) {{
  throw new Error('Expected icon-only diff toggle with localized Persian aria-label, got text=' + JSON.stringify(faTog.textContent) + ' aria-label=' + faTog.getAttribute('aria-label'));
}}

console.log('INLINE_DIFF_SLICE_OK');
"""
        res = subprocess.run(["node", "-e", node_harness], capture_output=True, text=True)
        self.assertEqual(
            res.returncode,
            0,
            f"Node inline diff check failed:\nSTDOUT:\n{res.stdout}\nSTDERR:\n{res.stderr}",
        )
        self.assertIn("INLINE_DIFF_SLICE_OK", res.stdout)

    def test_inline_diff_heads_up_refs_runtime_in_node(self):
        html = TEMPLATE_PATH.read_text(encoding="utf-8")
        script = extract_main_script(html)
        payload = valid_v3_payload()
        payload["slices"][0]["headsUp"] = [
            {
                "title": "Multi-ref race condition",
                "refs": [
                    {"path": "src/auth.ts", "startLine": 12, "endLine": 16},
                    {"path": "src/context.ts", "startLine": 1, "endLine": 4},
                ],
                "body": "Check both the lock acquisition and caller expectations.",
            }
        ]
        payload["crossCutting"] = {
            "headsUp": [
                {
                    "title": "Shared deleted helper",
                    "refs": [
                        {"path": "src/legacy.ts", "startLine": 1, "endLine": 3, "status": "deleted"}
                    ],
                    "body": "Confirm no dynamic imports still reference the deleted helper.",
                }
            ]
        }
        payload["diffs"] = {
            "src/auth.ts": {
                "status": "modified",
                "truncated": False,
                "hunks": [
                    {
                        "oldStart": 10,
                        "oldCount": 4,
                        "newStart": 10,
                        "newCount": 6,
                        "header": "@@ -10,4 +10,6 @@",
                        "lines": [
                            {"t": " ", "c": "async function refresh() {"},
                            {"t": "+", "c": "  if (busy) return;"},
                            {"t": " ", "c": "}"},
                        ],
                    }
                ],
            },
            "src/context.ts": {
                "status": "modified",
                "truncated": False,
                "hunks": [
                    {
                        "oldStart": 40,
                        "oldCount": 2,
                        "newStart": 40,
                        "newCount": 3,
                        "header": "@@ -40,2 +40,3 @@",
                        "lines": [{"t": "+", "c": "export const ctx = true;"}],
                    }
                ],
            },
            "src/legacy.ts": {
                "status": "deleted",
                "truncated": False,
                "hunks": [
                    {
                        "oldStart": 1,
                        "oldCount": 2,
                        "newStart": 0,
                        "newCount": 0,
                        "header": "@@ -1,2 +0,0 @@",
                        "lines": [
                            {"t": "-", "c": "export const legacy = 1;"},
                            {"t": "-", "c": "export const gone = 2;"},
                        ],
                    }
                ],
            },
        }

        node_harness = f"""
const vm = require('vm');
const payload = {json.dumps(payload)};
{NODE_DOM_PREAMBLE}
dataEl.textContent = JSON.stringify(payload);

const rawScript = {json.dumps(script)};
vm.runInNewContext(rawScript, sandbox);

// 1. Slice Heads Up has 2 ref pills, each with a collapsed .rf-trig, and 1 shared hidden .df-body
const sliceHu = appEl.querySelectorAll('.slice')[0].querySelectorAll('.hu-item')[0];
const huTogs = sliceHu.querySelector('.ref-row').querySelectorAll('.rf-trig');
if (huTogs.length !== 2) throw new Error('Expected 2 Heads Up ref diff toggles, got ' + huTogs.length);
if (huTogs.some(b => b.getAttribute('aria-expanded') !== 'false')) {{
  throw new Error('Expected Heads Up diff toggles collapsed by default');
}}
const huBodies = sliceHu.querySelectorAll('.df-body');
if (huBodies.length !== 1 || !huBodies[0].hidden || huBodies[0].children.length !== 0) {{
  throw new Error('Expected one lazy hidden .df-body beneath .ref-row');
}}

// 2. Opening ref 0 shows src/auth.ts hunk; clicking ref 1 switches cleanly to empty-range notice without duplicating panels
huTogs[0].onclick();
if (huTogs[0].getAttribute('aria-expanded') !== 'true' || huTogs[1].getAttribute('aria-expanded') !== 'false' || huBodies[0].hidden) {{
  throw new Error('Ref 0 toggle did not open panel cleanly');
}}
if (!textDump(huBodies[0]).includes('if (busy) return;')) {{
  throw new Error('Ref 0 panel missing src/auth.ts hunk');
}}
huTogs[1].onclick();
if (huBodies.length !== 1 || sliceHu.querySelectorAll('.df-body').length !== 1) {{
  throw new Error('Switching Heads Up refs must not duplicate .df-body panels');
}}
if (huTogs[0].getAttribute('aria-expanded') !== 'false' || huTogs[1].getAttribute('aria-expanded') !== 'true' || huBodies[0].hidden) {{
  throw new Error('Ref 1 toggle did not switch active ref cleanly');
}}
if (!textDump(huBodies[0]).includes('No changed lines in this range')) {{
  throw new Error('Ref 1 empty-overlap context ref missing notice');
}}
// Switch back to ref 0 so ref 1 (.df-ide) is cached off-DOM, change editor to zed, then switch back to ref 1
huTogs[0].onclick();
const edSel = appEl.querySelector('.ed-sel');
edSel.value = 'zed';
edSel.onchange();
huTogs[1].onclick();
const r1Ide = huBodies[0].querySelector('.df-ide');
if (!r1Ide || !String(r1Ide.getAttribute('href') || '').startsWith('zed://')) {{
  throw new Error('Cached Heads Up ref did not refresh .df-ide link on editor change');
}}
huBodies[0].querySelector('.df-btn').onclick();
if (!textDump(huBodies[0]).includes('export const ctx = true;')) {{
  throw new Error('Show file diff in Heads Up did not render full file diff');
}}

// 3. Clicking active ref 1 again collapses the panel
huTogs[1].onclick();
if (huTogs[1].getAttribute('aria-expanded') !== 'false' || !huBodies[0].hidden) {{
  throw new Error('Clicking active Heads Up ref toggle did not collapse panel');
}}

// 4. Cross-Cutting Heads Up ref pill also has a collapsed toggle and opens deleted diff
const ccHu = appEl.querySelector('.cc').querySelectorAll('.hu-item')[0];
const ccTog = ccHu.querySelector('.ref-row').querySelector('.rf-trig');
if (!ccTog || ccTog.getAttribute('aria-expanded') !== 'false') {{
  throw new Error('Expected Cross-Cutting Heads Up ref toggle collapsed by default');
}}
ccTog.onclick();
const ccBody = ccHu.querySelector('.df-body');
if (ccBody.hidden || !textDump(ccBody).includes('export const legacy = 1;')) {{
  throw new Error('Cross-Cutting Heads Up deleted ref did not render diff');
}}

// 5. Persian localization on Heads Up ref toggle
const faPayload = JSON.parse(JSON.stringify(payload));
faPayload.lang = 'fa';
dataEl.textContent = JSON.stringify(faPayload);
appEl.children = [];
vm.runInNewContext(rawScript, sandbox);
const faHuTog = appEl.querySelector('.cc').querySelector('.ref-row').querySelector('.rf-trig');
if (!faHuTog || faHuTog.textContent !== '' || !String(faHuTog.getAttribute('aria-label') || '').includes('نمایش تغییرات')) {{
  throw new Error('Expected icon-only Heads Up diff toggle with localized Persian aria-label');
}}

console.log('INLINE_DIFF_HU_OK');
"""
        res = subprocess.run(["node", "-e", node_harness], capture_output=True, text=True)
        self.assertEqual(
            res.returncode,
            0,
            f"Node Heads Up inline diff check failed:\nSTDOUT:\n{res.stdout}\nSTDERR:\n{res.stderr}",
        )
        self.assertIn("INLINE_DIFF_HU_OK", res.stdout)

    def test_modified_line_pairing_and_syntax_highlighting_in_node(self):
        html = TEMPLATE_PATH.read_text(encoding="utf-8")
        # Light and Dark Pro syntax + modified-line tokens present in both :root and dark blocks
        light_block = html.split("@media(prefers-color-scheme:dark)")[0]
        dark_block = html.split("@media(prefers-color-scheme:dark)")[1].split(":root[data-theme=light]")[0]
        for tok in ("--mod:", "--sy-c:", "--sy-s:", "--sy-k:", "--sy-t:", "--sy-n:", "--sy-f:", "--sy-g:"):
            self.assertIn(tok, light_block)
            self.assertIn(tok, dark_block)

        script = extract_main_script(html)
        payload = valid_v3_payload()
        payload["slices"][0]["files"] = [
            {
                "path": "src/refresh.ts",
                "startLine": 1,
                "endLine": 20,
                "role": "TypeScript refresh logic",
                "summary": "Pairs modified lines and highlights TypeScript tokens.",
            },
            {
                "path": "scripts/worker.py",
                "startLine": 1,
                "endLine": 10,
                "role": "Python worker",
                "summary": "Highlights Python comments and keywords.",
            },
            {
                "path": "web/card.html",
                "startLine": 1,
                "endLine": 10,
                "role": "HTML card markup",
                "summary": "Highlights markup tags safely without innerHTML.",
            },
            {
                "path": "config/limits.json",
                "startLine": 1,
                "endLine": 10,
                "role": "JSON limits",
                "summary": "Highlights JSON keys, numbers, and booleans.",
            },
            {
                "path": "styles/card.css",
                "startLine": 1,
                "endLine": 10,
                "role": "Card styles",
                "summary": "Highlights CSS hex colors without misclassifying ID selectors.",
            },
            {
                "path": "ui/Badge.tsx",
                "startLine": 1,
                "endLine": 10,
                "role": "Badge TSX component",
                "summary": "Highlights JSX tags and template literals.",
            },
        ]
        payload["diffs"] = {
            "src/refresh.ts": {
                "status": "modified",
                "truncated": False,
                "hunks": [
                    {
                        "oldStart": 1,
                        "oldCount": 7,
                        "newStart": 1,
                        "newCount": 7,
                        "header": "@@ -1,7 +1,7 @@",
                        "lines": [
                            {"t": " ", "c": "// refresh handler"},
                            {"t": "-", "c": "        "},
                            {"t": "-", "c": "logger.info('start');"},
                            {"t": "-", "c": "const timeout: Promise<number> = 1000;"},
                            {"t": "+", "c": "        const traceId = nextId();"},
                            {"t": "+", "c": "const timeout: Promise<number> = 5000;"},
                            {"t": "-", "c": "completelyOldCall(1, 2);"},
                            {"t": "+", "c": "return true;"},
                        ],
                    }
                ],
            },
            "scripts/worker.py": {
                "status": "modified",
                "truncated": False,
                "hunks": [
                    {
                        "oldStart": 1,
                        "oldCount": 2,
                        "newStart": 1,
                        "newCount": 3,
                        "header": "@@ -1,2 +1,3 @@",
                        "lines": [
                            {"t": " ", "c": "# python comment"},
                            {"t": "+", "c": "def run_job(): return 42"},
                        ],
                    }
                ],
            },
            "web/card.html": {
                "status": "modified",
                "truncated": False,
                "hunks": [
                    {
                        "oldStart": 1,
                        "oldCount": 1,
                        "newStart": 1,
                        "newCount": 2,
                        "header": "@@ -1 +1,2 @@",
                        "lines": [
                            {"t": "+", "c": "<div class=\"x\">Don't &\"safe\"</div>"},
                        ],
                    }
                ],
            },
            "config/limits.json": {
                "status": "modified",
                "truncated": False,
                "hunks": [
                    {
                        "oldStart": 1,
                        "oldCount": 2,
                        "newStart": 1,
                        "newCount": 3,
                        "header": "@@ -1,2 +1,3 @@",
                        "lines": [
                            {"t": "-", "c": "  \"retries\": 3,"},
                            {"t": "+", "c": "  \"retries\": 5,"},
                            {"t": "+", "c": "  \"enabled\": true"},
                        ],
                    }
                ],
            },
            "styles/card.css": {
                "status": "modified",
                "truncated": False,
                "hunks": [
                    {
                        "oldStart": 1,
                        "oldCount": 2,
                        "newStart": 1,
                        "newCount": 2,
                        "header": "@@ -1,2 +1,2 @@",
                        "lines": [
                            {"t": "+", "c": "/* block */ #facade { color: #ff00aa; }"},
                        ],
                    }
                ],
            },
            "ui/Badge.tsx": {
                "status": "modified",
                "truncated": False,
                "hunks": [
                    {
                        "oldStart": 1,
                        "oldCount": 1,
                        "newStart": 1,
                        "newCount": 2,
                        "header": "@@ -1 +1,2 @@",
                        "lines": [
                            {"t": "+", "c": "return <span title={`hi`}>{renderBadge()}</span>;"},
                        ],
                    }
                ],
            },
        }

        node_harness = f"""
const vm = require('vm');
const payload = {json.dumps(payload)};
{NODE_DOM_PREAMBLE}
dataEl.textContent = JSON.stringify(payload);

const rawScript = {json.dumps(script)};
vm.runInNewContext(rawScript, sandbox);

const files = appEl.querySelectorAll('.slice')[0].querySelectorAll('ul.chk')[0].querySelectorAll('li');

// 1. TypeScript file: modified pairing + blank line NOT paired + pure +/- + syntax tokens
files[0].querySelector('.rf-trig').onclick();
const tsRows = files[0].querySelector('.df-body').querySelectorAll('.df-r').filter(r => !r.className.includes('hk'));
const sigOf = r => r.querySelector('.df-sg').textContent;

const modRows = tsRows.filter(r => r.className.includes('mod'));
if (modRows.length !== 2) throw new Error('Expected 2 paired modified rows (~), got ' + modRows.length);
if (modRows.some(r => sigOf(r) !== '~')) throw new Error('Modified rows must have ~ gutter indicator');

const oldMod = modRows[0], newMod = modRows[1];
const hd = oldMod.querySelector('.df-hd'), ha = newMod.querySelector('.df-ha');
if (!hd || !hd.textContent.includes('1000')) throw new Error('Expected intra-line deleted span around 1000');
if (!ha || !ha.textContent.includes('5000')) throw new Error('Expected intra-line added span around 5000');
if (oldMod.querySelector('.df-cd').children.map(c => c.textContent).join('') !== 'const timeout: Promise<number> = 1000;') {{
  throw new Error('Modified old line text integrity mismatch');
}}

// Unpaired lines remain '-' and '+' (including whitespace-only indented line)
const pureDels = tsRows.filter(r => !r.className.includes('mod') && sigOf(r) === '-');
const pureAdds = tsRows.filter(r => !r.className.includes('mod') && sigOf(r) === '+');
if (pureDels.length !== 3 || pureAdds.length !== 2) {{
  throw new Error('Expected 3 pure deletions and 2 pure additions, got ' + pureDels.length + '/' + pureAdds.length);
}}

// Syntax tokens in TS: comment, keyword, type, string, number, function call
const tsBody = files[0].querySelector('.df-body');
if (!tsBody.querySelector('.sy-c') || !tsBody.querySelector('.sy-k') || !tsBody.querySelector('.sy-t') || !tsBody.querySelector('.sy-s') || !tsBody.querySelector('.sy-n') || !tsBody.querySelector('.sy-f')) {{
  throw new Error('Missing expected TypeScript syntax highlight classes');
}}

// 2. Python file: '#' comment and 'def' keyword
files[1].querySelector('.rf-trig').onclick();
const pyBody = files[1].querySelector('.df-body');
if (!pyBody.querySelector('.sy-c') || !pyBody.querySelector('.sy-c').textContent.includes('# python comment')) {{
  throw new Error('Expected Python # comment highlighted as .sy-c');
}}
if (!pyBody.querySelector('.sy-k') || pyBody.querySelector('.sy-k').textContent !== 'def') {{
  throw new Error('Expected Python def keyword highlighted as .sy-k');
}}

// 3. HTML file: markup tag .sy-g (including closing tag despite Don't apostrophe) and safe textContent
files[2].querySelector('.rf-trig').onclick();
const htmlBody = files[2].querySelector('.df-body');
const htmlTags = htmlBody.querySelectorAll('.sy-g').map(el => el.textContent);
if (!htmlTags.includes('<div') || !htmlTags.includes('</div')) {{
  throw new Error('Expected both opening and closing HTML tags highlighted despite apostrophe: ' + JSON.stringify(htmlTags));
}}
const htmlLineText = rawText(htmlBody.querySelectorAll('.df-cd')[1]);
if (htmlLineText !== '<div class="x">Don\\'t &"safe"</div>') {{
  throw new Error('HTML line textContent corrupted: ' + htmlLineText);
}}

// 4. JSON file: paired modified line + JSON number & boolean highlight
files[3].querySelector('.rf-trig').onclick();
const jsonBody = files[3].querySelector('.df-body');
const jsonMod = jsonBody.querySelectorAll('.df-r').filter(r => r.className.includes('mod'));
if (jsonMod.length !== 2) throw new Error('Expected paired modified JSON lines');
if (!jsonBody.querySelector('.sy-n')) throw new Error('Expected JSON number highlight .sy-n');
if (!jsonBody.querySelector('.sy-k') || jsonBody.querySelector('.sy-k').textContent !== 'true') {{
  throw new Error('Expected JSON boolean true highlighted as .sy-k');
}}

// 5. CSS file: block comment .sy-c, #facade selector NOT .sy-n, #ff00aa IS .sy-n
files[4].querySelector('.rf-trig').onclick();
const cssBody = files[4].querySelector('.df-body');
if (!cssBody.querySelector('.sy-c') || !cssBody.querySelector('.sy-c').textContent.includes('/* block */')) {{
  throw new Error('Expected CSS block comment highlighted as .sy-c');
}}
const cssNums = cssBody.querySelectorAll('.sy-n').map(el => el.textContent);
if (cssNums.includes('#facade') || !cssNums.includes('#ff00aa')) {{
  throw new Error('CSS hex highlight mismatch: ' + JSON.stringify(cssNums));
}}

// 6. TSX file: JSX <span / </span tags .sy-g, template literal .sy-s, function call .sy-f
files[5].querySelector('.rf-trig').onclick();
const tsxBody = files[5].querySelector('.df-body');
const tsxTags = tsxBody.querySelectorAll('.sy-g').map(el => el.textContent);
if (!tsxTags.includes('<span') || !tsxTags.includes('</span')) {{
  throw new Error('Expected TSX JSX tags highlighted as .sy-g: ' + JSON.stringify(tsxTags));
}}
if (!tsxBody.querySelector('.sy-s') || tsxBody.querySelector('.sy-s').textContent !== '`hi`') {{
  throw new Error('Expected TSX template literal highlighted as .sy-s');
}}
if (!tsxBody.querySelector('.sy-f') || tsxBody.querySelector('.sy-f').textContent !== 'renderBadge') {{
  throw new Error('Expected TSX call highlighted as .sy-f');
}}

console.log('MOD_SYNTAX_OK');
"""
        res = subprocess.run(["node", "-e", node_harness], capture_output=True, text=True)
        self.assertEqual(
            res.returncode,
            0,
            f"Node modified/syntax check failed:\nSTDOUT:\n{res.stdout}\nSTDERR:\n{res.stderr}",
        )
        self.assertIn("MOD_SYNTAX_OK", res.stdout)

    def test_unified_split_diff_view_and_wide_layout_in_node(self):
        html = TEMPLATE_PATH.read_text(encoding="utf-8")
        css = re.search(r"<style>(.*?)</style>", html, re.DOTALL).group(1)
        self.assertRegex(
            css,
            r"@media\(min-width:961px\)\{html\.dv-split \.wrap\{max-width:min\(1280px,calc\(100vw - 32px\)\)\}\}",
        )
        self.assertRegex(css, r"p\{[^}]*max-width:70ch")
        self.assertIn(".df-spl{", css)
        self.assertRegex(css, r"\.df-pane\{[^}]*overflow-x:auto")
        self.assertIn("html.dv-split .wrap{max-width:780px}", css)
        self.assertIn("rw-diff-view", html.split("</head>")[0])
        self.assertNotIn("border-right", css)
        self.assertNotIn("border-left", css)

        script = extract_main_script(html)
        payload = valid_v3_payload()
        payload["lang"] = "fa"
        payload["slices"][0]["files"] = [
            {
                "path": "src/auth/token.ts",
                "startLine": 1,
                "endLine": 25,
                "role": "Token service",
                "summary": "Handles refresh and eviction.",
            }
        ]
        payload["slices"][0]["headsUp"] = [
            {
                "title": "Race condition check",
                "body": "Ensure lock wraps retry.",
                "refs": [{"path": "src/auth/token.ts", "startLine": 1, "endLine": 25}],
            }
        ]
        payload["diffs"] = {
            "src/auth/token.ts": {
                "status": "modified",
                "truncated": False,
                "hunks": [
                    {
                        "oldStart": 1,
                        "oldCount": 4,
                        "newStart": 1,
                        "newCount": 4,
                        "header": "@@ -1,4 +1,4 @@",
                        "lines": [
                            {"t": " ", "c": "const lock = getLock();"},
                            {"t": "-", "c": "const ttl = 1000;"},
                            {"t": "+", "c": "const ttl = 5000;"},
                            {"t": "-", "c": "legacyDrop();"},
                            {"t": "+", "c": "auditLog();"},
                            {"t": "+", "c": "emitMetric();"},
                        ],
                    }
                ],
            }
        }

        node_harness = f"""
const vm = require('vm');
const payload = {json.dumps(payload)};
{NODE_DOM_PREAMBLE}
dataEl.textContent = JSON.stringify(payload);

const rawScript = {json.dumps(script)};
vm.runInNewContext(rawScript, sandbox);

// 1. Default view is unified
if (sandbox.document.documentElement.classList.contains('dv-split')) {{
  throw new Error('Expected dv-split class to be absent in default unified mode');
}}
const hdrDvBtns = appEl.querySelector('.hdr').querySelectorAll('.dv-btn');
if (hdrDvBtns.length !== 2) throw new Error('Expected 2 header diff view buttons, got ' + hdrDvBtns.length);
if (hdrDvBtns[0].getAttribute('aria-pressed') !== 'true' || hdrDvBtns[1].getAttribute('aria-pressed') !== 'false') {{
  throw new Error('Expected Unified active by default');
}}

// Open slice file diff and Heads Up ref diff in unified mode
const fileLi = appEl.querySelectorAll('.slice')[0].querySelectorAll('ul.chk')[0].querySelectorAll('li')[0];
fileLi.querySelector('.rf-trig').onclick();
const huTog = appEl.querySelectorAll('.slice')[0].querySelectorAll('.hu-item')[0].querySelector('.rf-trig');
huTog.onclick();

const fileBody = fileLi.querySelector('.df-body');
const huBody = appEl.querySelectorAll('.slice')[0].querySelectorAll('.hu-item')[0].querySelector('.df-body');
if (fileBody.querySelector('.df-spl') || huBody.querySelector('.df-spl')) {{
  throw new Error('Unified mode must not render .df-spl split panes');
}}

// 2. Click Split toggle inside file diff bar -> syncs header, Heads Up, localStorage, and html.dv-split
const fileSplitBtn = fileBody.querySelectorAll('.dv-btn').find(b => b.getAttribute('data-dv') === 'split');
if (!fileSplitBtn) throw new Error('Expected Split button inside diff toolbar');
fileSplitBtn.onclick();

if (storage.get('rw-diff-view') !== 'split') throw new Error('Expected localStorage rw-diff-view=split');
if (!sandbox.document.documentElement.classList.contains('dv-split')) throw new Error('Expected html.dv-split active');
const allDvBtns = appEl.querySelectorAll('.dv-btn');
if (allDvBtns.some(b => b.getAttribute('aria-pressed') !== String(b.getAttribute('data-dv') === 'split'))) {{
  throw new Error('Expected all Unified/Split controls to stay synced');
}}

// Both file diff and Heads Up diff switched to Split with LTR isolation
const spl = fileBody.querySelector('.df-spl');
if (!spl || spl.getAttribute('dir') !== 'ltr') throw new Error('Expected LTR .df-spl in file diff');
if (!huBody.querySelector('.df-spl')) throw new Error('Expected Heads Up diff synced to Split view');

// Verify 1:1 row alignment across old and new panes: hk, ctx, mod, del+emp, emp+add, emp+add (6 rows each)
const oldPane = spl.querySelector('.df-pane.old');
const newPane = spl.querySelector('.df-pane.new');
const oRows = oldPane.querySelectorAll('.df-r');
const nRows = newPane.querySelectorAll('.df-r');
if (oRows.length !== 6 || nRows.length !== 6) {{
  throw new Error('Expected 6 aligned rows per pane, got ' + oRows.length + ' vs ' + nRows.length);
}}
if (!oRows[0].className.includes('hk') || !nRows[0].className.includes('hk')) throw new Error('Row 0 must be hunk header on both sides');
if (oRows[1].querySelector('.df-sg').textContent !== ' ' || nRows[1].querySelector('.df-sg').textContent !== ' ') throw new Error('Row 1 must be ctx on both sides');
if (!oRows[2].className.includes('mod') || !nRows[2].className.includes('mod')) throw new Error('Row 2 must be paired mod on both sides');
if (!oRows[2].querySelector('.df-hd') || !nRows[2].querySelector('.df-ha')) throw new Error('Row 2 must preserve intra-line highlights');
if (!oRows[3].className.includes('del') || !nRows[3].className.includes('emp')) throw new Error('Row 3 must pair del with emp spacer');
if (!oRows[4].className.includes('emp') || !nRows[4].className.includes('add')) throw new Error('Row 4 must pair emp spacer with add');
if (!oRows[5].className.includes('emp') || !nRows[5].className.includes('add')) throw new Error('Row 5 must pair emp spacer with add');

// 3. Reload simulation with rw-diff-view=split persisted
const appEl2 = makeEl('div');
appEl2.id = 'app';
const sandbox2 = Object.assign({{}}, sandbox, {{
  document: Object.assign({{}}, sandbox.document, {{
    documentElement: makeEl('html'),
    getElementById: (id) => id === 'walkthrough-data' ? dataEl : id === 'app' ? appEl2 : null,
    querySelectorAll: (sel) => appEl2.querySelectorAll(sel),
  }}),
}});
vm.runInNewContext(rawScript, sandbox2);

if (!sandbox2.document.documentElement.classList.contains('dv-split')) {{
  throw new Error('Expected html.dv-split restored from localStorage on reload');
}}
const fileLi2 = appEl2.querySelectorAll('.slice')[0].querySelectorAll('ul.chk')[0].querySelectorAll('li')[0];
fileLi2.querySelector('.rf-trig').onclick();
if (!fileLi2.querySelector('.df-body').querySelector('.df-spl')) {{
  throw new Error('Expected newly opened diff after reload to render in persisted Split mode');
}}

// Switch back to unified via header
appEl2.querySelector('.hdr').querySelectorAll('.dv-btn')[0].onclick();
if (storage.get('rw-diff-view') !== 'unified' || sandbox2.document.documentElement.classList.contains('dv-split')) {{
  throw new Error('Expected switching back to unified to clear dv-split and persist preference');
}}
if (fileLi2.querySelector('.df-body').querySelector('.df-spl')) {{
  throw new Error('Expected switching back to unified to re-render diff without .df-spl');
}}

console.log('SPLIT_VIEW_OK');
"""
        res = subprocess.run(["node", "-e", node_harness], capture_output=True, text=True)
        self.assertEqual(
            res.returncode,
            0,
            f"Node split-view check failed:\nSTDOUT:\n{res.stdout}\nSTDERR:\n{res.stderr}",
        )
        self.assertIn("SPLIT_VIEW_OK", res.stdout)

    def test_sticky_diff_bar_and_header_collapse_in_node(self):
        css = re.search(r"<style>(.*?)</style>", self.content, re.DOTALL).group(1)
        self.assertNotRegex(css, r"\.df-body\{[^}]*overflow\s*:\s*hidden")
        self.assertRegex(css, r"\.df-body\{[^}]*overflow-x\s*:\s*clip")
        self.assertRegex(
            css,
            r"\.df-bar\{[^}]*position\s*:\s*sticky[^}]*top\s*:\s*calc\(var\(--gl-h,\s*0px\)\s*\+\s*var\(--sl-h,\s*66px\)\)",
        )
        self.assertRegex(css, r"\.df-col\{")
        pb = "\n".join(re.findall(r"@media print\{(.*)\}", css))
        self.assertIn(".df-col", pb)

        script = extract_main_script(self.content)
        payload = valid_v3_payload()
        payload["slices"][0]["files"][0]["endLine"] = 10
        payload["slices"][0]["headsUp"] = [
            {
                "title": "Race condition check",
                "body": "Ensure lock wraps retry.",
                "refs": [{"path": "src/auth/token.ts", "startLine": 1, "endLine": 10}],
            }
        ]
        payload["diffs"] = {
            "src/auth/token.ts": {
                "status": "modified",
                "truncated": False,
                "hunks": [
                    {
                        "oldStart": 1,
                        "oldCount": 3,
                        "newStart": 1,
                        "newCount": 3,
                        "header": "@@ -1,3 +1,3 @@",
                        "lines": [
                            {"t": " ", "c": "const lock = getLock();"},
                            {"t": "-", "c": "const ttl = 1000;"},
                            {"t": "+", "c": "const ttl = 5000;"},
                        ],
                    },
                    {
                        "oldStart": 40,
                        "oldCount": 2,
                        "newStart": 40,
                        "newCount": 2,
                        "header": "@@ -40,2 +40,2 @@",
                        "lines": [
                            {"t": "-", "c": "oldCall();"},
                            {"t": "+", "c": "newCall();"},
                        ],
                    },
                ],
            }
        }

        node_harness = f"""
const vm = require('vm');
const payload = {json.dumps(payload)};
{NODE_DOM_PREAMBLE}
dataEl.textContent = JSON.stringify(payload);
vm.runInNewContext({json.dumps(script)}, sandbox);

const slCard = appEl.querySelectorAll('.slice')[0];
const slHdr = slCard.querySelector('.sl-h');
const slTog = slCard.querySelector('.sl-tog');
const glStrip = appEl.querySelector('.gl-strip');
if (!glStrip) throw new Error('Expected .gl-strip');

// 1. Expanding slice syncs --sl-h and --gl-h, and resize updates them
glStrip.offsetHeight = 32;
slHdr.offsetHeight = 72;
slTog.onclick();
if (appEl.style['--gl-h'] !== '32px') {{
  throw new Error('Expected --gl-h=32px on slice open, got ' + appEl.style['--gl-h']);
}}
if (slCard.style['--sl-h'] !== '72px') {{
  throw new Error('Expected --sl-h=72px on slice open, got ' + slCard.style['--sl-h']);
}}
glStrip.offsetHeight = 36;
slHdr.offsetHeight = 84;
sandbox._emit('resize');
if (appEl.style['--gl-h'] !== '36px') {{
  throw new Error('Expected --gl-h=36px on resize, got ' + appEl.style['--gl-h']);
}}
if (slCard.style['--sl-h'] !== '84px') {{
  throw new Error('Expected --sl-h=84px on resize, got ' + slCard.style['--sl-h']);
}}

// 2. Open slice file diff -> .df-bar has .df-col collapse button + .actions
const fileLi = slCard.querySelectorAll('ul.chk')[0].querySelectorAll('li')[0];
const fileTog = fileLi.querySelector('.rf-trig');
const fileBody = fileLi.querySelector('.df-body');
const anchorRow = fileLi.querySelector('.role-row');
fileTog.onclick();

const colBtn = fileBody.querySelector('.df-bar').querySelector('button.df-col');
if (!colBtn) throw new Error('Expected button.df-col inside .df-bar');
if (!textDump(colBtn).includes('src/auth/token.ts')) {{
  throw new Error('Expected file path inside .df-col, got: ' + textDump(colBtn));
}}

// 3. Collapse while anchor row is still visible below .sl-h -> no scroll jump
slHdr._rect = {{ top: 0, bottom: 84 }};
anchorRow._rect = {{ top: 120, bottom: 148 }};
sandbox.scrollY = 400;
_scrollCalls.length = 0;
colBtn.onclick();
if (!fileBody.hidden || fileTog.getAttribute('aria-expanded') !== 'false') {{
  throw new Error('Expected clicking .df-col to collapse file diff and reset aria-expanded');
}}
if (_scrollCalls.length !== 0) {{
  throw new Error('Expected no scroll when anchor row is below .sl-h, got ' + JSON.stringify(_scrollCalls));
}}

// 4. Re-open, toggle full file diff and Split, verify --sl-h re-syncs, scroll past anchor, then collapse via .df-col
fileTog.onclick();
fileBody.querySelector('.df-btn').onclick();
slHdr.offsetHeight = 68;
fileBody.querySelectorAll('.dv-btn').find(b => b.getAttribute('data-dv') === 'split').onclick();
if (slCard.style['--sl-h'] !== '68px') {{
  throw new Error('Expected --sl-h=68px after Split layout switch, got ' + slCard.style['--sl-h']);
}}
const colBtnAfter = fileBody.querySelector('.df-bar').querySelector('button.df-col');
if (!colBtnAfter) throw new Error('Expected .df-col to survive Show full file diff and Split switch');

anchorRow._rect = {{ top: -300, bottom: -272 }};
sandbox.scrollY = 1000;
_scrollCalls.length = 0;
colBtnAfter.onclick();
if (!fileBody.hidden || fileTog.getAttribute('aria-expanded') !== 'false') {{
  throw new Error('Expected .df-col collapse to work after full-diff and split toggles');
}}
if (_scrollCalls.length !== 1 || _scrollCalls[0] !== 608) {{
  throw new Error('Expected scrollTo(608) to restore anchor below .sl-h, got ' + JSON.stringify(_scrollCalls));
}}

// 5. Heads Up ref diff collapses via .df-col and restores scroll when .ref-row scrolled above .sl-h
const huItem = slCard.querySelectorAll('.hu-item')[0];
const huRefRow = huItem.querySelector('.ref-row');
const huTog = huRefRow.querySelector('.rf-trig');
const huBody = huItem.querySelector('.df-body');
huTog.onclick();
const huColBtn = huBody.querySelector('.df-bar').querySelector('button.df-col');
if (!huColBtn) throw new Error('Expected .df-col in Heads Up diff panel');
huRefRow._rect = {{ top: -150, bottom: -120 }};
sandbox.scrollY = 800;
_scrollCalls.length = 0;
huColBtn.onclick();
if (!huBody.hidden || huTog.getAttribute('aria-expanded') !== 'false') {{
  throw new Error('Expected .df-col to collapse Heads Up diff and clear aria-expanded');
}}
if (_scrollCalls.length !== 1 || _scrollCalls[0] !== 558) {{
  throw new Error('Expected scrollTo(558) for Heads Up anchor restore, got ' + JSON.stringify(_scrollCalls));
}}

console.log('STICKY_COLLAPSE_OK');
"""
        res = subprocess.run(["node", "-e", node_harness], capture_output=True, text=True)
        self.assertEqual(
            res.returncode,
            0,
            f"Node sticky/collapse check failed:\nSTDOUT:\n{res.stdout}\nSTDERR:\n{res.stderr}",
        )
        self.assertIn("STICKY_COLLAPSE_OK", res.stdout)

    def test_icon_only_diff_pill_toggle_in_node(self):
        script = extract_main_script(self.content)
        payload = valid_v3_payload()
        payload["slices"][0]["headsUp"] = [
            {
                "title": "Multi-ref check",
                "body": "Check both refs.",
                "refs": [
                    {"path": "src/auth/token.ts", "startLine": 1, "endLine": 10},
                    {"path": "src/auth/other.ts", "startLine": 1, "endLine": 5},
                ],
            }
        ]
        payload["crossCutting"] = {
            "headsUp": [
                {
                    "title": "Shared helper",
                    "body": "Verify shared helper.",
                    "refs": [{"path": "src/auth/token.ts", "startLine": 1, "endLine": 10}],
                }
            ]
        }
        payload["diffs"] = {
            "src/auth/token.ts": {
                "status": "modified",
                "truncated": False,
                "hunks": [
                    {
                        "oldStart": 1,
                        "oldCount": 2,
                        "newStart": 1,
                        "newCount": 2,
                        "header": "@@ -1,2 +1,2 @@",
                        "lines": [{"t": "-", "c": "a = 1;"}, {"t": "+", "c": "a = 2;"}],
                    }
                ],
            },
            "src/auth/other.ts": {
                "status": "modified",
                "truncated": False,
                "hunks": [
                    {
                        "oldStart": 1,
                        "oldCount": 1,
                        "newStart": 1,
                        "newCount": 1,
                        "header": "@@ -1,1 +1,1 @@",
                        "lines": [{"t": "+", "c": "export const x = 1;"}],
                    }
                ],
            },
        }

        node_harness = f"""
const vm = require('vm');
const payload = {json.dumps(payload)};
{NODE_DOM_PREAMBLE}
dataEl.textContent = JSON.stringify(payload);
vm.runInNewContext({json.dumps(script)}, sandbox);

// 1. Slice file .ref-pill has primary .rf-trig button + secondary .ed-btn and .cp-btn
const fileLi = appEl.querySelectorAll('.slice')[0].querySelectorAll('ul.chk')[0].querySelectorAll('li')[0];
const filePill = fileLi.querySelector('.ref-pill');
const fileTrig = filePill && filePill.querySelector('button.rf-trig');
const fileEd = filePill && filePill.querySelector('a.ed-btn');
const fileCp = filePill && filePill.querySelector('button.cp-btn');
const fileBody = fileLi.querySelector('.df-body');
if (!filePill || !fileTrig || !fileEd || !fileCp) {{
  throw new Error('Expected .rf-trig, .ed-btn, and .cp-btn inside slice file .ref-pill');
}}
if (filePill.querySelector('.df-tog') || filePill.querySelector('a.rl')) {{
  throw new Error('Did not expect legacy .df-tog or a.rl inside flipped .ref-pill');
}}
const trigIdx = filePill.children.indexOf(fileTrig), edIdx = filePill.children.indexOf(fileEd), cpIdx = filePill.children.indexOf(fileCp);
if (trigIdx !== 0 || edIdx <= trigIdx || cpIdx !== edIdx + 1) {{
  throw new Error('Expected .rf-trig followed by .ed-btn and .cp-btn inside .ref-pill');
}}
if (!textDump(fileTrig).includes('token.ts:1-80')) {{
  throw new Error('Expected filename and line range inside .rf-trig, got ' + textDump(fileTrig));
}}
if (!String(fileTrig.getAttribute('aria-label') || '').startsWith('Inline Diff: src/auth/token.ts') || fileTrig.getAttribute('title') !== fileTrig.getAttribute('aria-label')) {{
  throw new Error('Expected localized title and aria-label on .rf-trig, got ' + fileTrig.getAttribute('aria-label'));
}}
if (fileTrig.getAttribute('aria-controls') !== fileBody.getAttribute('id')) {{
  throw new Error('Expected .rf-trig aria-controls to match .df-body id');
}}
if (fileEd.hidden || !String(fileEd.getAttribute('href') || '').startsWith('vscode://file')) {{
  throw new Error('Expected visible .ed-btn with vscode:// href, got ' + (fileEd && fileEd.getAttribute('href')));
}}
if (filePill.className.includes('open')) {{
  throw new Error('Expected .ref-pill not highlighted when diff is closed');
}}

// 2. Opening file diff via .rf-trig highlights .ref-pill; switching editor updates .ed-btn & hides in Copy Only; .df-col clears highlight
fileTrig.onclick();
if (!filePill.className.includes('open') || fileTrig.getAttribute('aria-expanded') !== 'true' || fileBody.hidden) {{
  throw new Error('Expected .ref-pill.open highlight and expanded diff when .rf-trig clicked');
}}
const edSel = appEl.querySelector('.ed-sel');
edSel.value = 'cursor';
edSel.onchange();
if (!filePill.querySelector('button.rf-trig') || !filePill.querySelector('button.cp-btn') || !filePill.className.includes('open') || fileTrig.getAttribute('aria-expanded') !== 'true') {{
  throw new Error('Expected updLinks() to preserve .rf-trig, .cp-btn, aria-expanded, and .open highlight');
}}
if (fileEd.hidden || !String(fileEd.getAttribute('href') || '').startsWith('cursor://file')) {{
  throw new Error('Expected updLinks() to update .ed-btn href to cursor://');
}}
edSel.value = 'copy';
edSel.onchange();
if (!fileEd.hidden || fileEd.getAttribute('href') !== null) {{
  throw new Error('Expected .ed-btn hidden and href cleared in Copy Only mode');
}}
fileTrig.onclick();
if (filePill.className.includes('open') || fileTrig.getAttribute('aria-expanded') !== 'false' || !fileBody.hidden) {{
  throw new Error('Expected .rf-trig click in Copy Only mode to collapse diff and clear highlight');
}}
fileTrig.onclick();
if (!filePill.className.includes('open') || fileTrig.getAttribute('aria-expanded') !== 'true') {{
  throw new Error('Expected .rf-trig click in Copy Only mode to re-open diff');
}}
fileLi.querySelector('.df-body').querySelector('.df-col').onclick();
if (filePill.className.includes('open') || fileTrig.getAttribute('aria-expanded') !== 'false') {{
  throw new Error('Expected .df-col collapse to clear .ref-pill.open highlight');
}}

// 3. Heads Up multi-ref .ref-pills use .rf-trig and switch highlight cleanly
const huItem = appEl.querySelectorAll('.slice')[0].querySelectorAll('.hu-item')[0];
const huPills = huItem.querySelector('.ref-row').querySelectorAll('.ref-pill');
const huBody = huItem.querySelector('.df-body');
if (huPills.length !== 2 || huPills.some(p => !p.querySelector('button.rf-trig') || !p.querySelector('a.ed-btn') || !p.querySelector('button.cp-btn') || p.querySelector('button.rf-trig').getAttribute('aria-controls') !== huBody.getAttribute('id'))) {{
  throw new Error('Expected .rf-trig, .ed-btn, and .cp-btn inside every Heads Up .ref-pill');
}}
huPills[0].querySelector('button.rf-trig').onclick();
if (!huPills[0].className.includes('open') || huPills[1].className.includes('open')) {{
  throw new Error('Expected ref 0 .ref-pill highlighted and ref 1 unhighlighted');
}}
huPills[1].querySelector('button.rf-trig').onclick();
if (huPills[0].className.includes('open') || !huPills[1].className.includes('open')) {{
  throw new Error('Expected highlight to transfer from ref 0 pill to ref 1 pill');
}}
huItem.querySelector('.df-body').querySelector('.df-col').onclick();
if (huPills[1].className.includes('open')) {{
  throw new Error('Expected .df-col collapse to clear Heads Up .ref-pill highlight');
}}

// 4. Cross-Cutting Heads Up .ref-pill also uses .rf-trig and highlights when open
const ccPill = appEl.querySelector('.cc').querySelector('.ref-pill');
const ccTrig = ccPill && ccPill.querySelector('button.rf-trig');
if (!ccTrig) throw new Error('Expected .rf-trig inside Cross-Cutting .ref-pill');
ccTrig.onclick();
if (!ccPill.className.includes('open')) throw new Error('Expected Cross-Cutting .ref-pill.open highlight');
ccTrig.onclick();
if (ccPill.className.includes('open')) throw new Error('Expected Cross-Cutting .ref-pill highlight cleared on toggle');

// 5. RTL (fa) preserves .rf-trig, .ed-btn, .cp-btn localization, aria-controls, and .open highlight
const faPayload = JSON.parse(JSON.stringify(payload));
faPayload.lang = 'fa';
dataEl.textContent = JSON.stringify(faPayload);
appEl.children = [];
vm.runInNewContext({json.dumps(script)}, sandbox);
if (sandbox.document.documentElement.dir !== 'rtl') throw new Error('Expected RTL dir for fa');
const faHuPills = appEl.querySelectorAll('.slice')[0].querySelectorAll('.hu-item')[0].querySelector('.ref-row').querySelectorAll('.ref-pill');
const faHuBody = appEl.querySelectorAll('.slice')[0].querySelectorAll('.hu-item')[0].querySelector('.df-body');
const faT0 = faHuPills[0].querySelector('button.rf-trig');
const faEd0 = faHuPills[0].querySelector('a.ed-btn');
if (!String(faT0.getAttribute('aria-label') || '').includes('نمایش تغییرات') || faT0.getAttribute('title') !== faT0.getAttribute('aria-label') || faT0.getAttribute('aria-controls') !== faHuBody.getAttribute('id')) {{
  throw new Error('Expected RTL .rf-trig attributes');
}}
if (!faEd0 || !String(faEd0.getAttribute('aria-label') || '').includes('باز کردن در IDE')) {{
  throw new Error('Expected RTL .ed-btn localized aria-label');
}}
faT0.onclick();
if (!faHuPills[0].className.includes('open')) throw new Error('Expected RTL .ref-pill.open highlight');
faHuPills[1].querySelector('button.rf-trig').onclick();
if (faHuPills[0].className.includes('open') || !faHuPills[1].className.includes('open')) {{
  throw new Error('Expected RTL .ref-pill highlight switch');
}}

console.log('ICON_PILL_OK');
"""
        res = subprocess.run(["node", "-e", node_harness], capture_output=True, text=True)
        self.assertEqual(
            res.returncode,
            0,
            f"Node icon-only pill check failed:\nSTDOUT:\n{res.stdout}\nSTDERR:\n{res.stderr}",
        )
        self.assertIn("ICON_PILL_OK", res.stdout)

    def test_auto_unified_for_single_sided_diffs_in_node(self):
        script = extract_main_script(self.content)
        payload = valid_v3_payload()
        payload["slices"][0]["files"] = [
            {
                "path": "src/auth/token.ts",
                "startLine": 1,
                "endLine": 10,
                "role": "Token service",
                "summary": "Updates token check.",
            },
            {
                "path": "src/auth/fresh.ts",
                "startLine": 1,
                "endLine": 4,
                "status": "added",
                "role": "New helper",
                "summary": "Adds helper.",
            },
            {
                "path": "src/auth/legacy.ts",
                "startLine": 1,
                "endLine": 4,
                "status": "deleted",
                "role": "Old helper",
                "summary": "Removes helper.",
            },
        ]
        payload["diffs"] = {
            "src/auth/token.ts": {
                "status": "modified",
                "truncated": False,
                "hunks": [
                    {
                        "oldStart": 1,
                        "oldCount": 2,
                        "newStart": 1,
                        "newCount": 2,
                        "header": "@@ -1,2 +1,2 @@",
                        "lines": [{"t": "-", "c": "const a = 1;"}, {"t": "+", "c": "const a = 2;"}],
                    }
                ],
            },
            "src/auth/fresh.ts": {
                "status": "added",
                "truncated": False,
                "hunks": [
                    {
                        "oldStart": 0,
                        "oldCount": 0,
                        "newStart": 1,
                        "newCount": 2,
                        "header": "@@ -0,0 +1,2 @@",
                        "lines": [{"t": "+", "c": "export const fresh = 1;"}],
                    }
                ],
            },
            "src/auth/legacy.ts": {
                "status": "deleted",
                "truncated": False,
                "hunks": [
                    {
                        "oldStart": 1,
                        "oldCount": 2,
                        "newStart": 0,
                        "newCount": 0,
                        "header": "@@ -1,2 +0,0 @@",
                        "lines": [{"t": "-", "c": "export const old = 1;"}],
                    }
                ],
            },
        }

        node_harness = f"""
const vm = require('vm');
const payload = {json.dumps(payload)};
{NODE_DOM_PREAMBLE}
storage.set('rw-diff-view', 'split');
dataEl.textContent = JSON.stringify(payload);
vm.runInNewContext({json.dumps(script)}, sandbox);

// 1. Global Split preference is active on html
if (!sandbox.document.documentElement.classList.contains('dv-split')) {{
  throw new Error('Expected dv-split active on documentElement');
}}

const files = appEl.querySelectorAll('.slice')[0].querySelectorAll('ul.chk')[0].querySelectorAll('li');
// Open modified, added, and deleted files while Split is active
files.forEach(li => li.querySelector('.rf-trig').onclick());

const modBody = files[0].querySelector('.df-body');
const addBody = files[1].querySelector('.df-body');
const delBody = files[2].querySelector('.df-body');

// 2. Modified file uses Split (.df-spl) with enabled Split button pressed
if (!modBody.querySelector('.df-spl') || modBody.querySelector('.df-scroll')) {{
  throw new Error('Modified file should render Split view when Split is active');
}}
const modBtns = modBody.querySelector('.df-bar').querySelectorAll('.dv-btn');
if (modBtns[1].disabled || modBtns[1].getAttribute('aria-pressed') !== 'true') {{
  throw new Error('Modified file Split button must be enabled and pressed');
}}

// 3. Added and deleted files force Unified (.df-scroll), keep rw-diff-view='split' & dv-split, disable Split with tooltip, and show badge
for (const [label, body, expectedBadge] of [['added', addBody, 'Added'], ['deleted', delBody, 'Deleted']]) {{
  if (body.querySelector('.df-spl') || !body.querySelector('.df-scroll')) {{
    throw new Error(label + ' file must force Unified (.df-scroll) even when Split is active');
  }}
  const bar = body.querySelector('.df-bar');
  const badge = bar.querySelector('.df-badge');
  if (!badge || badge.textContent !== expectedBadge) {{
    throw new Error(label + ' file missing ' + expectedBadge + ' badge in .df-bar');
  }}
  const btns = bar.querySelectorAll('.dv-btn');
  if (btns[0].getAttribute('aria-pressed') !== 'true' || !btns[1].disabled || btns[1].getAttribute('aria-disabled') !== 'true' || btns[1].getAttribute('aria-pressed') !== 'false') {{
    throw new Error(label + ' file must keep Unified pressed and Split disabled');
  }}
  if (!btns[1].getAttribute('title')) {{
    throw new Error(label + ' disabled Split button must carry localized explanation tooltip');
  }}
  btns[0].onclick();
  btns[1].onclick();
}}
if (storage.get('rw-diff-view') !== 'split' || !sandbox.document.documentElement.classList.contains('dv-split')) {{
  throw new Error('Auto-Unified for single-sided files must not mutate rw-diff-view or dv-split');
}}

// 4. Switching global layout to Unified and back to Split preserves single-sided Unified + disabled Split
const hdrBtns = appEl.querySelector('.hdr').querySelectorAll('.dv-btn');
hdrBtns[0].onclick();
if (modBody.querySelector('.df-spl') || storage.get('rw-diff-view') !== 'unified') {{
  throw new Error('Expected global switch to Unified to switch modified file');
}}
hdrBtns[1].onclick();
if (!modBody.querySelector('.df-spl') || addBody.querySelector('.df-spl') || delBody.querySelector('.df-spl')) {{
  throw new Error('Expected switching back to Split to restore Split only on modified file');
}}
const addBtnsAfter = addBody.querySelector('.df-bar').querySelectorAll('.dv-btn');
if (addBtnsAfter[0].getAttribute('aria-pressed') !== 'true' || addBtnsAfter[1].getAttribute('aria-pressed') !== 'false' || !addBtnsAfter[1].disabled) {{
  throw new Error('Expected added file buttons to stay Unified-pressed and Split-disabled after global Split switch');
}}

// 5. Persian localization for badge and disabled Split tooltip
const faPayload = JSON.parse(JSON.stringify(payload));
faPayload.lang = 'fa';
dataEl.textContent = JSON.stringify(faPayload);
appEl.children = [];
vm.runInNewContext({json.dumps(script)}, sandbox);
const faAddLi = appEl.querySelectorAll('.slice')[0].querySelectorAll('ul.chk')[0].querySelectorAll('li')[1];
faAddLi.querySelector('.rf-trig').onclick();
const faBar = faAddLi.querySelector('.df-body').querySelector('.df-bar');
const faBadge = faBar.querySelector('.df-badge');
const faSplitBtn = faBar.querySelectorAll('.dv-btn')[1];
if (!faBadge || faBadge.textContent !== 'اضافه‌شده') {{
  throw new Error('Expected Persian Added badge in .df-bar');
}}
if (!faSplitBtn.disabled || !String(faSplitBtn.getAttribute('title') || '').includes('یکپارچه')) {{
  throw new Error('Expected Persian explanation tooltip on disabled Split button');
}}

console.log('AUTO_UNIFIED_OK');
"""
        res = subprocess.run(["node", "-e", node_harness], capture_output=True, text=True)
        self.assertEqual(
            res.returncode,
            0,
            f"Node auto-unified check failed:\nSTDOUT:\n{res.stdout}\nSTDERR:\n{res.stderr}",
        )
        self.assertIn("AUTO_UNIFIED_OK", res.stdout)

    def test_tiered_slice_files_supporting_drawer_and_heads_up_order_in_node(self):
        script = extract_main_script(self.content)
        payload = valid_v3_payload()
        payload["slices"][0]["testSummary"] = "Covers valid refresh, expired token, and concurrent queue replay."
        payload["slices"][0]["files"] = [
            {
                "role": "Refresh Interceptor",
                "path": "src/auth/refresh.ts",
                "startLine": 12,
                "endLine": 58,
                "summary": "Queues concurrent 401 requests.",
                "tier": "core",
            },
            {
                "role": "Auth Types",
                "path": "src/auth/types.ts",
                "startLine": 1,
                "endLine": 10,
                "summary": "Adds TokenState interface.",
                "tier": "supporting",
            },
            {
                "role": "Refresh Unit Tests",
                "path": "src/auth/refresh.test.ts",
                "startLine": 1,
                "endLine": 35,
                "summary": "Verifies single-flight refresh behavior.",
                "tier": "test",
            },
        ]
        payload["slices"][1]["files"] = [
            {
                "role": "Token Eviction Test",
                "path": "src/auth/token.test.ts",
                "startLine": 1,
                "endLine": 20,
                "summary": "Tests eviction cleanup.",
                "tier": "test",
            }
        ]
        payload["diffs"] = {
            "src/auth/refresh.ts": {
                "status": "modified",
                "truncated": False,
                "hunks": [
                    {
                        "oldStart": 12,
                        "oldCount": 1,
                        "newStart": 12,
                        "newCount": 1,
                        "header": "@@ -12,1 +12,1 @@",
                        "lines": [{"t": "+", "c": "const q = [];"}],
                    }
                ],
            },
            "src/auth/refresh.test.ts": {
                "status": "added",
                "truncated": False,
                "hunks": [
                    {
                        "oldStart": 0,
                        "oldCount": 0,
                        "newStart": 1,
                        "newCount": 1,
                        "header": "@@ -0,0 +1,1 @@",
                        "lines": [{"t": "+", "c": "test('refresh', () => {});"}],
                    }
                ],
            },
        }

        node_harness = f"""
const vm = require('vm');
const payload = {json.dumps(payload)};
{NODE_DOM_PREAMBLE}
const patched = {json.dumps(script)}.replace(
  "const raw = document.getElementById('rw-data')?.textContent;",
  "globalThis.__rwCheck = check; const raw = document.getElementById('rw-data')?.textContent;"
);

// 1. Runtime validator check() accepts valid tier & testSummary, rejects invalid
dataEl.textContent = JSON.stringify(payload);
vm.runInNewContext(patched, sandbox);

for (const badMut of [
  d => {{ d.slices[0].files[0].tier = 'optional'; }},
  d => {{ d.slices[0].files[0].tier = 42; }},
  d => {{ d.slices[0].testSummary = ''; }},
  d => {{ d.slices[0].testSummary = '(src/auth/refresh.test.ts) Covers refresh.'; }},
]) {{
  const bad = JSON.parse(JSON.stringify(payload));
  badMut(bad);
  let threw = false;
  try {{ sandbox.__rwCheck(bad); }} catch (e) {{ threw = true; }}
  if (!threw) throw new Error('Expected check(d) to reject invalid tier/testSummary');
}}

// 2. Slice 1 header counts, section order, Core checkboxes, and collapsed Supporting & Tests drawer
const slices = appEl.querySelectorAll('.slice');
const s1Prog = slices[0].querySelector('.sl-prog').textContent;
if (s1Prog !== '1/1 core · 2 supporting · 1 heads up'.replace('1/1', '0/1')) {{
  throw new Error('Unexpected Slice 1 progress: ' + s1Prog);
}}
const s2Prog = slices[1].querySelector('.sl-prog').textContent;
if (s2Prog !== '0/0 core · 1 supporting') {{
  throw new Error('Unexpected Slice 2 progress: ' + s2Prog);
}}

const s1Body = slices[0].querySelector('.sl-body');
const bodyDump = textDump(s1Body);
const idxSum = bodyDump.indexOf('Coordinates parallel 401');
const idxHu = bodyDump.indexOf('Heads up');
const idxCore = bodyDump.indexOf('Core Files');
const idxSup = bodyDump.indexOf('Supporting & Tests (2 files)');
const idxQa = bodyDump.indexOf('What to test');
if (!(idxSum >= 0 && idxSum < idxHu && idxHu < idxCore && idxCore < idxSup && idxSup < idxQa)) {{
  throw new Error('Unexpected slice section order: ' + JSON.stringify({{ idxSum, idxHu, idxCore, idxSup, idxQa }}));
}}

// Only Core Files have checkboxes
const coreChecks = s1Body.querySelectorAll('ul.chk')[0].querySelectorAll('input');
if (coreChecks.length !== 1) throw new Error('Expected 1 core checkbox, got ' + coreChecks.length);

// Supporting & Tests drawer is collapsed by default (no open attr), has testSummary above ul.sup-l, no checkboxes, and working inline diff
const supDetails = s1Body.querySelector('details.sup');
if (!supDetails) throw new Error('Expected details.sup in Slice 1');
if (supDetails.getAttribute('open') != null) throw new Error('Expected details.sup to be collapsed by default');
if (supDetails.querySelectorAll('input').length !== 0) throw new Error('Supporting & Tests must not render checkboxes');
const supDump = textDump(supDetails);
if (supDump.indexOf('Covers valid refresh') < 0 || supDump.indexOf('Covers valid refresh') > supDump.indexOf('Auth Types')) {{
  throw new Error('Expected testSummary inside details.sup above supporting file entries');
}}
const supItems = supDetails.querySelector('ul.sup-l').querySelectorAll('li');
if (supItems.length !== 2) throw new Error('Expected 2 supporting/test items, got ' + supItems.length);
const testDiffTog = supItems[1].querySelector('.rf-trig');
if (!testDiffTog) throw new Error('Expected .rf-trig on test file inside Supporting & Tests');
testDiffTog.onclick();
if (supItems[1].querySelector('.df-body').hidden !== false) {{
  throw new Error('Expected inline diff to open for test file inside Supporting & Tests');
}}

// Check core file -> updates core count while preserving supporting & heads up counts
coreChecks[0].checked = true;
coreChecks[0].onchange();
if (slices[0].querySelector('.sl-prog').textContent !== '1/1 core · 2 supporting · 1 heads up') {{
  throw new Error('Unexpected Slice 1 progress after check: ' + slices[0].querySelector('.sl-prog').textContent);
}}

// Slice 2 has 0 core files: no Core Files heading, only details.sup
const s2Body = slices[1].querySelector('.sl-body');
if (textDump(s2Body).includes('Core Files')) throw new Error('Slice 2 with 0 core files must omit Core Files heading');
if (!s2Body.querySelector('details.sup')) throw new Error('Slice 2 must render details.sup');

// 3. Persian localization for slice counts and Supporting & Tests
storage.clear();
const faPayload = JSON.parse(JSON.stringify(payload));
faPayload.lang = 'fa';
dataEl.textContent = JSON.stringify(faPayload);
appEl.children = [];
vm.runInNewContext(patched, sandbox);
const faProg = appEl.querySelectorAll('.slice')[0].querySelector('.sl-prog').textContent;
if (faProg !== '۰/۱ اصلی · ۲ پشتیبان · ۱ نکته حساس') {{
  throw new Error('Unexpected Persian slice progress: ' + faProg);
}}
const faSupSummary = appEl.querySelectorAll('.slice')[0].querySelector('details.sup').querySelector('summary').textContent;
if (faSupSummary !== 'فایل‌های پشتیبان و تست‌ها (۲ فایل)') {{
  throw new Error('Unexpected Persian Supporting & Tests summary: ' + faSupSummary);
}}

console.log('TIERED_SLICE_OK');
"""
        res = subprocess.run(["node", "-e", node_harness], capture_output=True, text=True)
        self.assertEqual(
            res.returncode,
            0,
            f"Node tiered slice check failed:\nSTDOUT:\n{res.stdout}\nSTDERR:\n{res.stderr}",
        )
        self.assertIn("TIERED_SLICE_OK", res.stdout)

    def test_skim_list_ide_and_copy_actions_and_copy_only_hiding_in_node(self):
        script = extract_main_script(self.content)
        payload = valid_v3_payload()
        payload["overview"]["skim"] = ["package-lock.json", "docs/README.md"]
        payload["slices"][0]["files"].append(
            {
                "role": "Supporting helper",
                "path": "src/auth/helper.ts",
                "startLine": 5,
                "endLine": 12,
                "tier": "supporting",
                "summary": "Helper.",
            }
        )
        payload["crossCutting"] = {
            "headsUp": [
                {
                    "title": "Shared lock",
                    "body": "Check lock order.",
                    "refs": [{"path": "src/auth/token.ts", "startLine": 1, "endLine": 5}],
                }
            ]
        }

        node_harness = f"""
const vm = require('vm');
{NODE_DOM_PREAMBLE}
let copiedText = '';
sandbox.navigator.clipboard = {{ writeText(t) {{ copiedText = t; return Promise.resolve(); }} }};
const payload = {json.dumps(payload)};
dataEl.textContent = JSON.stringify(payload);
vm.runInNewContext({json.dumps(script)}, sandbox);

const skim = appEl.querySelector('details.skim');
if (!skim) throw new Error('Expected details.skim');
if (skim.querySelector('.rf-trig') || skim.querySelector('.df-body')) {{
  throw new Error('Skim List must never render .rf-trig or .df-body');
}}
const skimItems = skim.querySelectorAll('li');
if (skimItems.length !== 2) throw new Error('Expected 2 skim items');
const s0Code = skimItems[0].querySelector('code');
const s0Ed = skimItems[0].querySelector('a.ed-btn');
const s0Cp = skimItems[0].querySelector('button.cp-btn');
if (!s0Code || s0Code.getAttribute('dir') !== 'ltr' || s0Code.textContent !== 'package-lock.json') {{
  throw new Error('Expected dir="ltr" code path in Skim List');
}}
if (!s0Ed || s0Ed.hidden || s0Ed.getAttribute('href') !== 'vscode://file/Users/dev/project/package-lock.json:1') {{
  throw new Error('Expected vscode:// Skim List .ed-btn href, got ' + (s0Ed && s0Ed.getAttribute('href')));
}}
if (!s0Cp || s0Cp.getAttribute('aria-label') !== 'Copy path: package-lock.json') {{
  throw new Error('Expected Skim List .cp-btn aria-label, got ' + (s0Cp && s0Cp.getAttribute('aria-label')));
}}
s0Cp.onclick({{ stopPropagation() {{}} }});
if (copiedText !== 'package-lock.json') {{
  throw new Error('Expected Skim List .cp-btn to copy path, got ' + copiedText);
}}

// Switching editor updates Skim List, Supporting & Tests, Heads Up, and Cross-Cutting .ed-btn links
const edSel = appEl.querySelector('.ed-sel');
edSel.value = 'zed';
edSel.onchange();
const allEdBtns = appEl.querySelectorAll('a.ed-btn');
if (allEdBtns.length < 5) throw new Error('Expected .ed-btn across Skim, Core, Supporting, Heads Up, and Cross-Cutting');
for (const btn of allEdBtns) {{
  if (btn.getAttribute('data-status') === 'deleted') {{
    if (!btn.hidden || btn.getAttribute('href') !== null) throw new Error('Deleted .ed-btn must stay hidden');
  }} else {{
    if (btn.hidden || !String(btn.getAttribute('href') || '').startsWith('zed://file')) {{
      throw new Error('Expected zed://file href on .ed-btn, got ' + btn.getAttribute('href'));
    }}
  }}
}}

// Copy Only mode hides all .ed-btn including Skim List while keeping .cp-btn and .rf-trig active
edSel.value = 'copy';
edSel.onchange();
for (const btn of allEdBtns) {{
  if (!btn.hidden || btn.getAttribute('href') !== null) {{
    throw new Error('Expected all .ed-btn hidden in Copy Only mode');
  }}
}}
s0Cp.onclick({{ stopPropagation() {{}} }});
if (copiedText !== 'package-lock.json') throw new Error('Expected Skim .cp-btn to work in Copy Only mode');

// Persian localization on Skim List
const faPayload = JSON.parse(JSON.stringify(payload));
faPayload.lang = 'fa';
dataEl.textContent = JSON.stringify(faPayload);
appEl.children = [];
vm.runInNewContext({json.dumps(script)}, sandbox);
const faSkimLi = appEl.querySelector('details.skim').querySelectorAll('li')[0];
if (faSkimLi.querySelector('code').getAttribute('dir') !== 'ltr') {{
  throw new Error('Expected dir="ltr" on Persian Skim List path');
}}
if (!String(faSkimLi.querySelector('a.ed-btn').getAttribute('aria-label') || '').includes('باز کردن در IDE')) {{
  throw new Error('Expected Persian Skim List .ed-btn aria-label');
}}
if (!String(faSkimLi.querySelector('button.cp-btn').getAttribute('aria-label') || '').includes('کپی مسیر')) {{
  throw new Error('Expected Persian Skim List .cp-btn aria-label');
}}

console.log('SKIM_ACTIONS_OK');
"""
        res = subprocess.run(["node", "-e", node_harness], capture_output=True, text=True)
        self.assertEqual(
            res.returncode,
            0,
            f"Node skim actions check failed:\nSTDOUT:\n{res.stdout}\nSTDERR:\n{res.stderr}",
        )
        self.assertIn("SKIM_ACTIONS_OK", res.stdout)

    def test_slice_header_tri_state_checkbox_in_node(self):
        css = re.search(r"<style>(.*?)</style>", self.content, re.DOTALL).group(1)
        self.assertRegex(css, r"\.sl-h\{[^}]*display\s*:\s*flex[^}]*align-items\s*:\s*center")
        self.assertRegex(css, r"\.sl-h:has\(>\.sl-chk\)\{[^}]*padding-inline-start\s*:\s*24px")
        self.assertRegex(css, r"\.sl-tog\{[^}]*flex\s*:\s*1[^}]*min-width\s*:\s*0")
        self.assertIn(".sl-chk", css)

        script = extract_main_script(self.content)
        payload = valid_v3_payload()
        payload["slices"][0]["files"] = [
            {
                "role": "Core A",
                "path": "src/auth/a.ts",
                "startLine": 1,
                "endLine": 10,
                "tier": "core",
                "summary": "Core file A.",
            },
            {
                "role": "Core B",
                "path": "src/auth/b.ts",
                "startLine": 1,
                "endLine": 10,
                "tier": "core",
                "summary": "Core file B.",
            },
            {
                "role": "Core C",
                "path": "src/auth/c.ts",
                "startLine": 1,
                "endLine": 10,
                "summary": "Core file C (default tier).",
            },
            {
                "role": "Supporting D",
                "path": "src/auth/d.ts",
                "startLine": 1,
                "endLine": 5,
                "tier": "supporting",
                "summary": "Supporting file D.",
            },
        ]
        payload["slices"].append(
            {
                "id": "supporting-only",
                "title": "Supporting only slice",
                "summary": ["Contains only supporting files."],
                "files": [
                    {
                        "role": "Test helper",
                        "path": "src/auth/test.ts",
                        "startLine": 1,
                        "endLine": 5,
                        "tier": "test",
                        "summary": "Test helper.",
                    }
                ],
            }
        )

        node_harness = f"""
const vm = require('vm');
const payload = {json.dumps(payload)};
{NODE_DOM_PREAMBLE}
dataEl.textContent = JSON.stringify(payload);
vm.runInNewContext({json.dumps(script)}, sandbox);

// 1. Overview and Cross-Cutting headers must NOT have .sl-chk
if (appEl.querySelector('.ov').querySelector('.sl-chk')) {{
  throw new Error('Overview must not render .sl-chk');
}}
if (appEl.querySelector('.cc').querySelector('.sl-chk')) {{
  throw new Error('Cross-Cutting must not render .sl-chk');
}}

// 2. Every Vertical Slice header has .sl-chk as direct sibling BEFORE button.sl-tog (never nested inside button)
const slices = appEl.querySelectorAll('.slice');
if (slices.length !== 3) throw new Error('Expected 3 slices');
for (const sl of slices) {{
  const hdr = sl.querySelector('h2.sl-h');
  const chk = hdr && hdr.querySelector('input.sl-chk');
  const tog = hdr && hdr.querySelector('button.sl-tog');
  if (!chk || !tog) throw new Error('Slice header missing input.sl-chk or button.sl-tog');
  if (tog.querySelector('.sl-chk')) throw new Error('.sl-chk must NEVER be nested inside button.sl-tog');
  if (hdr.children.indexOf(chk) !== 0 || hdr.children.indexOf(tog) !== 1) {{
    throw new Error('.sl-chk must be direct sibling before button.sl-tog in .sl-h');
  }}
  if (chk.getAttribute('type') !== 'checkbox') throw new Error('.sl-chk must have type=checkbox');
  if (chk.getAttribute('aria-label') !== 'Mark slice files reviewed' || chk.getAttribute('title') !== 'Mark slice files reviewed') {{
    throw new Error('Expected English aria-label/title on .sl-chk, got ' + chk.getAttribute('aria-label'));
  }}
}}

// Slice with 0 core files has disabled .sl-chk (unchecked, not indeterminate)
const s3Chk = slices[2].querySelector('h2.sl-h').querySelector('.sl-chk');
if (!s3Chk.disabled || s3Chk.checked !== false || s3Chk.indeterminate !== false) {{
  throw new Error('Slice with 0 core files should have disabled unchecked .sl-chk');
}}

// 3. Tri-state transitions via individual Core Files checkboxes
const s1 = slices[0];
const s1Hdr = s1.querySelector('h2.sl-h');
const s1Chk = s1Hdr.querySelector('.sl-chk');
const s1Tog = s1Hdr.querySelector('.sl-tog');
const s1Body = s1.querySelector('.sl-body');
const s1Prog = s1.querySelector('.sl-prog');
const s1CoreBoxes = s1Body.querySelectorAll('ul.chk')[0].querySelectorAll('input');
const s1QaBoxes = s1Body.querySelectorAll('ul.chk')[1].querySelectorAll('input');
if (s1CoreBoxes.length !== 3 || s1QaBoxes.length !== 1) {{
  throw new Error('Expected 3 core checkboxes and 1 QA checkbox in slice 1');
}}
if (s1Chk.checked !== false || s1Chk.indeterminate !== false) {{
  throw new Error('Initial .sl-chk must be unchecked and not indeterminate');
}}

// Check 1/3 -> indeterminate
s1CoreBoxes[0].checked = true;
s1CoreBoxes[0].onchange();
if (s1Chk.checked !== false || s1Chk.indeterminate !== true) {{
  throw new Error('1/3 core checked must set .sl-chk indeterminate=true, checked=false');
}}
if (s1Prog.textContent !== '1/3 core · 1 supporting · 1 heads up') {{
  throw new Error('Unexpected progress at 1/3: ' + s1Prog.textContent);
}}

// Check 2/3 -> still indeterminate
s1CoreBoxes[1].checked = true;
s1CoreBoxes[1].onchange();
if (s1Chk.checked !== false || s1Chk.indeterminate !== true) {{
  throw new Error('2/3 core checked must keep .sl-chk indeterminate=true, checked=false');
}}

// Check 3/3 -> checked, not indeterminate
s1CoreBoxes[2].checked = true;
s1CoreBoxes[2].onchange();
if (s1Chk.checked !== true || s1Chk.indeterminate !== false) {{
  throw new Error('3/3 core checked must set .sl-chk checked=true, indeterminate=false');
}}

// Uncheck 1 -> back to indeterminate
s1CoreBoxes[1].checked = false;
s1CoreBoxes[1].onchange();
if (s1Chk.checked !== false || s1Chk.indeterminate !== true) {{
  throw new Error('Unchecking from 3/3 to 2/3 must restore indeterminate=true, checked=false');
}}

// 4. Clicking .sl-chk when indeterminate checks ALL core files, leaves slice collapsed, leaves QA untouched
if (s1Tog.getAttribute('aria-expanded') !== 'false' || s1Body.hidden !== true) {{
  throw new Error('Slice 1 should still be collapsed before bulk toggle');
}}
s1Chk.onchange();
if (s1Chk.checked !== true || s1Chk.indeterminate !== false) {{
  throw new Error('Clicking indeterminate .sl-chk must check all core files');
}}
if (s1CoreBoxes.some(cb => cb.checked !== true)) {{
  throw new Error('Expected all 3 core file checkboxes checked after bulk toggle from indeterminate');
}}
if (s1QaBoxes[0].checked !== false) {{
  throw new Error('Bulk toggle must NOT affect QA checkboxes');
}}
if (s1Tog.getAttribute('aria-expanded') !== 'false' || s1Body.hidden !== true) {{
  throw new Error('Clicking .sl-chk must NEVER expand or collapse the slice');
}}
if (s1Prog.textContent !== '3/3 core · 1 supporting · 1 heads up') {{
  throw new Error('Expected 3/3 core progress after bulk check, got ' + s1Prog.textContent);
}}
const savedAfterBulkCheck = JSON.parse(storage.get('rw-files:a1b2c3d') || '[]');
if (savedAfterBulkCheck.length !== 3) {{
  throw new Error('Expected 3 persisted keys in rw-files:a1b2c3d, got ' + JSON.stringify(savedAfterBulkCheck));
}}

// 5. Clicking .sl-chk when fully checked unchecks ALL core files, leaves slice collapsed
s1Chk.onchange();
if (s1Chk.checked !== false || s1Chk.indeterminate !== false) {{
  throw new Error('Clicking checked .sl-chk must uncheck all core files');
}}
if (s1CoreBoxes.some(cb => cb.checked !== false)) {{
  throw new Error('Expected all 3 core file checkboxes unchecked after bulk uncheck');
}}
if (s1Tog.getAttribute('aria-expanded') !== 'false' || s1Body.hidden !== true) {{
  throw new Error('Clicking .sl-chk to uncheck must NEVER expand or collapse the slice');
}}
if (s1Prog.textContent !== '0/3 core · 1 supporting · 1 heads up') {{
  throw new Error('Expected 0/3 core progress after bulk uncheck, got ' + s1Prog.textContent);
}}

// 6. Clicking .sl-chk when unchecked checks all core files; clicking .sl-tog expands/collapses without toggling .sl-chk
s1Chk.onchange();
if (s1Chk.checked !== true || s1CoreBoxes.some(cb => !cb.checked)) {{
  throw new Error('Clicking unchecked .sl-chk must check all core files');
}}
s1Tog.onclick();
if (s1Tog.getAttribute('aria-expanded') !== 'true' || s1Body.hidden !== false) {{
  throw new Error('Clicking .sl-tog must expand slice');
}}
if (s1Chk.checked !== true || s1Chk.indeterminate !== false) {{
  throw new Error('Clicking .sl-tog must not toggle .sl-chk');
}}
s1Tog.onclick();
if (s1Tog.getAttribute('aria-expanded') !== 'false' || s1Body.hidden !== true || s1Chk.checked !== true) {{
  throw new Error('Clicking .sl-tog to collapse must preserve .sl-chk state');
}}

// 7. Reload persistence: Slice 1 partial (1/3 -> indeterminate), Slice 2 checked (1/1 -> checked), Slice 3 unchecked
storage.set('rw-files:a1b2c3d', JSON.stringify(['token-refresh:0', 'session-eviction:0']));
appEl.children = [];
vm.runInNewContext({json.dumps(script)}, sandbox);
const relSlices = appEl.querySelectorAll('.slice');
const r1Chk = relSlices[0].querySelector('.sl-chk');
const r2Chk = relSlices[1].querySelector('.sl-chk');
const r3Chk = relSlices[2].querySelector('.sl-chk');
if (r1Chk.checked !== false || r1Chk.indeterminate !== true) {{
  throw new Error('Reload did not restore Slice 1 indeterminate state');
}}
if (r2Chk.checked !== true || r2Chk.indeterminate !== false) {{
  throw new Error('Reload did not restore Slice 2 checked state');
}}
if (r3Chk.checked !== false || r3Chk.indeterminate !== false) {{
  throw new Error('Reload did not restore Slice 3 unchecked state');
}}

// 8. RTL (fa) localization and tri-state behavior
const faPayload = JSON.parse(JSON.stringify(payload));
faPayload.lang = 'fa';
storage.clear();
dataEl.textContent = JSON.stringify(faPayload);
appEl.children = [];
vm.runInNewContext({json.dumps(script)}, sandbox);
if (sandbox.document.documentElement.dir !== 'rtl') throw new Error('Expected RTL dir for fa');
const faS1 = appEl.querySelectorAll('.slice')[0];
const faChk = faS1.querySelector('.sl-chk');
if (faChk.getAttribute('aria-label') !== 'علامت‌گذاری فایل‌های این بخش' || faChk.getAttribute('title') !== 'علامت‌گذاری فایل‌های این بخش') {{
  throw new Error('Expected Persian aria-label/title on .sl-chk, got ' + faChk.getAttribute('aria-label'));
}}
faChk.onchange();
if (faChk.checked !== true || faChk.indeterminate !== false) {{
  throw new Error('RTL bulk check failed');
}}
if (faS1.querySelector('.sl-prog').textContent !== '۳/۳ اصلی · ۱ پشتیبان · ۱ نکته حساس') {{
  throw new Error('Unexpected Persian progress after bulk check: ' + faS1.querySelector('.sl-prog').textContent);
}}

console.log('SLICE_TRI_STATE_OK');
"""
        res = subprocess.run(["node", "-e", node_harness], capture_output=True, text=True)
        self.assertEqual(
            res.returncode,
            0,
            f"Node slice tri-state check failed:\nSTDOUT:\n{res.stdout}\nSTDERR:\n{res.stderr}",
        )
        self.assertIn("SLICE_TRI_STATE_OK", res.stdout)

    def test_progress_pill_fill_and_completion_highlight_in_node(self):
        css = re.search(r"<style>(.*?)</style>", self.content, re.DOTALL).group(1)
        self.assertRegex(css, r"\.sl-prog\{[^}]*position\s*:\s*relative[^}]*overflow\s*:\s*hidden")
        self.assertRegex(
            css,
            r"\.sl-prog::before\{[^}]*inset-block\s*:\s*0[^}]*inset-inline-start\s*:\s*0[^}]*width\s*:\s*var\(--p,\s*0%\)",
        )
        self.assertRegex(css, r"\.sl-prog\.done\{[^}]*color\s*:\s*var\(--add\)")
        self.assertRegex(css, r"\.sl-prog\.done::before\{[^}]*display\s*:\s*none")
        self.assertNotIn("box-shadow", css)

        script = extract_main_script(self.content)
        payload = valid_v3_payload()
        payload["slices"][0]["files"] = [
            {
                "role": "Core A",
                "path": "src/auth/a.ts",
                "startLine": 1,
                "endLine": 10,
                "tier": "core",
                "summary": "Core A.",
            },
            {
                "role": "Core B",
                "path": "src/auth/b.ts",
                "startLine": 1,
                "endLine": 10,
                "tier": "core",
                "summary": "Core B.",
            },
            {
                "role": "Core C",
                "path": "src/auth/c.ts",
                "startLine": 1,
                "endLine": 10,
                "tier": "core",
                "summary": "Core C.",
            },
        ]
        payload["slices"].append(
            {
                "id": "supporting-only",
                "title": "Supporting only slice",
                "summary": ["Only test files."],
                "files": [
                    {
                        "role": "Test helper",
                        "path": "src/auth/test.ts",
                        "startLine": 1,
                        "endLine": 5,
                        "tier": "test",
                        "summary": "Test helper.",
                    }
                ],
            }
        )
        payload["crossCutting"]["qa"] = ["Verify lock timeout.", "Verify retry backoff."]

        node_harness = f"""
const vm = require('vm');
const payload = {json.dumps(payload)};
{NODE_DOM_PREAMBLE}
dataEl.textContent = JSON.stringify(payload);
vm.runInNewContext({json.dumps(script)}, sandbox);

const slices = appEl.querySelectorAll('.slice');
const s1 = slices[0], s2 = slices[1], s3 = slices[2];
const s1Prog = s1.querySelector('.sl-prog');
const s2Prog = s2.querySelector('.sl-prog');
const s3Prog = s3.querySelector('.sl-prog');
const ccProg = appEl.querySelector('.cc').querySelector('.sl-prog');

// 1. Initial 0% state: --p is 0%, no .done class (including 0-core slice)
for (const [label, el] of [['slice1', s1Prog], ['slice2', s2Prog], ['slice3', s3Prog], ['crossCutting', ccProg]]) {{
  if (el.style['--p'] !== '0%') throw new Error(label + ' initial --p expected 0%, got ' + el.style['--p']);
  if (el.classList.contains('done')) throw new Error(label + ' must not have .done initially');
}}

// 2. Slice 1 individual Core Files: 1/3 -> 33%, 2/3 -> 67%, 3/3 -> 100% + .done, uncheck -> 67% & removes .done
const s1Boxes = s1.querySelector('.sl-body').querySelectorAll('ul.chk')[0].querySelectorAll('input');
s1Boxes[0].checked = true; s1Boxes[0].onchange();
if (s1Prog.style['--p'] !== '33%' || s1Prog.classList.contains('done')) {{
  throw new Error('Expected 33% and no .done at 1/3, got ' + s1Prog.style['--p'] + ' / ' + s1Prog.className);
}}
s1Boxes[1].checked = true; s1Boxes[1].onchange();
if (s1Prog.style['--p'] !== '67%' || s1Prog.classList.contains('done')) {{
  throw new Error('Expected 67% and no .done at 2/3, got ' + s1Prog.style['--p'] + ' / ' + s1Prog.className);
}}
s1Boxes[2].checked = true; s1Boxes[2].onchange();
if (s1Prog.style['--p'] !== '100%' || !s1Prog.classList.contains('done')) {{
  throw new Error('Expected 100% and .done at 3/3, got ' + s1Prog.style['--p'] + ' / ' + s1Prog.className);
}}
s1Boxes[1].checked = false; s1Boxes[1].onchange();
if (s1Prog.style['--p'] !== '67%' || s1Prog.classList.contains('done')) {{
  throw new Error('Expected revert to 67% and no .done on uncheck, got ' + s1Prog.style['--p'] + ' / ' + s1Prog.className);
}}

// 3. Slice 1 bulk toggle (.sl-chk): indeterminate -> 100% + .done; checked -> 0% without .done
const s1Chk = s1.querySelector('.sl-chk');
s1Chk.onchange();
if (s1Prog.style['--p'] !== '100%' || !s1Prog.classList.contains('done')) {{
  throw new Error('Expected 100% and .done after bulk check, got ' + s1Prog.style['--p'] + ' / ' + s1Prog.className);
}}
s1Chk.onchange();
if (s1Prog.style['--p'] !== '0%' || s1Prog.classList.contains('done')) {{
  throw new Error('Expected 0% and no .done after bulk uncheck, got ' + s1Prog.style['--p'] + ' / ' + s1Prog.className);
}}

// 4. Cross-Cutting QA Check pill: 1/2 -> 50%, 2/2 -> 100% + .done, uncheck -> 50% without .done
const ccBoxes = appEl.querySelector('.cc').querySelectorAll('ul.chk')[0].querySelectorAll('input');
ccBoxes[0].checked = true; ccBoxes[0].onchange();
if (ccProg.style['--p'] !== '50%' || ccProg.classList.contains('done')) {{
  throw new Error('Expected Cross-Cutting 50% without .done, got ' + ccProg.style['--p'] + ' / ' + ccProg.className);
}}
ccBoxes[1].checked = true; ccBoxes[1].onchange();
if (ccProg.style['--p'] !== '100%' || !ccProg.classList.contains('done')) {{
  throw new Error('Expected Cross-Cutting 100% with .done, got ' + ccProg.style['--p'] + ' / ' + ccProg.className);
}}
ccBoxes[0].checked = false; ccBoxes[0].onchange();
if (ccProg.style['--p'] !== '50%' || ccProg.classList.contains('done')) {{
  throw new Error('Expected Cross-Cutting revert to 50% without .done, got ' + ccProg.style['--p'] + ' / ' + ccProg.className);
}}

// 5. Reload persistence restores --p and .done on both slices and Cross-Cutting
storage.set('rw-files:a1b2c3d', JSON.stringify(['token-refresh:0', 'session-eviction:0']));
storage.set('rw-qa:a1b2c3d', JSON.stringify(['cross-cutting:0', 'cross-cutting:1']));
appEl.children = [];
vm.runInNewContext({json.dumps(script)}, sandbox);
const relS1Prog = appEl.querySelectorAll('.slice')[0].querySelector('.sl-prog');
const relS2Prog = appEl.querySelectorAll('.slice')[1].querySelector('.sl-prog');
const relCcProg = appEl.querySelector('.cc').querySelector('.sl-prog');
if (relS1Prog.style['--p'] !== '33%' || relS1Prog.classList.contains('done')) {{
  throw new Error('Reload did not restore Slice 1 33% partial state: ' + relS1Prog.style['--p']);
}}
if (relS2Prog.style['--p'] !== '100%' || !relS2Prog.classList.contains('done')) {{
  throw new Error('Reload did not restore Slice 2 100% .done state: ' + relS2Prog.style['--p'] + ' / ' + relS2Prog.className);
}}
if (relCcProg.style['--p'] !== '100%' || !relCcProg.classList.contains('done')) {{
  throw new Error('Reload did not restore Cross-Cutting 100% .done state: ' + relCcProg.style['--p'] + ' / ' + relCcProg.className);
}}

// 6. RTL (fa) compatibility: --p and .done work identically in RTL
const faPayload = JSON.parse(JSON.stringify(payload));
faPayload.lang = 'fa';
storage.clear();
dataEl.textContent = JSON.stringify(faPayload);
appEl.children = [];
vm.runInNewContext({json.dumps(script)}, sandbox);
if (sandbox.document.documentElement.dir !== 'rtl') throw new Error('Expected RTL dir for fa');
const faS1 = appEl.querySelectorAll('.slice')[0];
const faS1Prog = faS1.querySelector('.sl-prog');
faS1.querySelector('.sl-chk').onchange();
if (faS1Prog.style['--p'] !== '100%' || !faS1Prog.classList.contains('done')) {{
  throw new Error('RTL bulk check did not set 100% and .done');
}}
const faCcBoxes = appEl.querySelector('.cc').querySelectorAll('ul.chk')[0].querySelectorAll('input');
faCcBoxes[0].checked = true; faCcBoxes[0].onchange();
faCcBoxes[1].checked = true; faCcBoxes[1].onchange();
const faCcProg = appEl.querySelector('.cc').querySelector('.sl-prog');
if (faCcProg.style['--p'] !== '100%' || !faCcProg.classList.contains('done')) {{
  throw new Error('RTL Cross-Cutting QA did not set 100% and .done');
}}

console.log('PILL_FILL_OK');
"""
        res = subprocess.run(["node", "-e", node_harness], capture_output=True, text=True)
        self.assertEqual(
            res.returncode,
            0,
            f"Node pill fill check failed:\nSTDOUT:\n{res.stdout}\nSTDERR:\n{res.stderr}",
        )
        self.assertIn("PILL_FILL_OK", res.stdout)

    def test_global_header_progress_in_node(self):
        css = re.search(r"<style>(.*?)</style>", self.content, re.DOTALL).group(1)
        self.assertNotRegex(css, r"\.hdr::after")
        self.assertNotRegex(css, r"\.hdr\.done")
        self.assertRegex(
            css,
            r"\.gl-strip\{[^}]*position\s*:\s*sticky[^}]*top\s*:\s*0[^}]*z-index\s*:\s*3[^}]*background\s*:\s*var\(--bg\)",
        )
        self.assertRegex(
            css,
            r"\.gl-strip::after\{[^}]*inset-block-end\s*:\s*-1px[^}]*inset-inline-start\s*:\s*0[^}]*height\s*:\s*2px[^}]*width\s*:\s*var\(--p,\s*0%\)",
        )
        self.assertRegex(css, r"\.gl-strip\.done::after\{[^}]*background\s*:\s*var\(--add\)")
        self.assertRegex(css, r"\.gl-prog\{[^}]*font-variant-numeric\s*:\s*tabular-nums")
        self.assertRegex(css, r"\.gl-strip\.done \.gl-prog\{[^}]*color\s*:\s*var\(--add\)")

        script = extract_main_script(self.content)
        payload = valid_v3_payload()
        payload["slices"][0]["files"] = [
            {
                "role": "Core A",
                "path": "src/auth/a.ts",
                "startLine": 1,
                "endLine": 10,
                "tier": "core",
                "summary": "Core A.",
            },
            {
                "role": "Core B",
                "path": "src/auth/b.ts",
                "startLine": 1,
                "endLine": 10,
                "tier": "core",
                "summary": "Core B.",
            },
            {
                "role": "Supporting Test",
                "path": "src/auth/a.test.ts",
                "startLine": 1,
                "endLine": 10,
                "tier": "test",
                "summary": "Test A.",
            },
        ]
        # Slice 2 has 1 core file (tier omitted -> core), so totalCore = 3

        zero_core_payload = valid_v3_payload()
        zero_core_payload["slices"] = [
            {
                "id": "only-sup",
                "title": "Only supporting",
                "summary": ["Only supporting files."],
                "files": [
                    {
                        "role": "Test",
                        "path": "src/auth/test.ts",
                        "startLine": 1,
                        "tier": "test",
                        "summary": "Test file.",
                    }
                ],
            }
        ]

        node_harness = f"""
const vm = require('vm');
const payload = {json.dumps(payload)};
const zeroPayload = {json.dumps(zero_core_payload)};
{NODE_DOM_PREAMBLE}
dataEl.textContent = JSON.stringify(payload);
vm.runInNewContext({json.dumps(script)}, sandbox);

const hdr = appEl.querySelector('.hdr');
const glStrip = appEl.querySelector('.gl-strip');
const glProg = glStrip && glStrip.querySelector('.gl-prog');
const mainEl = appEl.querySelector('main');
if (!hdr || !glStrip || !glProg || !mainEl) throw new Error('Expected .hdr, .gl-strip, .gl-prog, and main');
if (hdr.querySelector('.gl-prog')) throw new Error('Did not expect duplicate .gl-prog inside .hdr');
const hdrIdx = appEl.children.indexOf(hdr);
const stripIdx = appEl.children.indexOf(glStrip);
const mainIdx = appEl.children.indexOf(mainEl);
if (hdrIdx < 0 || stripIdx !== hdrIdx + 1 || mainIdx !== stripIdx + 1) {{
  throw new Error('Expected .gl-strip directly between .hdr and main, got indices ' + [hdrIdx, stripIdx, mainIdx]);
}}

// 1. Initial 0/3 state (excludes tier=test)
if (glProg.textContent !== 'Reviewed: 0/3') {{
  throw new Error('Expected initial "Reviewed: 0/3", got ' + glProg.textContent);
}}
if (glStrip.style['--p'] !== '0%' || glStrip.classList.contains('done')) {{
  throw new Error('Expected initial .gl-strip --p=0% without .done, got ' + glStrip.style['--p'] + ' / ' + glStrip.className);
}}

// 2. Individual Core Files toggles across slices
const slices = appEl.querySelectorAll('.slice');
const s1Boxes = slices[0].querySelector('.sl-body').querySelectorAll('ul.chk')[0].querySelectorAll('input');
const s2Boxes = slices[1].querySelector('.sl-body').querySelectorAll('ul.chk')[0].querySelectorAll('input');

s1Boxes[0].checked = true; s1Boxes[0].onchange();
if (glProg.textContent !== 'Reviewed: 1/3' || glStrip.style['--p'] !== '33%' || glStrip.classList.contains('done')) {{
  throw new Error('Expected 1/3 and 33% without .done, got ' + glProg.textContent + ' / ' + glStrip.style['--p']);
}}

s2Boxes[0].checked = true; s2Boxes[0].onchange();
if (glProg.textContent !== 'Reviewed: 2/3' || glStrip.style['--p'] !== '67%' || glStrip.classList.contains('done')) {{
  throw new Error('Expected 2/3 and 67% without .done, got ' + glProg.textContent + ' / ' + glStrip.style['--p']);
}}

s1Boxes[1].checked = true; s1Boxes[1].onchange();
if (glProg.textContent !== 'Reviewed: 3/3' || glStrip.style['--p'] !== '100%' || !glStrip.classList.contains('done')) {{
  throw new Error('Expected 3/3 and 100% with .done, got ' + glProg.textContent + ' / ' + glStrip.style['--p'] + ' / ' + glStrip.className);
}}

s1Boxes[1].checked = false; s1Boxes[1].onchange();
if (glProg.textContent !== 'Reviewed: 2/3' || glStrip.style['--p'] !== '67%' || glStrip.classList.contains('done')) {{
  throw new Error('Expected revert to 2/3 and 67% without .done, got ' + glProg.textContent + ' / ' + glStrip.style['--p']);
}}

// 3. Slice header .sl-chk bulk toggles update global progress
const s1Chk = slices[0].querySelector('.sl-chk');
s1Chk.onchange(); // partial -> full (3/3)
if (glProg.textContent !== 'Reviewed: 3/3' || glStrip.style['--p'] !== '100%' || !glStrip.classList.contains('done')) {{
  throw new Error('Expected 3/3 and .done after bulk check, got ' + glProg.textContent + ' / ' + glStrip.style['--p']);
}}
s1Chk.onchange(); // full -> 0 in slice 1 (1/3 total)
if (glProg.textContent !== 'Reviewed: 1/3' || glStrip.style['--p'] !== '33%' || glStrip.classList.contains('done')) {{
  throw new Error('Expected 1/3 and 33% without .done after bulk uncheck, got ' + glProg.textContent + ' / ' + glStrip.style['--p']);
}}

// 4. Reload persistence restores global progress & .done
storage.set('rw-files:a1b2c3d', JSON.stringify(['token-refresh:0', 'token-refresh:1', 'session-eviction:0']));
appEl.children = [];
vm.runInNewContext({json.dumps(script)}, sandbox);
const relStrip = appEl.querySelector('.gl-strip');
const relGl = relStrip.querySelector('.gl-prog');
if (relGl.textContent !== 'Reviewed: 3/3' || relStrip.style['--p'] !== '100%' || !relStrip.classList.contains('done')) {{
  throw new Error('Reload did not restore 3/3 .done state: ' + relGl.textContent + ' / ' + relStrip.style['--p']);
}}

// 5. totalCore === 0 never divides by zero and never sets .done
storage.clear();
dataEl.textContent = JSON.stringify(zeroPayload);
appEl.children = [];
vm.runInNewContext({json.dumps(script)}, sandbox);
const zStrip = appEl.querySelector('.gl-strip');
const zGl = zStrip.querySelector('.gl-prog');
if (zGl.textContent !== 'Reviewed: 0/0' || zStrip.style['--p'] !== '0%' || zStrip.classList.contains('done')) {{
  throw new Error('Zero core edge case failed: ' + zGl.textContent + ' / ' + zStrip.style['--p'] + ' / ' + zStrip.className);
}}

// 6. Persian (fa / rtl) rendering with Persian digits and live update
const faPayload = JSON.parse(JSON.stringify(payload));
faPayload.lang = 'fa';
storage.clear();
dataEl.textContent = JSON.stringify(faPayload);
appEl.children = [];
vm.runInNewContext({json.dumps(script)}, sandbox);
if (sandbox.document.documentElement.dir !== 'rtl') throw new Error('Expected RTL dir for fa');
const faStrip = appEl.querySelector('.gl-strip');
const faGl = faStrip.querySelector('.gl-prog');
if (faGl.textContent !== 'بررسی‌شده: ۰/۳') {{
  throw new Error('Expected Persian "بررسی‌شده: ۰/۳", got ' + faGl.textContent);
}}
appEl.querySelectorAll('.slice').forEach(sl => sl.querySelector('.sl-chk').onchange());
if (faGl.textContent !== 'بررسی‌شده: ۳/۳' || faStrip.style['--p'] !== '100%' || !faStrip.classList.contains('done')) {{
  throw new Error('Expected Persian "بررسی‌شده: ۳/۳" and .done, got ' + faGl.textContent + ' / ' + faStrip.style['--p']);
}}

console.log('GLOBAL_HDR_PROG_OK');
"""
        res = subprocess.run(["node", "-e", node_harness], capture_output=True, text=True)
        self.assertEqual(
            res.returncode,
            0,
            f"Node global header progress check failed:\nSTDOUT:\n{res.stdout}\nSTDERR:\n{res.stderr}",
        )
        self.assertIn("GLOBAL_HDR_PROG_OK", res.stdout)


if __name__ == "__main__":
    unittest.main()
