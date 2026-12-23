import json
from pathlib import Path
import unittest

from _util import REPO, load_module, rule_ids, run_py

ui_contract = load_module("ui_contract", REPO / "scripts" / "ui_contract.py")


class ManifestContractTests(unittest.TestCase):
    def setUp(self):
        self.root_text = (REPO / "kimi.plugin.json").read_text(encoding="utf-8")
        self.root_obj = json.loads(self.root_text)
        self.pkg_dir = REPO / "templates" / "plugin-package"
        self.pkg_text = (self.pkg_dir / "kimi.plugin.json").read_text(encoding="utf-8")

    def assertManifestHas(self, obj, expected_id, plugin_root=None, check_dir_name=False):
        text = obj if isinstance(obj, str) else json.dumps(obj, ensure_ascii=False)
        findings = ui_contract.check_manifest(text, plugin_root=plugin_root, check_dir_name=check_dir_name)
        ids = rule_ids(findings)
        self.assertIn(expected_id, ids, "期望 %s，实际 %s: %s" % (expected_id, ids, findings))

    def test_valid_manifests_pass(self):
        self.assertEqual(ui_contract.check_manifest(self.root_text, plugin_root=REPO), [])
        self.assertEqual(
            ui_contract.check_manifest(self.pkg_text, plugin_root=self.pkg_dir, check_dir_name=False),
            [],
        )
        cli = run_py(REPO / "scripts" / "check.py", [
            str(REPO / "kimi.plugin.json"),
            str(self.pkg_dir / "kimi.plugin.json"),
        ])
        self.assertEqual(cli.returncode, 0, cli.stdout + cli.stderr)

    def test_invalid_json_and_name_and_version(self):
        self.assertManifestHas("{bad json", "KPK-MANIFEST-JSON")
        for bad_name in ("bad name", "中文名", "", "bad/name"):
            obj = dict(self.root_obj, name=bad_name)
            self.assertManifestHas(obj, "KPK-MANIFEST-NAME", plugin_root=REPO)
        for bad_ver in ("1.0", "v1.2.0", "1.2.3.4", "", "01.0.0", "1.0.0-alpha..1", "1.0.0-01"):
            obj = dict(self.root_obj, version=bad_ver)
            self.assertManifestHas(obj, "KPK-MANIFEST-VERSION", plugin_root=REPO)

    def test_required_display_fields_and_forbidden_fields(self):
        obj = dict(self.root_obj)
        del obj["license"]
        self.assertManifestHas(obj, "KPK-MANIFEST-FIELD", plugin_root=REPO)

        obj = json.loads(self.root_text)
        obj["interface"]["displayName"] = "   "
        self.assertManifestHas(obj, "KPK-MANIFEST-FIELD", plugin_root=REPO)

        for bad_key in ("tools", "apps", "inject", "configFile", "config_file", "bootstrap"):
            obj = dict(self.root_obj)
            obj[bad_key] = {}
            self.assertManifestHas(obj, "KPK-MANIFEST-FORBIDDEN", plugin_root=REPO)

    def test_skills_commands_paths_within_root(self):
        obj = dict(self.root_obj, skills="./../escape")
        self.assertManifestHas(obj, "KPK-MANIFEST-PATH", plugin_root=REPO)
        self.assertManifestHas(obj, "KPK-MANIFEST-PATH", plugin_root=None)

        obj = dict(self.root_obj, mcpServers={"x": {"command": "node", "cwd": "./../out"}})
        self.assertManifestHas(obj, "KPK-MANIFEST-MCP", plugin_root=None)

        obj = dict(self.root_obj, mcpServers={"x": {"command": "bin/server"}})
        self.assertManifestHas(obj, "KPK-MANIFEST-MCP", plugin_root=REPO)

        obj = dict(self.root_obj, skills=["./skills/", "skills-no-dot"])
        self.assertManifestHas(obj, "KPK-MANIFEST-PATH", plugin_root=REPO)

        obj = dict(self.root_obj, systemPromptPath="./no-such-file.md")
        self.assertManifestHas(obj, "KPK-MANIFEST-PATH", plugin_root=REPO)

    def test_mcp_servers_rules(self):
        obj = json.loads(self.root_text)
        obj["mcpServers"] = {"bad": {"command": "/usr/bin/node", "args": ["./x.js"], "cwd": "/tmp"}}
        self.assertManifestHas(obj, "KPK-MANIFEST-MCP", plugin_root=REPO)

        obj = json.loads(self.root_text)
        obj["mcpServers"] = {"bad": {"command": "node", "cwd": "../outside"}}
        self.assertManifestHas(obj, "KPK-MANIFEST-MCP", plugin_root=REPO)

        obj = json.loads(self.root_text)
        obj["mcpServers"] = {"ok": {"command": "node", "args": ["./server.mjs"], "cwd": "./"}}
        findings = ui_contract.check_manifest(json.dumps(obj), plugin_root=REPO)
        self.assertNotIn("KPK-MANIFEST-MCP", rule_ids(findings))

    def test_manifest_hooks_rules(self):
        bad_hooks = [
            [{"event": "NotAnEvent", "command": "python3 x.py", "timeout": 5}],
            [{"event": "PreToolUse", "command": "python3 x.py", "timeout": 999}],
            [{"event": "PreToolUse", "command": "python3 x.py", "timeout": "5"}],
            [{"event": "PreToolUse", "command": "", "timeout": 5}],
            [{"event": "PreToolUse", "command": "python3 x.py", "timeout": 5, "cwd": "./"}],
        ]
        for h in bad_hooks:
            obj = dict(self.root_obj, hooks=h)
            self.assertManifestHas(obj, "KPK-MANIFEST-HOOKS", plugin_root=REPO)

    def test_prompt_size_limit_and_dir_name(self):
        obj = dict(self.root_obj, systemPrompt="字" * 12000)
        self.assertManifestHas(obj, "KPK-MANIFEST-PROMPT", plugin_root=REPO)

        # 模拟 installed managed 目录名与 manifest name 不一致
        fake_managed = REPO / "build" / "test-managed-tmp" / "wrong-dir-id"
        fake_managed.mkdir(parents=True, exist_ok=True)
        try:
            obj = dict(self.root_obj)
            self.assertManifestHas(
                obj, "KPK-MANIFEST-NAME",
                plugin_root=fake_managed, check_dir_name=True,
            )
        finally:
            import shutil
            shutil.rmtree(str(REPO / "build" / "test-managed-tmp"), ignore_errors=True)


class ManifestV030RulesTests(unittest.TestCase):
    def setUp(self):
        import tempfile
        self._td = tempfile.TemporaryDirectory()
        self.addCleanup(self._td.cleanup)
        self.tmp = Path(self._td.name)
        self.base = json.loads((REPO / "kimi.plugin.json").read_text(encoding="utf-8"))

    def make_plugin(self, name="plug"):
        root = self.tmp / name
        (root / "commands").mkdir(parents=True, exist_ok=True)
        (root / "skills" / "foo").mkdir(parents=True, exist_ok=True)
        (root / "skills" / "foo" / "SKILL.md").write_text("---\nname: foo\ndescription: f\n---\n# foo\n", encoding="utf-8")
        (root / "skills" / "bar-dir").mkdir(parents=True, exist_ok=True)
        (root / "skills" / "bar-dir" / "SKILL.md").write_text("---\nname: bar-custom\ndescription: b\n---\n# b\n", encoding="utf-8")
        obj = dict(self.base, skills="./skills/")
        mpath = root / "kimi.plugin.json"
        mpath.write_text(json.dumps(obj, ensure_ascii=False), encoding="utf-8")
        return root, obj

    def check(self, obj, root):
        return ui_contract.check_manifest(json.dumps(obj, ensure_ascii=False), plugin_root=root)

    def test_skills_agents_dir_type_and_commands_file_type(self):
        root, obj = self.make_plugin()
        (root / "manifest-copy.json").write_text("{}\n", encoding="utf-8")
        for field, val in (("skills", "./skills/foo/SKILL.md"), ("agents", "./skills/foo/SKILL.md"), ("commands", "./manifest-copy.json")):
            bad = dict(obj, **{field: val})
            self.assertIn("KPK-MANIFEST-PATH", rule_ids(self.check(bad, root)), "%s 非目录/非 md 文件应被拦" % field)

        ok_md = dict(obj, commands="./README.md")
        (root / "README.md").write_text("# hi\n", encoding="utf-8")
        self.assertNotIn("KPK-MANIFEST-PATH", rule_ids(self.check(ok_md, root)))

    def test_undeclared_skills_dir_not_auto_scanned(self):
        root, obj = self.make_plugin()
        undeclared = dict(obj)
        del undeclared["skills"]
        self.assertIn("KPK-MANIFEST-SKILLS", rule_ids(self.check(undeclared, root)))

        declared = dict(obj, skills="./skills/")
        self.assertNotIn("KPK-MANIFEST-SKILLS", rule_ids(self.check(declared, root)))

        empty_root = self.tmp / "empty-plug"
        (empty_root / "skills").mkdir(parents=True)
        undeclared_empty = dict(obj)
        del undeclared_empty["skills"]
        self.assertNotIn("KPK-MANIFEST-SKILLS", rule_ids(self.check(undeclared_empty, empty_root)))

    def test_session_start_validation(self):
        root, obj = self.make_plugin()
        for good_skill in ("foo", "bar-custom"):
            good = dict(obj, sessionStart={"skill": good_skill})
            self.assertNotIn("KPK-MANIFEST-SESSIONSTART", rule_ids(self.check(good, root)), good_skill)

        for bad_ss in (
            {"skill": "myplug:foo"},
            {"skill": "missing-skill"},
            {"skill": ""},
            {},
            "foo",
        ):
            bad = dict(obj, sessionStart=bad_ss)
            self.assertIn("KPK-MANIFEST-SESSIONSTART", rule_ids(self.check(bad, root)), repr(bad_ss))

        no_fs = dict(obj, sessionStart={"skill": "foo"})
        self.assertNotIn("KPK-MANIFEST-SESSIONSTART", rule_ids(ui_contract.check_manifest(json.dumps(no_fs), plugin_root=None)))

    def test_root_skill_fallback_and_shadowed_manifest_rejected(self):
        root, obj = self.make_plugin()
        manual_fb = dict(obj, rootSkillFallback=True)
        self.assertIn("KPK-MANIFEST-FIELD", rule_ids(self.check(manual_fb, root)))

        (root / ".kimi-plugin").mkdir()
        (root / ".kimi-plugin" / "plugin.json").write_text(json.dumps(obj, ensure_ascii=False), encoding="utf-8")
        self.assertIn("KPK-MANIFEST-FIELD", rule_ids(self.check(obj, root)))

        # 只有 .kimi-plugin/plugin.json 时，check.py 应把插件根识别为其上一级目录而非 .kimi-plugin 目录
        (root / "kimi.plugin.json").unlink()
        r = run_py(REPO / "scripts" / "check.py", [str(root / ".kimi-plugin" / "plugin.json")])
        self.assertEqual(r.returncode, 0, "单 .kimi-plugin/plugin.json 应按正确插件根检查: %s %s" % (r.stdout, r.stderr))

    def test_symlink_outside_root_rejected(self):
        root, obj = self.make_plugin()
        outside = self.tmp / "outside"
        outside.mkdir()
        link = root / "escape-link"
        try:
            link.symlink_to(outside, target_is_directory=True)
        except OSError as exc:
            self.skipTest("symlink 不可用: %s" % exc)
        self.assertIn("KPK-MANIFEST-SYMLINK", rule_ids(self.check(obj, root)))

        link.unlink()
        inside = root / "inside-link"
        inside.symlink_to(root / "skills", target_is_directory=True)
        self.assertNotIn("KPK-MANIFEST-SYMLINK", rule_ids(self.check(obj, root)))

    def test_transport_non_string_rejected(self):
        root, obj = self.make_plugin()
        for bad_t in (123, True, None, ["stdio"]):
            bad = dict(obj, mcpServers={"x": {"transport": bad_t, "command": "node"}})
            self.assertIn("KPK-MANIFEST-MCP", rule_ids(self.check(bad, root)), "transport=%r 必须被拦" % bad_t)

    def test_session_start_nested_case_and_root_fallback(self):
        root, obj = self.make_plugin()
        (root / "skills" / "parent" / "child").mkdir(parents=True)
        (root / "skills" / "parent" / "SKILL.md").write_text(
            "---\nname: parent\nmetadata:\n  has-sub-skill: true\n---\n# p\n", encoding="utf-8"
        )
        (root / "skills" / "parent" / "child" / "SKILL.md").write_text("---\nname: child\n---\n# c\n", encoding="utf-8")
        (root / "skills" / "no-fm").mkdir()
        (root / "skills" / "no-fm" / "SKILL.md").write_text("# no frontmatter\n", encoding="utf-8")

        for good_s in ("parent.child", "child", "FOO", "no-fm"):
            good = dict(obj, sessionStart={"skill": good_s})
            self.assertNotIn("KPK-MANIFEST-SESSIONSTART", rule_ids(self.check(good, root)), good_s)

        root_only = self.tmp / "root-only-plug"
        root_only.mkdir()
        (root_only / "SKILL.md").write_text("---\nname: root-skill\ndescription: r\n---\n", encoding="utf-8")
        root_obj = dict(obj, sessionStart={"skill": "root-skill"})
        del root_obj["skills"]
        self.assertNotIn("KPK-MANIFEST-SESSIONSTART", rule_ids(self.check(root_obj, root_only)))

    def test_mcp_transport_url_and_node_runtime_rules(self):
        root, obj = self.make_plugin()
        for bad_mcp in (
            {"x": {"transport": "websocket", "url": "http://127.0.0.1:1"}},
            {"x": {}},
            {"x": {"transport": "stdio"}},
            {"x": {"transport": "http", "url": "not-a-url"}},
            {"x": {"transport": "sse"}},
        ):
            self.assertIn("KPK-MANIFEST-MCP", rule_ids(self.check(dict(obj, mcpServers=bad_mcp), root)), repr(bad_mcp))

        for good_mcp in (
            {"x": {"url": "http://127.0.0.1:8080/mcp", "auth": "oauth"}},
            {"x": {"transport": "sse", "url": "https://example.com/sse"}},
            {"x": {"command": "node", "args": ["./server.mjs"]}},
            {"x": {"transport": "stdio", "command": "./host/mcp-server.sh", "cwd": "./"}},
        ):
            (root / "host").mkdir(exist_ok=True)
            srv = root / "host" / "mcp-server.sh"
            srv.write_text("#!/bin/sh\n", encoding="utf-8")
            self.assertNotIn("KPK-MANIFEST-MCP", rule_ids(self.check(dict(obj, mcpServers=good_mcp), root)), repr(good_mcp))


if __name__ == "__main__":
    unittest.main()
