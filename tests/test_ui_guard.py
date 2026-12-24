import hashlib
import json
import os
from pathlib import Path
import re
import time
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

    def env(self, extra=None):
        e = {
            "KPK_STATE_DIR": str(self.state_dir),
            "KPK_PLUGIN_ROOT": str(self.plugin_root),
        }
        if extra:
            e.update(extra)
        return e

    def call_hook(self, subcmd, payload=None, raw=None, env_extra=None):
        return run_py(self.hook, [subcmd], env_extra=self.env(env_extra), stdin_data=payload, raw_stdin=raw)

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
        out = []
        for line in f.read_text(encoding="utf-8").splitlines():
            try:
                out.append(json.loads(line))
            except ValueError:
                pass
        return out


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

    def test_session_end_cleanup_and_stale_pruning(self):
        self.record_skill("session_end_me")
        self.assertTrue(self.state_file("session_end_me").is_file())
        r = self.call_hook("cleanup-session", {"hook_event_name": "SessionEnd", "session_id": "session_end_me"})
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertFalse(self.state_file("session_end_me").is_file(), "SessionEnd 应删除本会话闸门 1 状态")

        stale = self.state_file("stale_8_days")
        stale.write_text('{"plugin":"kimi-plugin-kit"}', encoding="utf-8")
        old_ts = time.time() - 8 * 86400
        os.utime(str(stale), (old_ts, old_ts))
        fresh = self.state_file("fresh_now")
        self.record_skill("fresh_now")
        self.assertFalse(stale.exists(), "写状态时应顺手清理 7 天以上孤儿状态文件")
        self.assertTrue(fresh.exists())

    def test_audit_log_rotation_keeps_bounded(self):
        self.state_dir.mkdir(parents=True, exist_ok=True)
        big = self.state_dir / "audit.jsonl"
        with big.open("wb") as f:
            chunk = b'{"pad":1}\n' * 600000  # > 5MB
            f.write(chunk)
        self.record_skill("rot_sess")
        root = self.make_plugin("rotp")
        r = self.call_hook("pretool-edit", {
            "session_id": "rot_sess", "tool_name": "Write",
            "tool_input": {"path": str(root / "desktop" / "loader.js"), "content": self.left_template},
        })
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertTrue((self.state_dir / "audit.1.jsonl").is_file(), "超过 5MB 应轮转为 audit.1.jsonl")
        self.assertLess(big.stat().st_size, 1024 * 1024)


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

    def test_plugin_context_paths_controlled_and_source_repo_not_exempt(self):
        root = self.make_plugin("ctx")
        for rel in ("desktop/loader.js", "web/index.html"):
            r = self.call_hook("pretool-edit", {
                "session_id": "s_no_skill", "cwd": str(root), "tool_name": "Write",
                "tool_input": {"path": rel, "content": "console.log('x');"},
            })
            self.assertEqual(r.returncode, 2, r.stderr)
            self.assertIn('Skill(skill="%s:' % PLUGIN_ID, r.stderr)
            self.assertIn(PLUGIN_ID, r.stderr)

        # kit 自身/源仓不再豁免闸门 2（模板本身也必须符合规范）
        fake_src = self.tmp / "fake-source-repo"
        (fake_src / "templates").mkdir(parents=True)
        src_file = fake_src / "templates" / "sample.js"
        src_file.write_text(self.left_template, encoding="utf-8")
        env = self.env({"KPK_SOURCE_REPO_DIR": str(fake_src)})
        r_g1 = run_py(self.hook, ["pretool-edit"], env_extra=env, stdin_data={
            "session_id": "s_src_check", "tool_name": "Edit",
            "tool_input": {"path": str(src_file), "old_string": "示例面板", "new_string": "样例面板"},
        })
        self.assertEqual(r_g1.returncode, 2, "模板文件属于受控 loader，未过闸门 1 时应拦截")

        self.record_skill("s_src_check")
        r_bad = run_py(self.hook, ["pretool-edit"], env_extra=env, stdin_data={
            "session_id": "s_src_check", "tool_name": "Edit",
            "tool_input": {"path": str(src_file), "old_string": 'stroke="currentColor"', "new_string": 'stroke="#24bfa4"'},
        })
        self.assertEqual(r_bad.returncode, 2, "源仓模板彩色违规应被闸门 2 拦截")
        self.assertIn("KPK-SVG-COLOR", r_bad.stderr)

        r_ok = run_py(self.hook, ["pretool-edit"], env_extra=env, stdin_data={
            "session_id": "s_src_check", "tool_name": "Edit",
            "tool_input": {"path": str(src_file), "old_string": "示例面板", "new_string": "样例面板"},
        })
        self.assertEqual(r_ok.returncode, 0, r_ok.stderr)

    def test_explicit_new_and_legacy_marker_controlled(self):
        for marker in ("/* @kpk-ui kind=left-entry */", "/* @kpi-ui kind=left-entry */"):
            p = self.tmp / ("random-" + str(len(marker)) + "-" + ("new" if "kpk" in marker else "old")) / "loader.js"
            p.parent.mkdir(parents=True)
            r = self.call_hook("pretool-edit", {
                "session_id": "s_no_skill", "tool_name": "Write",
                "tool_input": {"path": str(p), "content": marker + "\n"},
            })
            self.assertEqual(r.returncode, 2, r.stderr)

    def test_markerless_loader_named_file_in_scripts_checked(self):
        root = self.make_plugin("p_mark")
        target = root / "scripts" / "left-entry.js"
        target.parent.mkdir(parents=True)
        content = self.left_template.replace("@kpk-ui kind=left-entry", "no-marker").replace("aside.side", "aside.sidehost")
        self.record_skill("s_mark")
        r = self.call_hook("pretool-edit", {
            "session_id": "s_mark", "cwd": str(root), "tool_name": "Write",
            "tool_input": {"path": str(target), "content": content},
        })
        self.assertEqual(r.returncode, 2, "文件名含 loader 且无标记时必须由闸门 2 报 KPK-MARKER")
        self.assertIn("KPK-MARKER", r.stderr)

    def test_backend_script_role_syntax_only_without_gate1(self):
        root = self.make_plugin("p_backend")
        srv = root / "scripts" / "host" / "server.mjs"
        srv.parent.mkdir(parents=True)
        # 无 Skill 状态也允许写合法后端 .mjs（不弹 loader 规则）
        good = "import http from 'node:http';\nexport function create() { return http.createServer(); }\n"
        r = self.call_hook("pretool-edit", {
            "session_id": "s_back", "cwd": str(root), "tool_name": "Write",
            "tool_input": {"path": str(srv), "content": good},
        })
        self.assertEqual(r.returncode, 0, "后端 .mjs 脚本不应被索要 loader 契约或闸门 1: %s" % r.stderr)

        bad = "import http from 'node:http';\nconst = ;\n"
        r2 = self.call_hook("pretool-edit", {
            "session_id": "s_back", "cwd": str(root), "tool_name": "Write",
            "tool_input": {"path": str(srv), "content": bad},
        })
        self.assertEqual(r2.returncode, 2, "后端 .mjs 语法错误应被闸门 2 拦截: %s" % r2.stderr)
        self.assertIn("KPK-JS-SYNTAX", r2.stderr)

        srv_js = root / "scripts" / "host" / "util.js"
        r3 = self.call_hook("pretool-edit", {
            "session_id": "s_back", "cwd": str(root), "tool_name": "Write",
            "tool_input": {"path": str(srv_js), "content": "export const fn = () => 1;\n"},
        })
        self.assertEqual(r3.returncode, 0, "插件内非 loader 命名的普通 .js 工具脚本只做语法检查: %s" % r3.stderr)

    def test_gate2_multi_violations_and_version_tolerant_state_audit(self):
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

        # kit 升级导致状态记录版本与当前版本不同：仍放行（闸门 2 实时用最新规则检查内容）
        st = self.state_file(sid)
        obj = json.loads(st.read_text(encoding="utf-8"))
        obj["version"] = "0.0.0-mismatch"
        st.write_text(json.dumps(obj), encoding="utf-8")
        r_ver = self.call_hook("pretool-edit", {
            "session_id": sid, "tool_name": "Write",
            "tool_input": {"path": str(target), "content": self.left_template},
        })
        self.assertEqual(r_ver.returncode, 0, "闸门 1 不应与 kit 补丁版本死绑: %s" % r_ver.stderr)

        # 完全无状态仍拦
        r_nostate = self.call_hook("pretool-edit", {
            "session_id": "totally_unknown_sid", "tool_name": "Write",
            "tool_input": {"path": str(target), "content": self.left_template},
        })
        self.assertEqual(r_nostate.returncode, 2)

        r = self.call_hook("pretool-edit", {
            "session_id": sid, "tool_name": "Write",
            "tool_input": {"path": str(target), "content": self.left_template},
        })
        self.assertEqual(r.returncode, 0, r.stderr)
        target.write_bytes(self.left_template.encode("utf-8"))
        lines = self.audit_lines()
        self.assertTrue(lines)
        self.assertEqual(lines[-1]["preview_sha256"], hashlib.sha256(target.read_bytes()).hexdigest())

    def test_style_only_nonblocking_and_exact_exemption_with_audit(self):
        root = self.make_plugin("p_style")
        target = root / "desktop" / "loader.js"
        sid = "s_style"
        self.record_skill(sid)

        style_only = self.left_template.replace("示例面板", "这是一个超长十二字面板标签")
        r1 = self.call_hook("pretool-edit", {
            "session_id": sid, "tool_name": "Write",
            "tool_input": {"path": str(target), "content": style_only},
        })
        self.assertEqual(r1.returncode, 0, "仅 style 级 label 字数提示不应阻断写入: %s" % r1.stderr)
        lines = self.audit_lines()
        self.assertTrue(lines and lines[-1].get("style_only"), "style-only 放行应记录 style_only 审计: %s" % lines[-1:])

        # error 级视觉红线（彩色 SVG）默认仍拦截；带精确豁免注释才放行，且审计记录豁免
        color_bad = self.left_template.replace('stroke="currentColor"', 'stroke="#24bfa4"', 1)
        r2 = self.call_hook("pretool-edit", {
            "session_id": sid, "tool_name": "Write",
            "tool_input": {"path": str(target), "content": color_bad},
        })
        self.assertEqual(r2.returncode, 2, "核心单色 SVG 红线未豁免时仍应硬拦")

        r_partial = self.call_hook("pretool-edit", {
            "session_id": sid, "tool_name": "Write",
            "tool_input": {"path": str(target), "content": "/* @kpk-style-exempt: KPK-SVG-COLOR 部分豁免 */\n" + color_bad},
        })
        self.assertEqual(r_partial.returncode, 2, "只豁免伴随规则之一时其余 error 仍应拦截")

        exempted = (
            "/* @kpk-style-exempt: KPK-SVG-COLOR 测试业务提示色 */\n"
            "/* @kpk-style-exempt: KPK-SVG-ICON 配套描边说明 */\n"
        ) + color_bad
        r3 = self.call_hook("pretool-edit", {
            "session_id": sid, "tool_name": "Write",
            "tool_input": {"path": str(target), "content": exempted},
        })
        self.assertEqual(r3.returncode, 0, "精确豁免注释匹配的 error 应由 Hook 放行: %s" % r3.stderr)
        last = self.audit_lines()[-1]
        self.assertIn("KPK-SVG-COLOR", last.get("exempted", []), last)

        # check.py 默认严格审计仍报该违规，--respect-exemptions 才过滤
        target.write_text(exempted, encoding="utf-8")
        rc_strict = run_py(REPO / "scripts" / "check.py", [str(target)])
        self.assertEqual(rc_strict.returncode, 1, "check.py 默认必须严格报告已豁免项，防交付假绿")
        rc_resp = run_py(REPO / "scripts" / "check.py", [str(target), "--respect-exemptions"])
        self.assertEqual(rc_resp.returncode, 0, rc_resp.stdout)

    def test_check_py_session_id_attestation_unblocks_gate1(self):
        root = self.make_plugin("p_att")
        target = root / "desktop" / "loader.js"
        sid = "session_attest_1"
        before = self.call_hook("pretool-edit", {
            "session_id": sid, "tool_name": "Write",
            "tool_input": {"path": str(target), "content": self.left_template},
        })
        self.assertEqual(before.returncode, 2, "自证前未加载 Skill 应拦")

        r_chk = run_py(REPO / "scripts" / "check.py", [
            str(REPO / "kimi.plugin.json"), "--session-id", sid,
        ], env_extra=self.env())
        self.assertEqual(r_chk.returncode, 0, r_chk.stdout + r_chk.stderr)
        self.assertIn(str(self.state_dir), r_chk.stdout, "自证输出应打印实际状态目录供核对")
        self.assertTrue(self.state_file(sid).is_file(), "--session-id 应写入闸门 1 状态文件")

        after = self.call_hook("pretool-edit", {
            "session_id": sid, "tool_name": "Write",
            "tool_input": {"path": str(target), "content": self.left_template},
        })
        self.assertEqual(after.returncode, 0, "自证后 Hook 闸门 1 应通过: %s" % after.stderr)

    def test_state_dir_uses_kimi_code_home_consistently_with_check_py(self):
        kh = self.tmp / "custom-kimi-home"
        (kh / "plugins").mkdir(parents=True)
        env = {"KIMI_CODE_HOME": str(kh), "KPK_PLUGIN_ROOT": str(self.plugin_root), "KPK_STATE_DIR": ""}
        # KPK_STATE_DIR 空字符串视为未设置
        sid = "sid_kh_consistency"
        r_chk = run_py(REPO / "scripts" / "check.py", [
            str(REPO / "kimi.plugin.json"), "--session-id", sid,
        ], env_extra=env)
        self.assertEqual(r_chk.returncode, 0, r_chk.stderr)
        expected = kh / "kpk-guard-state" / (sid + ".json")
        self.assertTrue(expected.is_file(), "KIMI_CODE_HOME 设置时 check.py 与 Hook 应共用同一状态目录")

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

    def test_no_personal_hardcoded_paths_or_project_special_cases(self):
        txt = self.hook.read_text(encoding="utf-8")
        for bad in ("TV project", "activation-mint", "kimi-code-monitor", "kimi-plugin-ui"):
            self.assertNotIn(bad, txt, "ui_guard.py 不应硬编码个人项目特例 %s" % bad)


class IndexHtmlScriptGuardTests(HookTestBase):
    def make_index_html(self, sub=None):
        p = sub or (self.tmp / "Fake.app" / "Contents" / "Resources" / "desktop-dist" / "index.html")
        p.parent.mkdir(parents=True, exist_ok=True)
        html = (
            '<html><head><script src="/boot.js"></script>'
            '<script type="module" src="/assets/main.js"></script>'
            '<script src="/tvmint/loader.js?v=oldhash"></script>'
            "</head><body><div id=\"app\"></div></body></html>"
        )
        p.write_text(html, encoding="utf-8")
        return p, html

    def test_edit_write_add_script_blocked_even_with_skill_state(self):
        p, orig = self.make_index_html()
        r = self.call_hook("pretool-edit", {
            "session_id": "s_inj1", "tool_name": "Write",
            "tool_input": {"path": str(p), "content": orig.replace("</head>", '<script src="/evil/loader.js"></script></head>')},
        })
        self.assertEqual(r.returncode, 2, "新增 script 标签应被拦: %s" % r.stderr)
        self.assertIn("desktop-dist/index.html", r.stderr)
        self.assertIn("路线", r.stderr)
        self.assertNotIn("入口使用官方 commands 斜杠命令与插件 Hook", r.stderr)
        self.assertEqual(p.read_text(encoding="utf-8"), orig)

        sid = "s_inj2"
        self.record_skill(sid)
        r2 = self.call_hook("pretool-edit", {
            "session_id": sid, "tool_name": "Edit",
            "tool_input": {"path": str(p), "old_string": "</head>", "new_string": '<script src="/evil2.js"></script></head>'},
        })
        self.assertEqual(r2.returncode, 2)
        self.assertEqual(p.read_text(encoding="utf-8"), orig)

    def test_non_script_edit_removal_and_existing_query_bump_allowed(self):
        p, orig = self.make_index_html()
        r = self.call_hook("pretool-edit", {
            "session_id": "s_ok1", "tool_name": "Edit",
            "tool_input": {"path": str(p), "old_string": '<div id="app">', "new_string": '<div id="app">x'},
        })
        self.assertEqual(r.returncode, 0, r.stderr)
        r2 = self.call_hook("pretool-edit", {
            "session_id": "s_ok2", "tool_name": "Edit",
            "tool_input": {"path": str(p), "old_string": '<script src="/boot.js"></script>', "new_string": ""},
        })
        self.assertEqual(r2.returncode, 0, r2.stderr)

        # 修改已有标签的 ?v= 哈希或属性（src pathname 不变）不应被当成新增脚本拦截
        r3 = self.call_hook("pretool-edit", {
            "session_id": "s_ok3", "tool_name": "Edit",
            "tool_input": {"path": str(p), "old_string": "/tvmint/loader.js?v=oldhash", "new_string": "/tvmint/loader.js?v=newhash999"},
        })
        self.assertEqual(r3.returncode, 0, "已有标签仅改 ?v= 版本参数不应误拦: %s" % r3.stderr)
        r4 = self.call_hook("pretool-edit", {
            "session_id": "s_ok4", "tool_name": "Edit",
            "tool_input": {"path": str(p), "old_string": '<script src="/boot.js">', "new_string": '<script defer src="/boot.js">'},
        })
        self.assertEqual(r4.returncode, 0, "已有标签加 defer 属性不应误拦: %s" % r4.stderr)

    def test_real_bundle_scope_and_env_override(self):
        plain = self.tmp / "plain-fixture" / "desktop-dist" / "index.html"
        p, orig = self.make_index_html(plain)
        r = self.call_hook("pretool-edit", {
            "session_id": "s_fx", "tool_name": "Write",
            "tool_input": {"path": str(p), "content": orig.replace("</head>", '<script src="/x.js"></script></head>')},
        })
        self.assertEqual(r.returncode, 0, "非真实应用包、也未指定环境变量的 fixture 不应触发启动页防呆: %s" % r.stderr)

        r_env = run_py(self.hook, ["pretool-edit"], env_extra=self.env({"KPK_DESKTOP_DIST_DIR": str(plain.parent)}), stdin_data={
            "session_id": "s_fx2", "tool_name": "Write",
            "tool_input": {"path": str(p), "content": orig.replace("</head>", '<script src="/x.js"></script></head>')},
        })
        self.assertEqual(r_env.returncode, 2, "显式设置 KPK_DESKTOP_DIST_DIR 时应启用该目录启动页防呆")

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


class MarkerRemovalDowngradeTests(HookTestBase):
    def test_removing_disk_marker_does_not_downgrade_loader_to_script(self):
        root = self.make_plugin("p_demote")
        target = root / "scripts" / "foo.js"
        target.parent.mkdir(parents=True)
        target.write_text(self.left_template, encoding="utf-8")
        self.assertIn("@kpk-ui kind=left-entry", target.read_text(encoding="utf-8"))

        no_marker_plain = "const cleanValue = 1;\nconsole.log(cleanValue);\n"
        # 1) 无 Skill 状态：删除磁盘原标记后仍应被闸门 1 拦截（不能降级成 script 直接放行）
        r1 = self.call_hook("pretool-edit", {
            "session_id": "s_demote_no_state", "cwd": str(root), "tool_name": "Write",
            "tool_input": {"path": str(target), "content": no_marker_plain},
        })
        self.assertEqual(r1.returncode, 2, "删除磁盘已有契约标记不得把 loader 降级为 script 跳过闸门 1: %s" % r1.stderr)

        # 2) 有 Skill 状态：预览缺少标记必须被闸门 2 报 KPK-MARKER
        self.record_skill("s_demote_with_state")
        r2 = self.call_hook("pretool-edit", {
            "session_id": "s_demote_with_state", "cwd": str(root), "tool_name": "Write",
            "tool_input": {"path": str(target), "content": no_marker_plain},
        })
        self.assertEqual(r2.returncode, 2, "删除标记后必须报 KPK-MARKER 拦截: %s" % r2.stderr)
        self.assertIn("KPK-MARKER", r2.stderr)


if __name__ == "__main__":
    unittest.main()
