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


if __name__ == "__main__":
    unittest.main()
