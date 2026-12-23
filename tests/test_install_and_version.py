import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import unittest
import zipfile

from _util import PLUGIN_ID, REPO, VERSION, run_py

INSTALL_SCRIPT = REPO / "scripts" / "install-plugin.py"


class InstallPluginPackagingTests(unittest.TestCase):
    def setUp(self):
        self._td = tempfile.TemporaryDirectory()
        self.addCleanup(self._td.cleanup)
        self.tmp = Path(self._td.name)
        self.src = self.tmp / "source"
        self.build_dir = self.tmp / "out" / "install-src"
        self.managed_dir = self.tmp / "managed" / PLUGIN_ID

        # 复制真实仓库作为干净源（含测试/缓存垃圾用于验证排除规则）
        shutil.copytree(str(REPO), str(self.src), ignore=shutil.ignore_patterns(".git", "build", "__pycache__"))
        (self.src / "tests").mkdir(exist_ok=True)
        (self.src / "tests" / "t.py").write_text("x=1\n", encoding="utf-8")
        (self.src / "build" / "junk").mkdir(parents=True, exist_ok=True)
        (self.src / "build" / "junk" / "a.txt").write_text("junk\n", encoding="utf-8")
        (self.src / "docs").mkdir(exist_ok=True)
        (self.src / "scripts" / "__pycache__").mkdir(exist_ok=True)
        (self.src / "scripts" / "__pycache__" / "c.pyc").write_bytes(b"\x00")
        (self.src / ".DS_Store").write_bytes(b"x")

    def run_installer(self, check=False):
        args = [
            "--source-dir", str(self.src),
            "--build-dir", str(self.build_dir),
            "--managed-dir", str(self.managed_dir),
        ]
        if check:
            args.append("--check")
        return run_py(INSTALL_SCRIPT, args)

    def test_pack_excludes_non_runtime_and_check_matches_managed(self):
        r = self.run_installer()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertTrue((self.build_dir / "kimi.plugin.json").is_file())
        for absent in ("tests", "docs", "build", ".git", ".DS_Store"):
            self.assertFalse((self.build_dir / absent).exists(), "打包不应包含 %s" % absent)
        self.assertFalse((self.build_dir / "scripts" / "__pycache__").exists())
        self.assertTrue((self.build_dir / "skills" / PLUGIN_ID / "SKILL.md").is_file())

        # 生成 zip（顶层直接是文件，不带外层目录）
        zips = list((self.build_dir.parent).glob("*.zip"))
        self.assertTrue(zips, "应生成可分发 zip")
        with zipfile.ZipFile(str(zips[0])) as zf:
            names = zf.namelist()
            self.assertIn("kimi.plugin.json", names)
            self.assertFalse(any(n.startswith("tests/") or "/__pycache__/" in n or n.startswith(".git") for n in names))

        # 尚未拷到 managed 时 --check 应失败且不写目标
        rc = self.run_installer(check=True)
        self.assertEqual(rc.returncode, 1)
        self.assertFalse(self.managed_dir.exists())

        shutil.copytree(str(self.build_dir), str(self.managed_dir))
        self.assertEqual(self.run_installer(check=True).returncode, 0)

        # 目标多出文件或源变更都应让 --check 失败且 --check 绝不写目标
        extra = self.managed_dir / "scripts" / "unexpected.py"
        extra.write_text("# extra\n", encoding="utf-8")
        before_bytes = extra.read_bytes()
        self.assertEqual(self.run_installer(check=True).returncode, 1)
        self.assertEqual(extra.read_bytes(), before_bytes)

        # 重复打包进非空自定义 build_dir 时保留无关用户文件或安全替换而不丢数据——验证原子替换语义：
        # 在 build_dir 中放一个非本脚本生成的用户文件时，打包不应静默 rmtree 掉整个用户目录而不留备份
        user_note = self.build_dir / "user-own-note.txt"
        user_note.write_text("keep or backup me", encoding="utf-8")
        r = self.run_installer()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        found = user_note.exists() or any(
            p.name == "user-own-note.txt" for p in self.tmp.rglob("user-own-note.txt")
        )
        self.assertTrue(found, "重打包不得静默永久删除 build_dir 内原有用户文件")


class InstallerQualityGateTests(unittest.TestCase):
    def setUp(self):
        self._td = tempfile.TemporaryDirectory()
        self.addCleanup(self._td.cleanup)
        self.tmp = Path(self._td.name)
        self.src = self.tmp / "source"
        self.build_dir = self.tmp / "out" / "install-src"
        self.managed_dir = self.tmp / "managed" / PLUGIN_ID
        shutil.copytree(str(REPO), str(self.src), ignore=shutil.ignore_patterns(".git", "build", "__pycache__"))

    def run_pack(self):
        return run_py(INSTALL_SCRIPT, [
            "--source-dir", str(self.src), "--build-dir", str(self.build_dir), "--managed-dir", str(self.managed_dir),
        ])

    def test_excludes_nested_logs_from_dir_and_zip(self):
        (self.src / "scripts" / "logs").mkdir()
        (self.src / "scripts" / "logs" / "debug.log").write_text("secret-ish log\n", encoding="utf-8")
        self.assertEqual(self.run_pack().returncode, 0)
        self.assertFalse((self.build_dir / "scripts" / "logs" / "debug.log").exists())
        zips = list(self.build_dir.parent.glob("*.zip"))
        with zipfile.ZipFile(str(zips[0])) as zf:
            self.assertFalse(any(n.endswith(".log") for n in zf.namelist()))

    def test_rejects_missing_or_empty_version_mirrors(self):
        (self.src / "VERSION").unlink()
        self.assertNotEqual(self.run_pack().returncode, 0, "缺 VERSION 必须拒绝打包")
        (self.src / "VERSION").write_text("\n", encoding="utf-8")
        self.assertNotEqual(self.run_pack().returncode, 0, "空 VERSION 必须拒绝打包")

    def test_rejects_invalid_template_js_css_and_manifest(self):
        bad_js = self.src / "templates" / "left-entry" / "loader.js"
        bad_js.write_text(bad_js.read_text(encoding="utf-8") + "\nfunction broken( { return ; \n", encoding="utf-8")
        self.assertNotEqual(self.run_pack().returncode, 0, "语法损坏的模板 JS 必须拒绝打包")

        shutil.copyfile(str(REPO / "templates" / "left-entry" / "loader.js"), str(bad_js))
        css = self.src / "templates" / "full-page" / "web" / "tokens-bridge.css"
        css.write_text(css.read_text(encoding="utf-8") + "\n.bad { font-size: 15px; }\n", encoding="utf-8")
        self.assertNotEqual(self.run_pack().returncode, 0, "脱轨字号的桥接 CSS 必须拒绝打包")

        (self.src / "templates" / "full-page" / "web" / "tokens-bridge.css").write_text((REPO / "templates" / "full-page" / "web" / "tokens-bridge.css").read_text(encoding="utf-8"), encoding="utf-8")
        pkg_m = self.src / "templates" / "plugin-package" / "kimi.plugin.json"
        obj = json.loads(pkg_m.read_text(encoding="utf-8"))
        obj["name"] = "非法 名字"
        pkg_m.write_text(json.dumps(obj, ensure_ascii=False), encoding="utf-8")
        self.assertNotEqual(self.run_pack().returncode, 0, "非法的 plugin-package manifest 必须拒绝打包")

    def test_prerelease_version_accepted_across_mirrors(self):
        v = "1.0.0-alpha.1"
        mf = self.src / "kimi.plugin.json"
        obj = json.loads(mf.read_text(encoding="utf-8"))
        obj["version"] = v
        mf.write_text(json.dumps(obj, ensure_ascii=False), encoding="utf-8")
        (self.src / "VERSION").write_text(v + "\n", encoding="utf-8")
        ch = self.src / "CHANGELOG.md"
        ch.write_text(re.sub(r"^##\s+\S+", "## " + v, ch.read_text(encoding="utf-8"), count=1, flags=re.M), encoding="utf-8")
        r = self.run_pack()
        self.assertEqual(r.returncode, 0, "合法 SemVer 预发布版本不应被误判: %s" % (r.stdout + r.stderr))


class SmallTailAndStateEndpointTests(unittest.TestCase):
    def test_visual_spec_has_no_stale_names_or_old_script(self):
        txt = (REPO / "references" / "visual-spec.md").read_text(encoding="utf-8")
        self.assertNotIn("sync-skill.py", txt)
        self.assertNotIn("kimi-plugin-ui", txt)
        self.assertIn("kimi-plugin-kit", txt)

    def test_plugin_state_http_returns_only_enabled_bool(self):
        import socket, time, urllib.request, urllib.error
        node = Path.home() / "codeing" / "node" / "bin" / "node"
        if not node.is_file():
            import shutil
            node = shutil.which("node")
        self.assertIsNotNone(node)

        with tempfile.TemporaryDirectory() as td:
            kh = Path(td)
            (kh / "plugins").mkdir()
            inst_file = kh / "plugins" / "installed.json"
            inst_file.write_text(json.dumps({"version": 1, "plugins": [{"id": "state-test", "enabled": False}]}), encoding="utf-8")
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
                s.bind(("127.0.0.1", 0))
                port = s.getsockname()[1]

            import os
            env = dict(os.environ, PORT=str(port), PLUGIN_ID="state-test", KIMI_CODE_HOME=str(kh))
            script = REPO / "templates" / "plugin-package" / "host" / "plugin-state.mjs"
            proc = subprocess.Popen([str(node), str(script)], env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            try:
                url = "http://127.0.0.1:%d/plugin-state" % port
                last_err = None
                for _ in range(40):
                    try:
                        with urllib.request.urlopen(url, timeout=1) as resp:
                            data = json.loads(resp.read().decode("utf-8"))
                            break
                    except Exception as e:
                        last_err = e
                        time.sleep(0.1)
                else:
                    self.fail("plugin-state 服务未在 4s 内就绪: %s" % last_err)
                self.assertEqual(set(data.keys()), {"enabled"}, "响应必须只包含 enabled 字段: %s" % data)
                self.assertIs(data["enabled"], False)
                self.assertEqual(data["enabled"], False)

                inst_file.write_text(json.dumps({"version": 1, "plugins": [{"id": "state-test", "enabled": True}]}), encoding="utf-8")
                with urllib.request.urlopen(url, timeout=2) as resp2:
                    data2 = json.loads(resp2.read().decode("utf-8"))
                self.assertEqual(set(data2.keys()), {"enabled"})
                self.assertIs(data2["enabled"], True)

                try:
                    urllib.request.urlopen("http://127.0.0.1:%d/other" % port, timeout=2)
                    self.fail("非状态路径应返回 404")
                except urllib.error.HTTPError as e:
                    self.assertEqual(e.code, 404)
            finally:
                proc.terminate()
                try:
                    proc.wait(timeout=3)
                except Exception:
                    proc.kill()
                    proc.wait(timeout=3)


class VersionAndManifestIdentityTests(unittest.TestCase):
    def test_version_single_source_mirrors_and_no_hardcode(self):
        manifest = json.loads((REPO / "kimi.plugin.json").read_text(encoding="utf-8"))
        v = manifest["version"]
        self.assertEqual(v, VERSION)
        self.assertEqual((REPO / "VERSION").read_text(encoding="utf-8").strip(), v)
        changelog = (REPO / "CHANGELOG.md").read_text(encoding="utf-8")
        m = re.search(r"^##\s+([0-9]+\.[0-9]+\.[0-9]+)\b", changelog, re.M)
        self.assertIsNotNone(m)
        self.assertEqual(m.group(1), v)

        for folder in ("scripts", "hooks"):
            for py in (REPO / folder).glob("*.py"):
                txt = py.read_text(encoding="utf-8")
                self.assertNotIn('"%s"' % v, txt, "%s 不得硬编码版本字符串" % py)
                self.assertNotIn("'%s'" % v, txt, "%s 不得硬编码版本字符串" % py)

    def test_plugin_manifest_and_skill_identity(self):
        self.assertEqual(PLUGIN_ID, "kimi-plugin-kit")
        self.assertFalse((REPO / "SKILL.md").exists(), "根目录不应再保留旧独立 SKILL.md")
        self.assertFalse((REPO / "scripts" / "sync-skill.py").exists(), "旧 sync-skill.py 应被 install-plugin.py 替代")

        skill = (REPO / "skills" / PLUGIN_ID / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("name: %s" % PLUGIN_ID, skill.split("---", 2)[1])
        self.assertIn("disableModelInvocation: false", skill.split("---", 2)[1])
        self.assertNotIn("老板", skill, "Skill 正文称呼用户不写「老板」")

        hooks = manifest_hooks = json.loads((REPO / "kimi.plugin.json").read_text(encoding="utf-8"))["hooks"]
        cmds = sorted(h["command"] for h in hooks)
        self.assertEqual(len(hooks), 3)
        self.assertTrue(all("ui_guard.py" in c and c.startswith("python3 ./hooks/ui_guard.py ") for c in cmds))
        for h in hooks:
            self.assertEqual(h["timeout"], 5)
            self.assertTrue(set(h.keys()) <= {"event", "matcher", "command", "timeout"})


if __name__ == "__main__":
    unittest.main()
