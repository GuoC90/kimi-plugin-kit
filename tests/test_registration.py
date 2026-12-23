import json
from pathlib import Path
import shutil
import tempfile
import unittest

from _util import PLUGIN_ID, REPO, run_py

INSTALL_SCRIPT = REPO / "scripts" / "install-plugin.py"
CHECK_SCRIPT = REPO / "scripts" / "check.py"


class OfficialRegistrationGateTests(unittest.TestCase):
    def setUp(self):
        self._td = tempfile.TemporaryDirectory()
        self.addCleanup(self._td.cleanup)
        self.tmp = Path(self._td.name)
        self.src = self.tmp / "source"
        self.build_dir = self.tmp / "out" / "install-src"
        self.kimi_home = self.tmp / "kimi-home"
        (self.kimi_home / "plugins").mkdir(parents=True)
        (self.kimi_home / "plugins" / "installed.json").write_text(
            json.dumps({"version": 1, "plugins": []}), encoding="utf-8"
        )
        # 先打包出干净安装源
        r = run_py(INSTALL_SCRIPT, [
            "--source-dir", str(self.src) if self.src.exists() else str(REPO),
            "--build-dir", str(self.build_dir),
        ])
        # 用真实 REPO 打包后把自包含副本作为 src 便于篡改测试
        shutil.copytree(str(self.build_dir), str(self.src))
        r = run_py(INSTALL_SCRIPT, ["--source-dir", str(self.src), "--build-dir", str(self.build_dir)])
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.managed_dir = self.kimi_home / "plugins" / "managed" / PLUGIN_ID

    def write_installed(self, entry_obj):
        inst = self.kimi_home / "plugins" / "installed.json"
        inst.write_text(json.dumps({"version": 1, "plugins": [entry_obj]}, ensure_ascii=False), encoding="utf-8")

    def good_entry(self):
        return {
            "id": PLUGIN_ID,
            "root": str(self.managed_dir),
            "source": "local-path",
            "enabled": True,
            "installedAt": "2026-12-23T12:00:00.000Z",
            "updatedAt": "2026-12-23T12:00:00.000Z",
            "originalSource": str(self.build_dir),
        }

    def install_to_fake_managed(self, entry=None):
        shutil.copytree(str(self.build_dir), str(self.managed_dir), dirs_exist_ok=True)
        self.write_installed(entry or self.good_entry())

    def run_reg(self):
        return run_py(INSTALL_SCRIPT, [
            "--source-dir", str(self.src),
            "--build-dir", str(self.build_dir),
            "--check-registered",
            "--kimi-home", str(self.kimi_home),
        ])

    def test_unregistered_bare_skill_rejected_and_others_preserved(self):
        # 模拟只放了裸 Skill 目录而没官方注册
        bare_skill = self.kimi_home / "skills" / PLUGIN_ID
        bare_skill.mkdir(parents=True)
        (bare_skill / "SKILL.md").write_text("# 裸 skill\n", encoding="utf-8")
        r = self.run_reg()
        self.assertEqual(r.returncode, 1)
        self.assertIn("KPK-REGISTERED-ENTRY", r.stdout + r.stderr)
        self.assertIn("官方", r.stdout + r.stderr)

        # 安装记录存在但 root 不在官方 managed 下（指向源码目录）
        self.install_to_fake_managed()
        bad_root_entry = self.good_entry()
        bad_root_entry["root"] = str(self.src)
        self.write_installed(bad_root_entry)
        r2 = self.run_reg()
        self.assertEqual(r2.returncode, 1)
        self.assertIn("KPK-REGISTERED-ROOT", r2.stdout + r2.stderr)

    def test_enabled_flag_commands_and_sync_required(self):
        self.install_to_fake_managed()
        e = self.good_entry()
        del e["enabled"]
        self.write_installed(e)
        r1 = self.run_reg()
        self.assertEqual(r1.returncode, 1)
        self.assertIn("KPK-REGISTERED-ENABLED", r1.stdout + r1.stderr)

        # manifest 缺 commands 声明（在源与 managed 同步改也不允许交付）
        mf_src = self.src / "kimi.plugin.json"
        obj = json.loads(mf_src.read_text(encoding="utf-8"))
        del obj["commands"]
        mf_src.write_text(json.dumps(obj, ensure_ascii=False), encoding="utf-8")
        mf_m = self.managed_dir / "kimi.plugin.json"
        mf_m.write_text(json.dumps(obj, ensure_ascii=False), encoding="utf-8")
        # commands 目录文件仍在包内但 manifest 未声明 commands 字段
        self.write_installed(self.good_entry())
        r2 = self.run_reg()
        self.assertEqual(r2.returncode, 1)
        self.assertIn("KPK-REGISTERED-COMMANDS", r2.stdout + r2.stderr)

        # 恢复声明但 managed 内容与源不同步（改了源未重新官方安装）
        obj["commands"] = "./commands/"
        mf_src.write_text(json.dumps(obj, ensure_ascii=False), encoding="utf-8")
        mf_m.write_text(json.dumps({k: v for k, v in obj.items() if k != "commands"}, ensure_ascii=False), encoding="utf-8")
        r3 = self.run_reg()
        self.assertEqual(r3.returncode, 1)
        self.assertIn("KPK-REGISTERED-SYNC", r3.stdout + r3.stderr)

    def test_positive_official_registration_and_check_py_flag(self):
        self.install_to_fake_managed()
        r = self.run_reg()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

        cli = run_py(CHECK_SCRIPT, [
            str(self.src / "kimi.plugin.json"),
            "--require-registered",
            "--kimi-home", str(self.kimi_home),
        ])
        self.assertEqual(cli.returncode, 0, cli.stdout + cli.stderr)

        # 清空 installed.json 后 check.py --require-registered 必须失败
        self.write_installed_list([])
        cli2 = run_py(CHECK_SCRIPT, [
            str(self.src / "kimi.plugin.json"),
            "--require-registered",
            "--kimi-home", str(self.kimi_home),
        ])
        self.assertEqual(cli2.returncode, 1)
        self.assertIn("KPK-REGISTERED-ENTRY", cli2.stdout + cli2.stderr)

    def write_installed_list(self, arr):
        (self.kimi_home / "plugins" / "installed.json").write_text(
            json.dumps({"version": 1, "plugins": arr}), encoding="utf-8"
        )


class AltManifestRegistrationTests(unittest.TestCase):
    def test_alt_kimi_plugin_dir_manifest_passes_require_registered(self):
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            kh = tmp / "kimi-home"
            src = tmp / "alt-src"
            managed = kh / "plugins" / "managed" / "alt-plugin"
            (src / ".kimi-plugin").mkdir(parents=True)
            (src / "commands").mkdir()
            (src / "commands" / "hello.md").write_text("# hello\n", encoding="utf-8")
            manifest = {
                "name": "alt-plugin", "version": "1.0.0", "description": "alt", "license": "MIT",
                "commands": "./commands/",
                "interface": {"displayName": "Alt", "shortDescription": "alt"},
            }
            (src / ".kimi-plugin" / "plugin.json").write_text(json.dumps(manifest), encoding="utf-8")
            (src / "VERSION").write_text("1.0.0\n", encoding="utf-8")
            shutil.copytree(str(src), str(managed))
            (kh / "plugins").mkdir(parents=True, exist_ok=True)
            (kh / "plugins" / "installed.json").write_text(json.dumps({
                "version": 1,
                "plugins": [{"id": "alt-plugin", "root": str(managed), "enabled": True, "source": "local-path", "origin": "custom"}],
            }), encoding="utf-8")

            r = run_py(CHECK_SCRIPT, [
                str(src / ".kimi-plugin" / "plugin.json"),
                "--require-registered", "--kimi-home", str(kh),
            ])
            self.assertEqual(r.returncode, 0, "仅 .kimi-plugin/plugin.json 的已官方注册插件应通过门禁: %s %s" % (r.stdout, r.stderr))


if __name__ == "__main__":
    unittest.main()
