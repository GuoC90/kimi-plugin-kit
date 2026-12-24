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
        left_with_only_toggle = no_click.replace("addEventListener('kpi-fullpage:state'", "addEventListener('kpi-left-entry:toggle'")
        self.assertHas(left_with_only_toggle, "KPK-CLICK")
        page_only_toggle = (
            "/* @kpk-ui kind=full-page */\n"
            "if (window.__tBoot) { return; } window.__tBoot = true;\n"
            "window.addEventListener('kpi-left-entry:toggle', function () {});\n"
        )
        ids_toggle = rule_ids(ui_contract.check_text(page_only_toggle, path="page.js"))
        self.assertNotIn("KPK-CLICK", ids_toggle, "full-page 监听左栏 toggle 事件即满足点击开关契约: %s" % ids_toggle)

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
            self.assertHas(text.replace("clearInterval", "noopTimer").replace("clearTimeout", "noopTimeout"), "KPK-LIFECYCLE", path=name + ".js")
            self.assertHas(text.replace("function teardown", "function cleanupPage", 1), "KPK-LIFECYCLE", path=name + ".js")

    def test_left_entry_rules(self):
        bad_anchor = self.left.replace("aside.side", "aside.fake").replace("button.search", "button.fake").replace(".side-footer", ".fake-footer")
        self.assertHas(bad_anchor, "KPK-LEFT-STRUCT")
        long_label = self.left.replace("示例面板", "这是一个超长十二字面板标签")
        fs = ui_contract.check_text(long_label, path="loader.js")
        self.assertIn("KPK-STYLE-LABEL", rule_ids(fs), fs)
        self.assertNotIn("KPK-LEFT-STRUCT", rule_ids(fs), "纯 label 字数提示不应再误报结构违规: %s" % fs)
        self.assertEqual([f.get("level") for f in fs if f["rule_id"] == "KPK-STYLE-LABEL"], ["style"])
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
        self.assertEqual(
            [f for f in ui_contract.check_text(self.page_js, path="loader.js") if f.get("level", "error") == "error"],
            [], "0.5.0 full-page 模板应 0 error: %s" % self.page_js[:0],
        )
        # 不允许顶部栏骨架与顶栏按钮文案
        with_header = self.page_js.replace('<div class="kpi-overlay-body"></div>', '<div class="kpi-overlay-header"></div><div class="kpi-overlay-body"></div>')
        self.assertHas(with_header, "KPK-PAGE-OVERLAY")
        self.assertHas(self.page_js + "\n/* 返回对话 */\n", "KPK-PAGE-OVERLAY")
        self.assertHas(self.page_js + "\n/* 在独立窗口打开 */\n", "KPK-PAGE-OVERLAY")
        # 必须占满左栏右侧空间：fixed + top/right/bottom 0 + body flex:1
        for decl in ("position: fixed;", "top: 0;", "right: 0;", "bottom: 0;"):
            self.assertHas(self.page_js.replace(decl, "", 1), "KPK-PAGE-OVERLAY", path="full-page.js")
        self.assertHas(self.page_js.replace("flex: 1;", "flex: 0;", 1), "KPK-PAGE-OVERLAY", path="full-page.js")
        target = "createElement('iframe')"
        idx = self.page_js.index(target)
        extra = self.page_js[:idx] + "var extra = document.createElement('iframe');\n" + self.page_js[idx:]
        self.assertHas(extra, "KPK-PAGE-IFRAME")

        for variant in (
            re.sub(r'<meta\s+name="color-scheme"[^>]*>', "", self.page_html),
            self.page_html.replace("tokens-bridge.css", "other.css"),
            re.sub(r"@media\s*\([^)]*max-width:\s*560px\)\s*\{[^}]*\}", "", self.page_html),
        ):
            fs = ui_contract.check_text(variant, path="web/index.html")
            self.assertIn("KPK-PAGE-STYLE", rule_ids(fs), fs)
            self.assertEqual([f.get("level") for f in fs if f["rule_id"] == "KPK-PAGE-STYLE"], ["style"])
        fs_meta_missing = ui_contract.check_text(re.sub(r'<meta\s+name="viewport"[^>]*>', "", self.page_html), path="web/index.html")
        self.assertIn("KPK-PAGE-HTML", rule_ids(fs_meta_missing))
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


class ContractV040Tests(unittest.TestCase):
    def setUp(self):
        self.left = (REPO / "templates" / "left-entry" / "loader.js").read_text(encoding="utf-8")

    def test_lifecycle_arrow_functions_and_settimeout_accepted(self):
        t = self.left.replace("setInterval", "setTimeout").replace("clearInterval", "clearTimeout")
        ids = rule_ids(ui_contract.check_text(t, path="loader.js"))
        self.assertNotIn("KPK-LIFECYCLE", ids, "setTimeout+clearTimeout 轮询不应被误判缺生命周期: %s" % ids)

        a = self.left.replace("function isPluginEnabled() {", "var isPluginEnabled = () => {").replace(
            "function teardown() {", "var teardown = () => {"
        )
        ids2 = rule_ids(ui_contract.check_text(a, path="loader.js"))
        self.assertNotIn("KPK-LIFECYCLE", ids2, "箭头函数形式的 isPluginEnabled/teardown 不应误判缺失: %s" % ids2)

    def test_svg_dynamic_concat_dimensions_ignored_but_static_still_checked(self):
        dynamic = self.left.replace('width="16" height="16"', "width=\"' + size + '\" height=\"' + size + '\"")
        self.assertNotIn("KPK-SVG-ICON", rule_ids(ui_contract.check_text(dynamic, path="loader.js")))
        static_bad = self.left.replace('width="16" height="16"', 'width="20" height="20"')
        self.assertIn("KPK-SVG-ICON", rule_ids(ui_contract.check_text(static_bad, path="loader.js")))

    def test_classify_file_roles(self):
        root = Path("/tmp/fake-kpk-plugin")
        self.assertEqual(ui_contract.classify_file("kimi.plugin.json", "{}", plugin_root=root), "manifest")
        self.assertEqual(ui_contract.classify_file(".kimi-plugin/plugin.json", "{}", plugin_root=root), "manifest")
        self.assertEqual(ui_contract.classify_file("desktop/loader.js", "console.log(1)", plugin_root=root), "loader")
        self.assertEqual(ui_contract.classify_file("scripts/custom-loader.js", "console.log(1)", plugin_root=root), "loader")
        self.assertEqual(ui_contract.classify_file("scripts/host/server.mjs", "import http from 'node:http';", plugin_root=root), "script")
        self.assertEqual(ui_contract.classify_file("scripts/host/util.js", "export const a = 1;", plugin_root=root), "script")
        self.assertEqual(ui_contract.classify_file("anywhere/x.mjs", "/* @kpk-ui kind=left-entry */", plugin_root=root), "loader")
        self.assertEqual(ui_contract.classify_file("web/index.html", "<html></html>", plugin_root=root), "page")

    def test_mjs_cli_syntax_and_no_loader_false_positives(self):
        import tempfile, json
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            good = d / "server.mjs"
            good.write_text("import http from 'node:http';\nexport const x = 1;\n", encoding="utf-8")
            r = run_py(REPO / "scripts" / "check.py", [str(good)])
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertNotIn("KPK-MARKER", r.stdout)

            bad = d / "bad.mjs"
            bad.write_text("import http from 'node:http';\nvar x = ;\n", encoding="utf-8")
            r2 = run_py(REPO / "scripts" / "check.py", [str(bad)])
            self.assertEqual(r2.returncode, 1, r2.stdout)
            self.assertIn("KPK-JS-SYNTAX", r2.stdout)
            self.assertNotIn("KPK-LIFECYCLE", r2.stdout)

    def test_missing_js_runtime_reports_error_not_silent_pass(self):
        import sys, tempfile, json
        with tempfile.TemporaryDirectory() as td:
            base_env = {
                "PATH": "/nonexistent-dir-xyz",
                "KPK_NODE_BIN": "/nonexistent/node",
                "KPK_NO_ELECTRON_FALLBACK": "1",
                "HOME": td,
            }
            code = (
                "import sys, json; sys.path.insert(0, %r); import ui_contract; "
                "print(json.dumps(ui_contract.check_js_syntax('const x=1;', path='a.mjs')))"
            ) % str(REPO / "scripts")
            r1 = subprocess.run([sys.executable, "-c", code], env=base_env, capture_output=True, text=True, timeout=15)
            self.assertEqual(r1.returncode, 0, r1.stderr)
            fs = json.loads(r1.stdout.strip())
            self.assertTrue(fs and fs[0]["rule_id"] == "KPK-JS-RUNTIME" and fs[0]["level"] == "error", fs)

            env2 = dict(base_env, KPK_ALLOW_NO_NODE="1")
            r2 = subprocess.run([sys.executable, "-c", code], env=env2, capture_output=True, text=True, timeout=15)
            self.assertEqual(json.loads(r2.stdout.strip()), [])

    def test_directory_cli_auto_discovery_roles_and_exit_codes(self):
        import tempfile, json
        with tempfile.TemporaryDirectory() as td:
            root = Path(td) / "plug"
            (root / "scripts" / "host").mkdir(parents=True)
            mf = {
                "name": "dir-plug", "version": "1.0.0", "description": "d", "license": "MIT",
                "interface": {"displayName": "D", "shortDescription": "d"},
            }
            (root / "kimi.plugin.json").write_text(json.dumps(mf), encoding="utf-8")
            (root / "scripts" / "host" / "ok.mjs").write_text("export const ok = 1;\n", encoding="utf-8")
            (root / "scripts" / "host" / "bad.mjs").write_text("var z = ;\n", encoding="utf-8")
            (root / "scripts" / "foo-loader.js").write_text("var x = 1;\n", encoding="utf-8")

            r1 = run_py(REPO / "scripts" / "check.py", [str(root)])
            self.assertEqual(r1.returncode, 1, r1.stdout)
            self.assertIn("KPK-JS-SYNTAX", r1.stdout)
            self.assertIn("KPK-MARKER", r1.stdout, "插件内 loader 命名文件漏写标记时必须报 KPK-MARKER")
            rj = run_py(REPO / "scripts" / "check.py", [str(root), "--json"])
            jres = json.loads(rj.stdout)["files"]
            bad_key = next(k for k in jres if k.endswith("bad.mjs"))
            ok_key = next(k for k in jres if k.endswith("ok.mjs"))
            self.assertEqual([f["rule_id"] for f in jres[bad_key]], ["KPK-JS-SYNTAX"])
            self.assertEqual(jres[ok_key], [], "合法后端 ok.mjs 不应有任何误报: %s" % jres[ok_key])

            (root / "scripts" / "host" / "bad.mjs").unlink()
            (root / "scripts" / "foo-loader.js").unlink()
            (root / "web").mkdir()
            (root / "web" / "about.html").write_text(
                '<html><head><meta name="viewport" content="width=device-width"><title>关于</title></head><body>hi</body></html>',
                encoding="utf-8",
            )
            (root / "web" / "styles").mkdir(parents=True)
            (root / "web" / "styles" / "business.css").write_text(
                ".cta { background: #24bfa4; font-size: 15px; }\n", encoding="utf-8"
            )
            r2 = run_py(REPO / "scripts" / "check.py", [str(root)])
            self.assertEqual(r2.returncode, 0, "目录内普通 Web HTML 与未标记业务 CSS 不应被强制 full-page/loader token 规则: %s %s" % (r2.stdout, r2.stderr))
            # 显式单传未标记 CSS 仍按用户明确要求做 token 检查
            r_css_explicit = run_py(REPO / "scripts" / "check.py", [str(root / "web" / "styles" / "business.css")])
            self.assertEqual(r_css_explicit.returncode, 1, "显式检查未标记 CSS 仍应执行 token 规则")
            self.assertIn("KPK-COLOR-TOKEN", r_css_explicit.stdout)

            r_missing = run_py(REPO / "scripts" / "check.py", [str(d := Path(td) / "missing-file")])
            self.assertEqual(r_missing.returncode, 2)
            r_mixed = run_py(REPO / "scripts" / "check.py", [str(root), str(d)])
            self.assertEqual(r_mixed.returncode, 2, "路径不存在无论是否混合有效文件都统一 exit 2")

    def test_style_exemption_parser_rejects_wildcard(self):
        ex = ui_contract.extract_style_exemptions("/* @kpk-style-exempt: KPK-SVG-COLOR 业务提醒色 */")
        self.assertEqual(ex, {"KPK-SVG-COLOR"})
        ex2 = ui_contract.extract_style_exemptions("<!-- @kpk-style-exempt: KPK-STYLE-LABEL 名称固定 -->\n/* @kpk-style-exempt: * 全部放开 */")
        self.assertEqual(ex2, {"KPK-STYLE-LABEL"})


if __name__ == "__main__":
    unittest.main()
