import hashlib
import json
from pathlib import Path
import re
import tempfile
import unittest

from _util import PLUGIN_ID, REPO, VERSION, load_module, run_py

ui_guard = load_module("ui_guard", REPO / "hooks" / "ui_guard.py")


class HookTestBase(unittest.TestCase):
    def setUp(self):
        self._td = tempfile.TemporaryDirectory()
        self.addCleanup(self._td.cleanup)
        self.tmp = Path(self._td.name)
        self.state_dir = self.tmp / "state"
        self.plugin_root = self.tmp / "installed-plugin-root"
        (self.plugin_root / "skills" / PLUGIN_ID).mkdir(parents=True)
        (self.plugin_root / "kimi.plugin.json").write_text(
            json.dumps({"name": PLUGIN_ID, "version": VERSION}, ensure_ascii=False), encoding="utf-8"
        )
        (self.plugin_root / "skills" / PLUGIN_ID / "SKILL.md").write_text(
            "---\nname: %s\n---\n# 规范\n" % PLUGIN_ID, encoding="utf-8"
        )
        self.hook = REPO / "hooks" / "ui_guard.py"
        self.left_template = (REPO / "templates" / "left-entry" / "loader.js").read_text(encoding="utf-8")

    def env(self):
        return {
            "KPK_STATE_DIR": str(self.state_dir),
            "KPK_PLUGIN_ROOT": str(self.plugin_root),
        }

    def call_hook(self, subcmd, payload=None, raw=None):
        return run_py(self.hook, [subcmd], env_extra=self.env(), stdin_data=payload, raw_stdin=raw)

    def make_plugin(self, name="plug"):
        root = self.tmp / name
        (root / "desktop").mkdir(parents=True)
        (root / "kimi.plugin.json").write_text('{"name":"fixture","version":"1.0.0"}', encoding="utf-8")
        return root

    def state_file(self, sid):
        safe = re.sub(r"[^A-Za-z0-9_-]", "", sid) or "unknown"
        return self.state_dir / (safe + ".json")

    def record_skill(self, sid, skill=None, extra=None, expect_ok=True):
        if skill is None:
            skill = "%s:%s" % (PLUGIN_ID, PLUGIN_ID)
        payload = {
            "hook_event_name": "PostToolUse",
            "session_id": sid,
            "tool_name": "Skill",
            "tool_input": {"skill": skill},
            "tool_output": 'Skill "%s" loaded inline. Follow its instructions.' % skill,
        }
        if extra:
            payload.update(extra)
        r = self.call_hook("record-skill", payload)
        self.assertEqual(r.returncode, 0, r.stderr)
        sf = self.state_file(sid)
        if expect_ok:
            self.assertTrue(sf.is_file(), "成功 Skill 后应写状态文件，未找到 %s" % sf)
            return json.loads(sf.read_text(encoding="utf-8"))
        return sf

    def audit_lines(self):
        f = self.state_dir / "audit.jsonl"
        if not f.is_file():
            return []
        return [json.loads(line) for line in f.read_text(encoding="utf-8").splitlines() if line.strip()]


class RecordSkillTests(HookTestBase):
    def test_success_writes_state_with_plugin_version(self):
        for name_arg in ("%s:%s" % (PLUGIN_ID, PLUGIN_ID), PLUGIN_ID):
            sid = "session_abc_" + ("q" if ":" in name_arg else "b")
            data = self.record_skill(sid, skill=name_arg, expect_ok=True)
            self.assertEqual(data["version"], VERSION)
            self.assertEqual(data["plugin"], PLUGIN_ID)

    def test_failure_and_other_skill_do_not_overwrite(self):
        sf = self.state_file("session_keep")
        self.record_skill("session_keep", expect_ok=True)
        before = sf.read_bytes()
        self.record_skill("session_keep", extra={"tool_output": "ERROR: Tool execution failed."}, expect_ok=False)
        self.record_skill("session_keep", extra={"error": {"message": "boom"}}, expect_ok=False)
        self.record_skill("session_keep", extra={"hook_event_name": "PostToolUseFailure", "error": {"message": "x"}, "tool_output": None}, expect_ok=False)
        self.record_skill("session_keep", skill="other-plugin:other-skill", expect_ok=False)
        self.assertEqual(sf.read_bytes(), before)

    def test_bad_input_and_path_traversal_safe(self):
        self.assertEqual(self.call_hook("record-skill", raw="{bad").returncode, 0)
        r = self.call_hook("record-skill", {
            "hook_event_name": "PostToolUse", "session_id": "../../evil", "tool_name": "Skill",
            "tool_input": {"skill": PLUGIN_ID}, "tool_output": "Skill loaded",
        })
        self.assertEqual(r.returncode, 0)
        self.assertFalse((self.tmp / "evil.json").exists())


class PreviewParityTests(HookTestBase):
    def test_edit_preview_matches_literals_and_failure_cases(self):
        self.assertEqual(
            ui_guard.compute_edit_preview("alpha\nbeta\ngamma\n", "beta\ngamma", "BETA\nGAMMA", False),
            "alpha\nBETA\nGAMMA\n",
        )
        self.assertEqual(
            ui_guard.compute_edit_preview("标题行\r\nfont-size: var(--text-sm);\r\n尾行\r\n", "font-size: var(--text-sm);", "font-size: 15px;", False),
            "标题行\r\nfont-size: 15px;\r\n尾行\r\n",
        )
        self.assertIsNone(ui_guard.compute_edit_preview("abc abc", "abc", "x", False))
        self.assertIsNone(ui_guard.compute_edit_preview("abc", "zzz", "x", False))
        self.assertIsNone(ui_guard.compute_edit_preview("abc", "abc", "abc", False))
        self.assertIsNone(ui_guard.compute_edit_preview("abc", "", "x", False))
        self.assertIsNone(ui_guard.compute_edit_preview("abc", "abc", 123, False))

    def test_invalid_utf8_on_disk_edit_exits0_no_audit(self):
        root = self.make_plugin("nonutf8")
        target = root / "desktop" / "loader.js"
        target.write_bytes(b"// \xff\xfe invalid utf8\n")
        sid = "s_utf8"
        self.record_skill(sid)
        r = self.call_hook("pretool-edit", {
            "session_id": sid, "tool_name": "Edit",
            "tool_input": {"path": str(target), "old_string": "a", "new_string": "b"},
        })
        self.assertEqual(r.returncode, 0)
        self.assertEqual(self.audit_lines(), [])


class PreToolEditGateTests(HookTestBase):
    def test_non_controlled_fast_pass(self):
        targets = [
            self.tmp / "README.md",
            self.tmp / "docs" / "DESIGN.md",
            self.tmp / "script.py",
            self.tmp / "electron-app" / "desktop" / "main.js",
            self.tmp / "web-app" / "web" / "index.html",
            self.tmp / "react-comp" / "view.js",
        ]
        for t in targets:
            t.parent.mkdir(parents=True, exist_ok=True)
            content = "console.log('hi');" if t.suffix == ".js" else "hello"
            if t.name == "view.js":
                content = "export const x = '<div class=\"session-info\">x</div>';"
            if t.suffix == ".md" and t.parent.name == "docs":
                content = "# 规范\n正文讨论 @kpk-ui kind=left-entry 与 <svg> 示例\n"
            r = self.call_hook("pretool-edit", {
                "session_id": "s1", "tool_name": "Write",
                "tool_input": {"path": str(t), "content": content},
            })
            self.assertEqual(r.returncode, 0, "%s 不应被拦: %s" % (t, r.stderr))
        self.assertEqual(self.audit_lines(), [])

    def test_plugin_context_paths_controlled_and_source_repo_excluded(self):
        root = self.make_plugin("ctx")
        for rel in ("desktop/loader.js", "web/index.html"):
            r = self.call_hook("pretool-edit", {
                "session_id": "s_no_skill", "cwd": str(root), "tool_name": "Write",
                "tool_input": {"path": rel, "content": "console.log('x');"},
            })
            self.assertEqual(r.returncode, 2, r.stderr)
            self.assertIn("Skill(skill=", r.stderr)
            self.assertIn(PLUGIN_ID, r.stderr)

        # 源仓路径排除（使用环境变量指定的源仓根测试）
        fake_src = self.tmp / "fake-source-repo"
        (fake_src / "templates").mkdir(parents=True)
        src_file = fake_src / "templates" / "sample.js"
        src_file.write_text(self.left_template, encoding="utf-8")
        env = dict(self.env())
        env["KPK_SOURCE_REPO_DIR"] = str(fake_src)
        r = run_py(self.hook, ["pretool-edit"], env_extra=env, stdin_data={
            "session_id": "s_no_skill", "tool_name": "Edit",
            "tool_input": {"path": str(src_file), "old_string": "示例面板", "new_string": "坏内容"},
        })
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_explicit_new_and_legacy_marker_controlled(self):
        for marker in ("/* @kpk-ui kind=left-entry */", "/* @kpi-ui kind=left-entry */"):
            p = self.tmp / ("random-" + str(len(marker)) + "-" + ("new" if "kpk" in marker else "old")) / "loader.js"
            p.parent.mkdir(parents=True)
            r = self.call_hook("pretool-edit", {
                "session_id": "s_no_skill", "tool_name": "Write",
                "tool_input": {"path": str(p), "content": marker + "\n"},
            })
            self.assertEqual(r.returncode, 2, r.stderr)

    def test_gate2_multi_violations_and_pass_audit(self):
        root = self.make_plugin("p2")
        target = root / "desktop" / "loader.js"
        sid = "session_gate_test"
        self.record_skill(sid)

        bad_content = "const s = `<button style=\"font-size:15px\"><svg stroke=\"#24bfa4\"></svg>坏按钮</button>`;\n"
        r = self.call_hook("pretool-edit", {
            "session_id": sid, "tool_name": "Write",
            "tool_input": {"path": str(target), "content": bad_content},
        })
        self.assertEqual(r.returncode, 2, r.stderr)
        for rid in ("KPK-MARKER", "KPK-SVG-COLOR", "KPK-FONT-SIZE"):
            self.assertIn(rid, r.stderr)
        self.assertFalse(target.exists())

        wrong_ver_state = self.state_file(sid)
        obj = json.loads(wrong_ver_state.read_text(encoding="utf-8"))
        obj["version"] = "0.0.0-mismatch"
        wrong_ver_state.write_text(json.dumps(obj), encoding="utf-8")
        r = self.call_hook("pretool-edit", {
            "session_id": sid, "tool_name": "Write",
            "tool_input": {"path": str(target), "content": self.left_template},
        })
        self.assertEqual(r.returncode, 2)

        self.record_skill(sid)
        r = self.call_hook("pretool-edit", {
            "session_id": sid, "tool_name": "Write",
            "tool_input": {"path": str(target), "content": self.left_template},
        })
        self.assertEqual(r.returncode, 0, r.stderr)
        target.write_bytes(self.left_template.encode("utf-8"))
        lines = self.audit_lines()
        self.assertTrue(lines)
        self.assertEqual(lines[-1]["preview_sha256"], hashlib.sha256(target.read_bytes()).hexdigest())

    def test_crlf_bypass_closed_and_parity(self):
        root = self.make_plugin("p3")
        target = root / "desktop" / "loader.js"
        sid = "session_crlf"
        self.record_skill(sid)
        crlf_bytes = self.left_template.replace("\n", "\r\n").encode("utf-8")
        target.write_bytes(crlf_bytes)

        r = self.call_hook("pretool-edit", {
            "session_id": sid, "tool_name": "Edit",
            "tool_input": {"path": str(target), "old_string": "font-size: var(--text-sm);", "new_string": "font-size: 15px;"},
        })
        self.assertEqual(r.returncode, 2, "CRLF 传 LF 的违规 Edit 不得绕过闸门 2: %s" % r.stderr)
        self.assertIn("KPK-FONT-SIZE", r.stderr)
        self.assertEqual(target.read_bytes(), crlf_bytes)

        self.assertEqual(self.left_template.count("示例面板"), 1, "模板 label 字面量应唯一以便精确 Edit")
        expected = crlf_bytes.decode("utf-8").replace("\r\n", "\n").replace("示例面板", "样例面板", 1)
        expected_crlf = expected.replace("\n", "\r\n").encode("utf-8")
        r = self.call_hook("pretool-edit", {
            "session_id": sid, "tool_name": "Edit",
            "tool_input": {"path": str(target), "old_string": "示例面板", "new_string": "样例面板"},
        })
        self.assertEqual(r.returncode, 0, r.stderr)
        target.write_bytes(expected_crlf)
        self.assertEqual(hashlib.sha256(target.read_bytes()).hexdigest(), self.audit_lines()[-1]["preview_sha256"])

    def test_edit_native_failure_cases_exit0_no_audit(self):
        root = self.make_plugin("p4")
        target = root / "desktop" / "loader.js"
        target.write_text("foo\nfoo\nbar\n", encoding="utf-8")
        sid = "session_fail_cases"
        self.record_skill(sid)
        for extra in (
            {"old_string": "missing_xyz", "new_string": "a"},
            {"old_string": "foo", "new_string": "a"},
            {"old_string": "bar", "new_string": "bar"},
        ):
            ti = {"path": str(target)}
            ti.update(extra)
            r = self.call_hook("pretool-edit", {"session_id": sid, "tool_name": "Edit", "tool_input": ti})
            self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.audit_lines(), [])


class IndexHtmlScriptGuardTests(HookTestBase):
    def make_index_html(self):
        p = self.tmp / "fake-app" / "desktop-dist" / "index.html"
        p.parent.mkdir(parents=True, exist_ok=True)
        html = '<html><head><script src="/boot.js"></script><script type="module" src="/assets/main.js"></script></head><body><div id="app"></div></body></html>'
        p.write_text(html, encoding="utf-8")
        return p, html

    def test_edit_write_add_script_blocked_even_with_skill_state(self):
        p, orig = self.make_index_html()
        # 无 Skill 状态 Write 新增 script → 拦截
        r = self.call_hook("pretool-edit", {
            "session_id": "s_inj1", "tool_name": "Write",
            "tool_input": {"path": str(p), "content": orig.replace("</head>", '<script src="/evil/loader.js"></script></head>')},
        })
        self.assertEqual(r.returncode, 2, "新增 script 标签应被拦: %s" % r.stderr)
        self.assertIn("desktop-dist/index.html", r.stderr)
        self.assertEqual(p.read_text(encoding="utf-8"), orig)

        # 有合法 Skill 状态 Edit 新增 script → 同样拦截（不受加载 Skill 豁免）
        sid = "s_inj2"
        self.record_skill(sid)
        r2 = self.call_hook("pretool-edit", {
            "session_id": sid, "tool_name": "Edit",
            "tool_input": {"path": str(p), "old_string": "</head>", "new_string": '<script src="/evil2.js"></script></head>'},
        })
        self.assertEqual(r2.returncode, 2, "加载 Skill 后也不能手动往 index.html 塞 script")
        self.assertEqual(p.read_text(encoding="utf-8"), orig)

    def test_non_script_edit_or_removal_allowed(self):
        p, orig = self.make_index_html()
        # 非 script 修改无状态直接放行
        r = self.call_hook("pretool-edit", {
            "session_id": "s_ok1", "tool_name": "Edit",
            "tool_input": {"path": str(p), "old_string": '<div id="app">', "new_string": '<div id="app">x'},
        })
        self.assertEqual(r.returncode, 0, r.stderr)
        # 删除已有 script 标签不被本规则拦截
        r2 = self.call_hook("pretool-edit", {
            "session_id": "s_ok2", "tool_name": "Edit",
            "tool_input": {"path": str(p), "old_string": '<script src="/boot.js"></script>', "new_string": ""},
        })
        self.assertEqual(r2.returncode, 0, r2.stderr)

    def test_bash_script_injection_blocked(self):
        p, _ = self.make_index_html()
        self.record_skill("s_bash_inj")
        for cmd in (
            "sed -i 's|</head>|<script src=\"/x.js\"></script></head>|' %s" % p,
            "echo '<script src=\"/x.js\"></script>' >> %s" % p,
            "cat > %s <<'EOF'\n<script src=\"/x.js\"></script>\nEOF" % p,
        ):
            r = self.call_hook("pretool-bash", {"session_id": "s_bash_inj", "tool_name": "Bash", "tool_input": {"command": cmd}})
            self.assertEqual(r.returncode, 2, "Bash 直写塞 script 应被拦: %s (%s)" % (cmd, r.stderr))

    def test_bash_no_false_positive_on_quoted_python_strings(self):
        # 普通 Bash 跑 Python 脚本，其字符串里含有路径、<script> 和 > 符号但无 shell 重定向指向 index.html 时不得误拦
        cmd = (
            "python3 -c \"from pathlib import Path; p=Path('/tmp/some/desktop-dist/index.html'); "
            "t='<html><script src=\\\"x\\\"></script></html>'; p.write_text(t if 1>0 else t)\""
        )
        r = self.call_hook("pretool-bash", {"session_id": "s_no_fp", "tool_name": "Bash", "tool_input": {"command": cmd}})
        self.assertEqual(r.returncode, 0, "引号内字符串的 > 和路径不得误报为 shell 重定向: %s" % r.stderr)


class PreToolBashTests(HookTestBase):
    def test_bash_narrow_overwrite_and_sed_variants(self):
        root = self.make_plugin("bashp")
        loader = root / "desktop" / "loader.js"
        blocked = [
            "cat > %s <<'EOF'\nx\nEOF" % loader,
            "cat >> %s" % loader,
            "echo hi | tee %s" % loader,
            "sed -i 's/a/b/' %s %s" % (loader, root / "o1.js"),
            "sed -i 's/a/b/' %s %s %s" % (root / "o1.js", loader, root / "o2.js"),
            "sed -i -e's/a/b/' %s" % loader,
            "sed -i --expression='s/a/b/' %s" % loader,
            "sed -i -e 's/a/b/' %s %s" % (root / "o1.js", loader),
        ]
        for cmd in blocked:
            r = self.call_hook("pretool-bash", {"session_id": "sb", "tool_name": "Bash", "tool_input": {"command": cmd}})
            self.assertEqual(r.returncode, 2, "应拦 Bash 覆写: %s (%s)" % (cmd, r.stderr))

        self.record_skill("sb")
        r = self.call_hook("pretool-bash", {"session_id": "sb", "tool_name": "Bash", "tool_input": {"command": "echo x > %s" % loader}})
        self.assertEqual(r.returncode, 2)
        self.assertIn("Edit/Write", r.stderr)

        for cmd in ("npm test", "node scripts/install.mjs", "python3 check.py %s" % loader, "cat %s" % loader, "sed -i 's/a/b/' %s %s" % (root / "o1.js", root / "o2.js")):
            r = self.call_hook("pretool-bash", {"session_id": "sb", "tool_name": "Bash", "tool_input": {"command": cmd}})
            self.assertEqual(r.returncode, 0, "不应误拦 %s: %s" % (cmd, r.stderr))


if __name__ == "__main__":
    unittest.main()
