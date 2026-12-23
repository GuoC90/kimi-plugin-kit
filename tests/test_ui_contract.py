import re
import subprocess
import unittest
from pathlib import Path

from _util import REPO, load_module, run_py, rule_ids

ui_contract = load_module("ui_contract", REPO / "scripts" / "ui_contract.py")


def find_node():
    import shutil
    which = shutil.which("node")
    if which:
        return Path(which)
    for p in (Path.home() / "codeing" / "node" / "bin" / "node", Path.home() / ".local" / "bin" / "node"):
        if p.is_file():
            return p
    return None


def loader_files():
    return sorted((REPO / "templates").glob("*/loader.js"))


class TemplateSelfTest(unittest.TestCase):
    def test_all_templates_pass_contract_and_lifecycle(self):
        templates = loader_files() + [
            REPO / "templates" / "full-page" / "web" / "index.html",
            REPO / "templates" / "full-page" / "web" / "tokens-bridge.css",
        ]
        self.assertEqual(len(loader_files()), 5)
        for path in templates:
            findings = ui_contract.check_file(path)
            self.assertEqual(findings, [], "%s 未通过契约: %s" % (path, findings))

    def test_all_js_templates_pass_node_check_and_cli(self):
        js_files = loader_files()
        html_files = [REPO / "templates" / "full-page" / "web" / "index.html"]
        node = find_node()
        self.assertIsNotNone(node)
        for p in js_files:
            r = subprocess.run([str(node), "--check", str(p)], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, "%s node --check 失败: %s" % (p, r.stderr))
        cli = run_py(REPO / "scripts" / "check.py", [str(p) for p in js_files + html_files])
        self.assertEqual(cli.returncode, 0, "check.py 对合规模板失败:\n%s\n%s" % (cli.stdout, cli.stderr))

    def test_package_plugin_state_mjs_syntax(self):
        node = find_node()
        mjs = REPO / "templates" / "plugin-package" / "host" / "plugin-state.mjs"
        r = subprocess.run([str(node), "--check", str(mjs)], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)


class ContractNegativeTest(unittest.TestCase):
    def setUp(self):
        self.left = (REPO / "templates" / "left-entry" / "loader.js").read_text(encoding="utf-8")
        self.right = (REPO / "templates" / "right-entry" / "loader.js").read_text(encoding="utf-8")
        self.sit = (REPO / "templates" / "session-info-entry" / "loader.js").read_text(encoding="utf-8")
        self.widget = (REPO / "templates" / "side-widget" / "loader.js").read_text(encoding="utf-8")
        self.page_js = (REPO / "templates" / "full-page" / "loader.js").read_text(encoding="utf-8")
        self.page_html = (REPO / "templates" / "full-page" / "web" / "index.html").read_text(encoding="utf-8")

    def assertHas(self, text, rid, path="loader.js"):
        findings = ui_contract.check_text(text, path=path)
        ids = rule_ids(findings)
        self.assertIn(rid, ids, "期望包含 %s，实际只有 %s: %s" % (rid, ids, findings))
        for f in findings:
            self.assertTrue(f.get("message") and f.get("fix"), "每条违规必须有 message 与 fix: %s" % f)

    def test_svg_colors_forbidden(self):
        self.assertHas(self.left.replace('stroke="currentColor"', 'stroke="#24bfa4"', 1), "KPK-SVG-COLOR")
        self.assertHas(self.left.replace('fill="none"', 'fill="#ff0000"', 1), "KPK-SVG-COLOR")
        self.assertHas(self.left.replace('stroke="currentColor"', 'stroke="red"', 1), "KPK-SVG-COLOR")
        self.assertHas(self.left.replace(".kpi-side-entry > svg {", ".kpi-side-entry > svg {\n  stroke: rgb(36,191,164);", 1), "KPK-SVG-COLOR")

    def test_svg_root_fill_none_and_size(self):
        self.assertHas(self.left.replace('fill="none"', "", 1), "KPK-SVG-ICON")
        self.assertHas(self.left.replace('width="16" height="16"', 'width="24" height="24"', 1), "KPK-SVG-ICON")
        self.assertHas(self.left.replace('stroke-linecap="round"', 'stroke-linecap="butt"', 1), "KPK-SVG-ICON")
        self.assertHas(self.left.replace('stroke-width="1.5"', 'stroke-width="2"', 1), "KPK-SVG-ICON")

    def test_font_size_whitelist(self):
        for px in ("10px", "11px", "15px", "18px"):
            self.assertHas(self.left.replace("font-size: var(--text-sm);", "font-size: %s;" % px, 1), "KPK-FONT-SIZE")

    def test_font_weight_and_color_tokens(self):
        self.assertHas(self.left.replace("font-weight: var(--weight-medium)", "font-weight: 700", 1), "KPK-FONT-WEIGHT")
        self.assertHas(self.left.replace("background: transparent;", "background: #24bfa4;", 1), "KPK-COLOR-TOKEN")
        self.assertHas(self.left.replace("color: var(--color-text);", "color: #24bfa4;", 1), "KPK-COLOR-TOKEN")

    def test_marker_idempotency_and_multi_violations(self):
        no_marker = self.left.replace("@kpk-ui kind=left-entry", "no-marker-here")
        self.assertHas(no_marker, "KPK-MARKER")
        multi = no_marker.replace('stroke="currentColor"', 'stroke="#24bfa4"', 1).replace(
            "font-size: var(--text-sm);", "font-size: 15px;", 1
        )
        ids = rule_ids(ui_contract.check_text(multi, path="loader.js"))
        for rid in ("KPK-MARKER", "KPK-SVG-COLOR", "KPK-FONT-SIZE"):
            self.assertIn(rid, ids, "多违规场景漏报 %s: %s" % (rid, ids))
        no_guard = "\n".join(line for line in self.left.splitlines() if "window.__" not in line)
        self.assertHas(no_guard, "KPK-IDEMPOTENT")
        no_click = self.left.replace("addEventListener('click'", "removeEventListener('click'")
        self.assertHas(no_click, "KPK-CLICK")

    def test_legacy_kpi_marker_still_recognized(self):
        legacy = self.left.replace("@kpk-ui kind=left-entry", "@kpi-ui kind=left-entry")
        self.assertEqual(ui_contract.check_text(legacy, path="loader.js"), [])
        legacy_html = self.page_html.replace('name="kpk-ui:kind"', 'name="kpi-ui:kind"')
        self.assertEqual(ui_contract.check_text(legacy_html, path="web/index.html"), [])

    def test_lifecycle_decoy_outside_teardown_rejected(self):
        # 删掉 teardown 内的定时器清理与状态复位，仅在全局别处置入 clearInterval / mounted = false 诱饵字符串
        start = self.left.index("function teardown() {")
        brace = self.left.index("{", start)
        depth = 0
        end = None
        for i in range(brace, len(self.left)):
            if self.left[i] == "{":
                depth += 1
            elif self.left[i] == "}":
                depth -= 1
                if depth == 0:
                    end = i + 1
                    break
        fn = self.left[start:end]
        weak_fn = fn.replace("clearAllTimers();", "").replace("mounted = false;", "")
        decoy = self.left[:start] + weak_fn + self.left[end:] + "\nfunction decoy(){ clearInterval(1); var mounted = false; }\n"
        self.assertHas(decoy, "KPK-LIFECYCLE")

    def test_lifecycle_required_for_dom_loaders(self):
        for name, text in (("left", self.left), ("right", self.right), ("sit", self.sit), ("widget", self.widget), ("page", self.page_js)):
            self.assertHas(text.replace("function isPluginEnabled", "function checkPluginState", 1), "KPK-LIFECYCLE", path=name + ".js")
            self.assertHas(text.replace("clearInterval", "noopTimer"), "KPK-LIFECYCLE", path=name + ".js")
            self.assertHas(text.replace("function teardown", "function cleanupPage", 1), "KPK-LIFECYCLE", path=name + ".js")

    def test_left_entry_rules(self):
        bad_anchor = self.left.replace("aside.side", "aside.fake").replace("button.search", "button.fake").replace(".side-footer", ".fake-footer")
        self.assertHas(bad_anchor, "KPK-LEFT-STRUCT")
        self.assertHas(self.left.replace("示例面板", "这是一个超长十二字面板标签"), "KPK-LEFT-STRUCT")
        self.assertHas(self.left.replace("box-shadow: var(--p-focus-ring)", "box-shadow: none"), "KPK-LEFT-STATE")
        self.assertHas(self.left.replace("background: var(--sb-hover)", "background: transparent"), "KPK-LEFT-STATE")
        self.assertHas(self.left.replace("padding: 8px calc(var(--sb-pad-x) - var(--sb-inset))", "padding: 4px 10px"), "KPK-LEFT-STYLE")

    def test_right_entry_rules(self):
        self.assertHas(self.right.replace("height: 32px;", "height: 40px;", 1), "KPK-RIGHT-STYLE")
        no_disabled = re.sub(r"[^{}]*:disabled[^{}]*\{[^}]*\}", "", self.right)
        self.assertHas(no_disabled, "KPK-RIGHT-STATE")
        self.assertHas(self.right.replace("line-height: 20px;", "line-height: 24px;", 1), "KPK-RIGHT-STYLE")

    def test_session_info_rules(self):
        self.assertHas(self.sit.replace("color: var(--color-text-faint)", "color: var(--color-text)", 1), "KPK-SIT-STYLE")
        self.assertHas(self.sit.replace("padding: var(--space-3) var(--space-4) var(--space-4)", "padding: 8px", 1), "KPK-SIT-STYLE")
        self.assertHas(self.sit.replace("margin: var(--space-05) calc(-1 * var(--space-2))", "margin: 2px 0", 1), "KPK-SIT-STYLE")
        no_disabled = re.sub(r"[^{}]*:disabled[^{}]*\{[^}]*\}", "", self.sit)
        self.assertHas(no_disabled, "KPK-SIT-STATE")

    def test_side_widget_root_and_children(self):
        self.assertHas(self.widget.replace("font-family: var(--font-ui);", "font-family: Arial, sans-serif;", 1), "KPK-FONT-FAMILY")
        self.assertHas(self.widget.replace("font-family: var(--font-ui);", "", 1), "KPK-WIDGET-ROOT")
        css_start = self.widget.index("CSS = `") + len("CSS = `")
        idx = self.widget.index("`", css_start)
        bad_child = self.widget[:idx] + "\n.kpiw-badge { font-size: 11px; color: #24bfa4; font-weight: 700; }\n" + self.widget[idx:]
        ids = rule_ids(ui_contract.check_text(bad_child, path="widget.js"))
        for rid in ("KPK-FONT-SIZE", "KPK-COLOR-TOKEN", "KPK-FONT-WEIGHT"):
            self.assertIn(rid, ids, "side-widget 子项违规漏检 %s: %s" % (rid, ids))
        with_bad_button = self.widget.replace('<button type="button"', "<button", 1)
        self.assertHas(with_bad_button, "KPK-WIDGET-CHILD")

    def test_full_page_overlay_and_web_rules(self):
        self.assertHas(self.page_js.replace("'Escape'", "'Enter'"), "KPK-PAGE-OVERLAY")
        self.assertHas(self.page_js.replace('role="region"', 'role="dialog"'), "KPK-PAGE-OVERLAY")
        self.assertHas(re.sub(r'aria-label="[^"]*"', 'aria-label=""', self.page_js, count=1), "KPK-PAGE-OVERLAY")
        target = "createElement('iframe')"
        idx = self.page_js.index(target)
        extra = self.page_js[:idx] + "var extra = document.createElement('iframe');\n" + self.page_js[idx:]
        self.assertHas(extra, "KPK-PAGE-IFRAME")

        self.assertHas(re.sub(r'<meta\s+name="color-scheme"[^>]*>', "", self.page_html), "KPK-PAGE-HTML", path="web/index.html")
        self.assertHas(self.page_html.replace("tokens-bridge.css", "other.css"), "KPK-PAGE-HTML", path="web/index.html")
        self.assertHas(re.sub(r"@media\s*\([^)]*max-width:\s*560px\)\s*\{[^}]*\}", "", self.page_html), "KPK-PAGE-HTML", path="web/index.html")
        self.assertHas(self.page_html.replace("<title>示例面板</title>", "<title></title>"), "KPK-PAGE-HTML", path="web/index.html")

    def test_kpk_node_bin_env_priority(self):
        import sys, tempfile
        with tempfile.TemporaryDirectory() as td:
            fake_bin = Path(td) / "fake-node"
            log_file = Path(td) / "called.txt"
            fake_bin.write_text("#!/bin/sh\necho \"$@\" > '%s'\nexit 0\n" % str(log_file), encoding="utf-8")
            fake_bin.chmod(0o755)
            env = {"KPK_NODE_BIN": str(fake_bin), "PATH": "/nonexistent-dir"}
            code = "import sys; sys.path.insert(0, %r); import ui_contract, os; print(len(ui_contract.check_js_syntax('const x=1;')))" % str(REPO / "scripts")
            r = subprocess.run([sys.executable, "-c", code], env=env, capture_output=True, text=True, timeout=15)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual(r.stdout.strip(), "0")
            self.assertTrue(log_file.is_file(), "KPK_NODE_BIN 指定的 node 未被调用")

    def test_standalone_css_and_color_mix(self):
        self.assertHas(".bad-btn { font-size: 15px; }", "KPK-FONT-SIZE", path="standalone.css")
        self.assertHas(self.left.replace("background: transparent;", "background: red;", 1), "KPK-COLOR-TOKEN")
        self.assertHas(self.left.replace("background: transparent;", "background: var(--brand-red);", 1), "KPK-COLOR-TOKEN")
        self.assertHas(self.left.replace("background: transparent;", "background: color-mix(in srgb, red 50%, transparent);", 1), "KPK-COLOR-TOKEN")
        self.assertHas(self.sit.replace("border: 0;", "border: 1px solid rebeccapurple;", 1), "KPK-COLOR-TOKEN")
        self.assertNotIn("KPK-COLOR-TOKEN", rule_ids(ui_contract.check_text(
            self.left.replace("background: var(--sb-selected);", "background: color-mix(in srgb, var(--color-selected) 75%, transparent);"),
            path="loader.js",
        )))
        token_css = (REPO / "templates" / "full-page" / "web" / "tokens-bridge.css").read_text(encoding="utf-8")
        self.assertEqual(ui_contract.check_text(token_css, path="tokens-bridge.css"), [])


if __name__ == "__main__":
    unittest.main()
