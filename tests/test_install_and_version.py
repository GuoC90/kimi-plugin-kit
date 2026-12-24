import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import time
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
        self.kimi_home = self.tmp / "kimi-home"
        (self.kimi_home / "plugins").mkdir(parents=True)
        (self.kimi_home / "plugins" / "installed.json").write_text(
            json.dumps({"version": 1, "plugins": []}), encoding="utf-8"
        )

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

    def run_installer(self, check=False, extra=None, cwd=None):
        args = [
            "--source-dir", str(self.src),
            "--build-dir", str(self.build_dir),
            "--managed-dir", str(self.managed_dir),
            "--kimi-home", str(self.kimi_home),
        ]
        if check:
            args.append("--check")
        if extra:
            args.extend(extra)
        return run_py(INSTALL_SCRIPT, args, cwd=cwd)

    def write_registered_entry(self):
        inst = self.kimi_home / "plugins" / "installed.json"
        inst.write_text(json.dumps({
            "version": 1,
            "plugins": [{"id": PLUGIN_ID, "root": str(self.managed_dir), "enabled": True, "source": "local-path"}],
        }), encoding="utf-8")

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
        # 文件一致但未在官方 installed.json 登记时不允许假绿
        self.assertEqual(self.run_installer(check=True).returncode, 1)
        self.write_registered_entry()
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

    def test_repack_cleans_generated_prev_backups(self):
        r1 = self.run_installer()
        self.assertEqual(r1.returncode, 0, r1.stdout + r1.stderr)
        # 手动制造一个只含包文件的旧版遗留 .prev 目录，重打包应清掉
        stale = self.build_dir.parent / (self.build_dir.name + ".prev-100-1")
        stale.mkdir(parents=True)
        (stale / "kimi.plugin.json").write_text("{}", encoding="utf-8")
        r2 = self.run_installer()
        self.assertEqual(r2.returncode, 0, r2.stdout + r2.stderr)
        leftovers = list(self.build_dir.parent.glob(self.build_dir.name + ".prev-*"))
        self.assertEqual(leftovers, [], "纯生成物的旧备份不应残留: %s" % leftovers)

    def test_denylist_keeps_runtime_dirs_and_supports_kpkignore(self):
        (self.src / "host").mkdir()
        (self.src / "host" / "svc.mjs").write_text("export const ok = 1;\n", encoding="utf-8")
        (self.src / "web").mkdir()
        (self.src / "web" / "index.html").write_text("<title>t</title>", encoding="utf-8")
        (self.src / "package.json").write_text('{"name":"x"}', encoding="utf-8")
        (self.src / "LICENSE-NOTICE.md").write_text("MIT notice", encoding="utf-8")
        (self.src / ".env.local").write_text("SECRET=x", encoding="utf-8")
        (self.src / "data").mkdir()
        (self.src / "data" / "ledger.sqlite").write_bytes(b"sqlite-bytes")
        (self.src / ".kpkignore").write_text("data/\n", encoding="utf-8")

        r = self.run_installer()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        for kept in ("host/svc.mjs", "web/index.html", "package.json", "LICENSE-NOTICE.md"):
            self.assertTrue((self.build_dir / kept).is_file(), "denylist 不应排除运行文件 %s" % kept)
        for dropped in (".env.local", "data/ledger.sqlite", ".kpkignore"):
            self.assertFalse((self.build_dir / dropped).exists(), "应排除 %s" % dropped)
        self.assertIn("host/svc.mjs", [p.relative_to(self.src).as_posix() for p in self.src.rglob("host/svc.mjs")])
        import sys
        sys.path.insert(0, str(REPO / "scripts"))
        import registration_check
        expected = registration_check.collect_expected(self.src)
        self.assertIn("host/svc.mjs", expected)
        self.assertNotIn("data/ledger.sqlite", expected)
        # 对称作用于 managed actual，不会把按 .kpkignore 排除的数据目录误报为多余文件
        shutil.copytree(str(self.build_dir), str(self.managed_dir))
        (self.managed_dir / "data").mkdir()
        (self.managed_dir / "data" / "ledger.sqlite").write_bytes(b"other-local-data")
        self.write_registered_entry()
        self.assertEqual(self.run_installer(check=True).returncode, 0, "managed 本地数据被 .kpkignore 排除时不应误报不一致")

    def test_pack_rejects_private_key_content_without_leaking_secret(self):
        secret_body = "FAKE_KEY_BODY_987654321"
        (self.src / "scripts" / "embedded.txt").write_text(
            "-----BEGIN PRIVATE KEY-----\n%s\n-----END PRIVATE KEY-----\n" % secret_body, encoding="utf-8"
        )
        r = self.run_installer()
        self.assertNotEqual(r.returncode, 0, "含私钥内容的文件必须阻断打包")
        combined = r.stdout + r.stderr
        self.assertIn("KPK-PACK-SECRET", combined)
        self.assertIn("scripts/embedded.txt", combined)
        self.assertNotIn(secret_body, combined, "报错输出不得泄露秘密内容本身")

    def test_plugin_package_skeleton_packs_directly(self):
        import sys
        sys.path.insert(0, str(REPO / "scripts"))
        import registration_check
        tpl_pkg = REPO / "templates" / "plugin-package"
        exp_tpl = registration_check.collect_expected(tpl_pkg)
        self.assertIn("host/plugin-state.mjs", exp_tpl, "骨架模板的 host/plugin-state.mjs 必须进入包文件集")

        dst = self.tmp / "skeleton-copy"
        shutil.copytree(str(tpl_pkg), str(dst))
        r = run_py(INSTALL_SCRIPT, ["--source-dir", str(dst), "--build-dir", str(self.tmp / "skel-out" / "install-src")])
        self.assertEqual(r.returncode, 0, "骨架模板复制后应能直接打包: %s %s" % (r.stdout, r.stderr))
        self.assertTrue((self.tmp / "skel-out" / "install-src" / "host" / "plugin-state.mjs").is_file())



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

    def test_version_mirrors_optional_but_consistent_if_present(self):
        (self.src / "VERSION").unlink()
        (self.src / "CHANGELOG.md").unlink()
        r_missing = self.run_pack()
        self.assertEqual(r_missing.returncode, 0, "第三方插件无 VERSION/CHANGELOG 也可打包: %s %s" % (r_missing.stdout, r_missing.stderr))

        (self.src / "VERSION").write_text("9.9.9\n", encoding="utf-8")
        self.assertNotEqual(self.run_pack().returncode, 0, "VERSION 存在但版本不一致必须拒绝打包")
        (self.src / "VERSION").write_text("\n", encoding="utf-8")
        self.assertNotEqual(self.run_pack().returncode, 0, "VERSION 存在但为空必须拒绝打包")

        import json as _json
        mf = _json.loads((self.src / "kimi.plugin.json").read_text(encoding="utf-8"))
        (self.src / "VERSION").write_text(mf["version"] + "\n", encoding="utf-8")
        (self.src / "CHANGELOG.md").write_text("# Changelog\n\n## 9.9.9\n", encoding="utf-8")
        self.assertNotEqual(self.run_pack().returncode, 0, "CHANGELOG 顶条版本不一致必须拒绝打包")
        (self.src / "CHANGELOG.md").write_text("# Changelog\n\n## %s\n\n- x\n" % mf["version"], encoding="utf-8")
        self.assertEqual(self.run_pack().returncode, 0)

    def test_rejects_broken_js_syntax_and_invalid_manifest_not_target_templates(self):
        bad_js = self.src / "scripts" / "broken-tool.js"
        bad_js.write_text("function broken( { return ;\n", encoding="utf-8")
        self.assertNotEqual(self.run_pack().returncode, 0, "包内 JS 语法损坏必须拒绝打包")
        bad_js.unlink()

        # 目标插件自有 templates/ 目录不是 kit 模板，不应被强制索要 plugin-package/tokens-bridge
        (self.src / "templates" / "custom-business").mkdir(parents=True, exist_ok=True)
        (self.src / "templates" / "custom-business" / "view.txt").write_text("custom", encoding="utf-8")
        m_self = self.src / "templates" / "left-entry" / "loader.js"
        m_self.write_text("export const x = 1;\n", encoding="utf-8")
        r_custom = self.run_pack()
        self.assertEqual(r_custom.returncode, 0, "目标插件自定义模板目录不应触发 kit 模板规则: %s %s" % (r_custom.stdout, r_custom.stderr))

        pkg_m = self.src / "kimi.plugin.json"
        obj = json.loads(pkg_m.read_text(encoding="utf-8"))
        obj["name"] = "非法 名字"
        pkg_m.write_text(json.dumps(obj, ensure_ascii=False), encoding="utf-8")
        self.assertNotEqual(self.run_pack().returncode, 0, "非法主 manifest 必须拒绝打包")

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
                self.assertEqual(set(data.keys()), {"plugin", "enabled"}, "响应只含非敏感的 plugin 与 enabled: %s" % data)
                self.assertEqual(data["plugin"], "state-test")
                self.assertIs(data["enabled"], False)

                inst_file.write_text(json.dumps({"version": 1, "plugins": [{"id": "state-test", "enabled": True}]}), encoding="utf-8")
                with urllib.request.urlopen(url, timeout=2) as resp2:
                    data2 = json.loads(resp2.read().decode("utf-8"))
                self.assertEqual(set(data2.keys()), {"plugin", "enabled"})
                self.assertEqual(data2["plugin"], "state-test")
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
                if proc.stdout is not None:
                    proc.stdout.close()
                if proc.stderr is not None:
                    proc.stderr.close()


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
        self.assertEqual(len(hooks), 4)
        self.assertTrue(any(h.get("event") == "SessionEnd" and "cleanup-session" in h.get("command", "") for h in hooks))
        self.assertTrue(all("ui_guard.py" in c and c.startswith("python3 ./hooks/ui_guard.py ") for c in cmds))
        for h in hooks:
            self.assertEqual(h["timeout"], 5)
            self.assertTrue(set(h.keys()) <= {"event", "matcher", "command", "timeout"})


class DefaultSourceDirAndOfficialInstallTests(unittest.TestCase):
    def setUp(self):
        self._td = tempfile.TemporaryDirectory()
        self.addCleanup(self._td.cleanup)
        self.tmp = Path(self._td.name)
        self.kimi_home = self.tmp / "kimi-home"
        (self.kimi_home / "plugins").mkdir(parents=True)
        (self.kimi_home / "plugins" / "installed.json").write_text(
            json.dumps({"version": 1, "plugins": []}), encoding="utf-8"
        )

    def make_minimal_plugin(self, root, pid="cwd-default-plugin", with_dom=False):
        root.mkdir(parents=True, exist_ok=True)
        mf = {
            "name": pid, "version": "1.0.0", "description": "test plugin", "license": "MIT",
            "interface": {"displayName": "测试插件", "shortDescription": "test"},
        }
        if with_dom:
            mf["commands"] = "./commands/"
            (root / "commands").mkdir(exist_ok=True)
            (root / "commands" / "open.md").write_text("---\ndescription: open\n---\nopen\n", encoding="utf-8")
            (root / "desktop").mkdir(exist_ok=True)
            (root / "desktop" / "loader.js").write_text(
                (REPO / "templates" / "left-entry" / "loader.js").read_text(encoding="utf-8"), encoding="utf-8"
            )
        (root / "kimi.plugin.json").write_text(json.dumps(mf, ensure_ascii=False), encoding="utf-8")
        return root

    def test_source_dir_defaults_to_cwd_not_kit_repo(self):
        src = self.make_minimal_plugin(self.tmp / "my-cwd-src")
        out = self.tmp / "out" / "install-src"
        r = run_py(INSTALL_SCRIPT, ["--build-dir", str(out)], cwd=str(src))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        mf = json.loads((out / "kimi.plugin.json").read_text(encoding="utf-8"))
        self.assertEqual(mf["name"], "cwd-default-plugin", "不传 --source-dir 时必须打包当前目录而非 kit 自身")

    def test_registration_commands_only_for_dom_plugins(self):
        import sys
        sys.path.insert(0, str(REPO / "scripts"))
        import registration_check
        pure = self.make_minimal_plugin(self.tmp / "pure-plugin", pid="pure-bg", with_dom=False)
        # 纯后台/技能插件不声明 commands 也不应报 KPK-REGISTERED-COMMANDS
        mdir = self.kimi_home / "plugins" / "managed" / "pure-bg"
        shutil.copytree(str(pure), str(mdir))
        (self.kimi_home / "plugins" / "installed.json").write_text(json.dumps({
            "version": 1,
            "plugins": [{"id": "pure-bg", "root": str(mdir), "enabled": True}],
        }), encoding="utf-8")
        fs = registration_check.check_official_registration(pure, self.kimi_home)
        self.assertNotIn("KPK-REGISTERED-COMMANDS", [f["rule_id"] for f in fs], fs)
        self.assertEqual(fs, [], "纯后台插件官方注册核验应通过: %s" % fs)

        dom = self.make_minimal_plugin(self.tmp / "dom-plugin", pid="dom-bg", with_dom=True)
        mf_p = dom / "kimi.plugin.json"
        mfo = json.loads(mf_p.read_text(encoding="utf-8"))
        del mfo["commands"]
        mf_p.write_text(json.dumps(mfo), encoding="utf-8")
        (dom / "commands" / "open.md").unlink()
        (dom / "commands").rmdir()
        shutil.rmtree(str(dom / "desktop"), ignore_errors=True)
        (dom / "desktop").mkdir()
        (dom / "desktop" / "loader.js").write_text("/* @kpk-ui kind=left-entry */\n", encoding="utf-8")
        dmd = self.kimi_home / "plugins" / "managed" / "dom-bg"
        shutil.copytree(str(dom), str(dmd))
        inst = json.loads((self.kimi_home / "plugins" / "installed.json").read_text(encoding="utf-8"))
        inst["plugins"].append({"id": "dom-bg", "root": str(dmd), "enabled": True})
        (self.kimi_home / "plugins" / "installed.json").write_text(json.dumps(inst), encoding="utf-8")
        fs2 = registration_check.check_official_registration(dom, self.kimi_home)
        self.assertIn("KPK-REGISTERED-COMMANDS", [f["rule_id"] for f in fs2])

    def test_entry_payload_three_way_verification(self):
        import sys
        sys.path.insert(0, str(REPO / "scripts"))
        import registration_check
        src = self.make_minimal_plugin(self.tmp / "entry-plugin", pid="entry-plug", with_dom=True)
        loader = src / "desktop" / "loader.js"
        (src / "kpk.config.json").write_text(json.dumps({
            "entryPayload": {"source": "desktop/loader.js", "payloadFile": "myns/loader.js", "tagSrcIncludes": "/myns/loader.js"}
        }), encoding="utf-8")
        mdir = self.kimi_home / "plugins" / "managed" / "entry-plug"
        shutil.copytree(str(src), str(mdir))
        (self.kimi_home / "plugins" / "installed.json").write_text(json.dumps({
            "version": 1,
            "plugins": [{"id": "entry-plug", "root": str(mdir), "enabled": True}],
        }), encoding="utf-8")
        dist = self.tmp / "Fake.app" / "Contents" / "Resources" / "desktop-dist"
        (dist / "myns").mkdir(parents=True)
        (dist / "myns" / "loader.js").write_bytes(loader.read_bytes())
        (dist / "index.html").write_text('<html><head><script src="/myns/loader.js?v=abc"></script></head></html>', encoding="utf-8")

        r_ok = run_py(CHECK_SCRIPT, [
            str(src), "--require-registered", "--kimi-home", str(self.kimi_home), "--desktop-dist", str(dist),
        ])
        self.assertEqual(r_ok.returncode, 0, "三方一致的 entryPayload 应通过: %s %s" % (r_ok.stdout, r_ok.stderr))

        # 改源 loader（同步改 managed，模拟已装包但 desktop-dist 载荷未刷新）
        loader.write_text(loader.read_text(encoding="utf-8") + "\n// payload-version-2\n", encoding="utf-8")
        (mdir / "desktop" / "loader.js").write_bytes(loader.read_bytes())
        r_stale = run_py(CHECK_SCRIPT, [
            str(src), "--require-registered", "--kimi-home", str(self.kimi_home), "--desktop-dist", str(dist),
        ])
        self.assertEqual(r_stale.returncode, 1)
        self.assertIn("KPK-ENTRY-PAYLOAD", r_stale.stdout + r_stale.stderr)

        # 恢复载荷但删除标签
        (dist / "myns" / "loader.js").write_bytes(loader.read_bytes())
        (dist / "index.html").write_text("<html><head></head></html>", encoding="utf-8")
        r_notag = run_py(CHECK_SCRIPT, [
            str(src), "--require-registered", "--kimi-home", str(self.kimi_home), "--desktop-dist", str(dist),
        ])
        self.assertEqual(r_notag.returncode, 1)
        self.assertIn("KPK-ENTRY-PAYLOAD", r_notag.stdout + r_notag.stderr)

    def write_fake_kimi(self, mode="normal"):
        template = r"""#@PY@PLACEHOLDER
import sys, os, json, shutil, time, termios, tty
from pathlib import Path

mode = os.environ.get('FAKE_KIMI_MODE', '@MODE@')
log_path = os.environ.get('FAKE_KIMI_LOG', '')

def logw(s):
    if log_path:
        with open(log_path, 'a', encoding='utf-8') as f:
            f.write(s + '\n')

saved = termios.tcgetattr(0)
tty.setraw(0)
try:
    sys.stdout.write('Welcome to Kimi Code!\n Trust this folder?\n')
    sys.stdout.flush()
    if mode == 'hang':
        while True:
            time.sleep(1)
    b = os.read(0, 1)
    logw('trust_key=' + repr(b))
    buf = b''
    while not buf.endswith(b'\r'):
        c = os.read(0, 1)
        if not c:
            break
        buf += c
    logw('cmd=' + buf.decode('utf-8', 'replace').strip())
    time.sleep(0.25)
    sys.stdout.write('\nKimi has not reviewed this plugin. Choose Exit or Trust and install\n')
    sys.stdout.flush()
    conf = b''
    while not conf.endswith(b'\r'):
        c = os.read(0, 1)
        if not c:
            break
        conf += c
    logw('confirm_seq=' + repr(conf))
    kh = Path(os.environ['KIMI_CODE_HOME'])
    src_dir = buf.decode('utf-8', 'replace').replace('/plugins install ', '', 1).strip()
    mpath = Path(src_dir) / 'kimi.plugin.json'
    if not mpath.is_file():
        mpath = Path(src_dir) / '.kimi-plugin' / 'plugin.json'
    logw('src_exists=' + str(mpath.is_file()))
    mf = json.loads(mpath.read_text(encoding='utf-8'))
    pid = mf['name']
    mdir = kh / 'plugins' / 'managed' / pid
    if mdir.exists():
        shutil.rmtree(str(mdir))
    shutil.copytree(src_dir, str(mdir))
    inst_p = kh / 'plugins' / 'installed.json'
    inst = json.loads(inst_p.read_text(encoding='utf-8')) if inst_p.exists() else {'version': 1, 'plugins': []}
    prev = [e for e in inst['plugins'] if e.get('id') == pid]
    en = prev[0].get('enabled', True) if prev else True
    if mode == 'flip_enabled':
        en = (not en)
    others = [e for e in inst['plugins'] if e.get('id') != pid]
    others.append({'id': pid, 'root': str(mdir), 'enabled': en, 'source': 'local-path', 'updatedAt': 'after-install-ts'})
    inst['plugins'] = others
    inst_p.write_text(json.dumps(inst), encoding='utf-8')
    sys.stdout.write('Updated ' + pid + ' from local-path\nInstall finished\n')
    sys.stdout.flush()
    time.sleep(20)
finally:
    termios.tcsetattr(0, termios.TCSADRAIN, saved)
"""
        import sys
        body = template.replace("#@PY@PLACEHOLDER", "#!" + sys.executable).replace("@MODE@", mode)
        compile(body, "fake-kimi.py", "exec")
        script = self.tmp / "fake kimi executable.py"
        script.write_text(body, encoding="utf-8")
        script.chmod(0o755)
        return script

    def test_official_install_pty_handles_trust_and_space_path_and_preserves_enabled(self):
        src = self.make_minimal_plugin(self.tmp / "source with space" / "pkg", pid="pty-install-plug", with_dom=True)
        fake_kimi = self.write_fake_kimi("normal")
        log_file = self.tmp / "fake-kimi.log"
        inst_p = self.kimi_home / "plugins" / "installed.json"
        mdir = self.kimi_home / "plugins" / "managed" / "pty-install-plug"
        inst_p.write_text(json.dumps({
            "version": 1,
            "plugins": [{"id": "pty-install-plug", "root": str(mdir), "enabled": False, "updatedAt": "before-ts"}],
        }), encoding="utf-8")

        r = run_py(INSTALL_SCRIPT, [
            "--source-dir", str(src), "--install", "--kimi-home", str(self.kimi_home), "--install-timeout", "40",
        ], env_extra={
            "KPK_KIMI_BIN": str(fake_kimi),
            "FAKE_KIMI_LOG": str(log_file),
            "KIMI_CODE_HOME": str(self.kimi_home),
        })
        self.assertEqual(r.returncode, 0, "官方 TUI pty 安装应成功: %s\n%s" % (r.stdout, r.stderr))
        log_txt = log_file.read_text(encoding="utf-8")
        self.assertIn(r"trust_key=b'\r'", log_txt, "工作区 Trust this folder 默认光标已在信任项，应按回车且不按 Esc")
        self.assertIn("confirm_seq=b'\\x1b[B\\r'", log_txt, "第三方弹窗默认在 Exit，须先下移再回车: " + log_txt)
        self.assertIn("src_exists=True", log_txt, "执行 TUI /plugins install 时干净安装源目录必须已就绪")
        inst_after = json.loads(inst_p.read_text(encoding="utf-8"))
        entry = [e for e in inst_after["plugins"] if e["id"] == "pty-install-plug"][0]
        self.assertIs(entry["enabled"], False, "官方重装/本工具核验必须保留 enabled:false")
        self.assertTrue((mdir / "kimi.plugin.json").is_file(), "managed 副本应由官方安装器写入")

    def test_official_install_pty_timeout_cleans_up_and_fails(self):
        src = self.make_minimal_plugin(self.tmp / "hang-src", pid="pty-hang-plug", with_dom=False)
        fake_kimi = self.write_fake_kimi("hang")
        t0 = time.time()
        r = run_py(INSTALL_SCRIPT, [
            "--source-dir", str(src), "--install", "--kimi-home", str(self.kimi_home), "--install-timeout", "3",
        ], env_extra={"KPK_KIMI_BIN": str(fake_kimi), "KIMI_CODE_HOME": str(self.kimi_home)})
        elapsed = time.time() - t0
        self.assertNotEqual(r.returncode, 0, "卡住的 TUI 必须超时非零退出")
        self.assertLess(elapsed, 15, "超时后必须及时清理子进程并返回，实际耗时 %.1fs" % elapsed)


class ReviewRound1RegressionTests(unittest.TestCase):
    setUp = DefaultSourceDirAndOfficialInstallTests.setUp
    make_minimal_plugin = DefaultSourceDirAndOfficialInstallTests.make_minimal_plugin
    write_fake_kimi = DefaultSourceDirAndOfficialInstallTests.write_fake_kimi

    def test_install_build_dir_path_guards(self):
        import sys
        sys.path.insert(0, str(REPO / "scripts"))
        # 纯函数级校验根目录、家目录、源根祖先、managed 目录（不执行任何文件写入）
        try:
            import importlib.util
            spec = importlib.util.spec_from_file_location("ip_mod", str(INSTALL_SCRIPT))
            ip_mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(ip_mod)
        except Exception:
            ip_mod = None
        self.assertTrue(hasattr(ip_mod, "validate_build_dir"), "install-plugin.py 应导出 validate_build_dir(source_root, build_dir)")
        src = self.make_minimal_plugin(self.tmp / "guard-src", pid="guard-plug")
        bad_targets = [
            Path("/"),
            Path.home(),
            src,
            src / "scripts",
            src.parent,
            self.kimi_home / "plugins" / "managed" / "guard-plug",
        ]
        for bt in bad_targets:
            with self.assertRaises(Exception, msg="validate_build_dir 应拒绝危险目录 %s" % bt):
                ip_mod.validate_build_dir(src, bt)

        # 子进程端到端：--install --build-dir 指向源内 scripts/ 与父目录必须在任何写盘前失败且不动目录
        (src / "scripts").mkdir(exist_ok=True)
        marker = src / "scripts" / "keep-me.txt"
        marker.write_text("keep-original", encoding="utf-8")
        fake_kimi = self.write_fake_kimi("normal")
        for bad_dir in (src / "scripts", src.parent):
            r = run_py(INSTALL_SCRIPT, [
                "--source-dir", str(src), "--install", "--build-dir", str(bad_dir),
                "--kimi-home", str(self.kimi_home), "--install-timeout", "8",
            ], env_extra={"KPK_KIMI_BIN": str(fake_kimi), "KIMI_CODE_HOME": str(self.kimi_home)})
            self.assertNotEqual(r.returncode, 0, "危险 --build-dir %s 必须拒绝" % bad_dir)
        self.assertEqual(marker.read_text(encoding="utf-8"), "keep-original", "--build-dir 指向 scripts/ 时不得破坏源文件")
        self.assertTrue((src / "kimi.plugin.json").is_file(), "源根文件不得被 --build-dir 误替换")

    def test_install_supports_alt_manifest_via_pty(self):
        alt_src = self.tmp / "alt-source"
        (alt_src / ".kimi-plugin").mkdir(parents=True)
        (alt_src / "commands").mkdir()
        (alt_src / "commands" / "hi.md").write_text("---\ndescription: hi\n---\nhi\n", encoding="utf-8")
        mf = {
            "name": "alt-pty-plug", "version": "1.2.3", "description": "alt", "license": "MIT",
            "commands": "./commands/",
            "interface": {"displayName": "Alt", "shortDescription": "alt"},
        }
        (alt_src / ".kimi-plugin" / "plugin.json").write_text(json.dumps(mf), encoding="utf-8")
        fake_kimi = self.write_fake_kimi("normal")
        inst_p = self.kimi_home / "plugins" / "installed.json"
        mdir = self.kimi_home / "plugins" / "managed" / "alt-pty-plug"
        inst_p.write_text(json.dumps({
            "version": 1,
            "plugins": [{"id": "alt-pty-plug", "root": str(mdir), "enabled": False, "updatedAt": "before-alt"}],
        }), encoding="utf-8")
        r = run_py(INSTALL_SCRIPT, [
            "--source-dir", str(alt_src), "--install", "--kimi-home", str(self.kimi_home), "--install-timeout", "20",
        ], env_extra={"KPK_KIMI_BIN": str(fake_kimi), "FAKE_KIMI_LOG": str(self.tmp / "alt-fake.log"), "KIMI_CODE_HOME": str(self.kimi_home)})
        self.assertEqual(r.returncode, 0, "仅 .kimi-plugin/plugin.json 的插件官方安装后应能正确读到 managed 版本: %s\n%s" % (r.stdout, r.stderr))
        inst_after = json.loads(inst_p.read_text(encoding="utf-8"))
        e = [x for x in inst_after["plugins"] if x["id"] == "alt-pty-plug"][0]
        self.assertIs(e["enabled"], False)
        self.assertTrue((mdir / ".kimi-plugin" / "plugin.json").is_file())

    def test_entry_payload_rejects_external_url_wrong_path_and_query_spoof(self):
        src = self.make_minimal_plugin(self.tmp / "ep-sec", pid="ep-sec-plug", with_dom=True)
        loader = src / "desktop" / "loader.js"
        (src / "kpk.config.json").write_text(json.dumps({
            "entryPayload": {"source": "desktop/loader.js", "payloadFile": "myns/loader.js", "tagSrcIncludes": "/myns/loader.js"}
        }), encoding="utf-8")
        mdir = self.kimi_home / "plugins" / "managed" / "ep-sec-plug"
        shutil.copytree(str(src), str(mdir))
        (self.kimi_home / "plugins" / "installed.json").write_text(json.dumps({
            "version": 1, "plugins": [{"id": "ep-sec-plug", "root": str(mdir), "enabled": True}],
        }), encoding="utf-8")
        dist = self.tmp / "Fake.app" / "Contents" / "Resources" / "desktop-dist"
        (dist / "myns").mkdir(parents=True)
        (dist / "myns" / "loader.js").write_bytes(loader.read_bytes())
        index_p = dist / "index.html"

        def check_with_src(src_attr):
            index_p.write_text(f'<html><head><script src="{src_attr}"></script></head></html>', encoding="utf-8")
            return run_py(CHECK_SCRIPT, [
                str(src), "--require-registered", "--kimi-home", str(self.kimi_home), "--desktop-dist", str(dist),
            ])

        r_good1 = check_with_src("/myns/loader.js?v=abc")
        self.assertEqual(r_good1.returncode, 0, "根相对 src 应通过: %s %s" % (r_good1.stdout, r_good1.stderr))
        r_good2 = check_with_src("myns/loader.js?v=abc")
        self.assertEqual(r_good2.returncode, 0, "相对 src 解析到同一 payloadFile 应通过: %s" % r_good2.stdout)

        for bad_src in (
            "https://evil.example/myns/loader.js",
            "//evil.example/myns/loader.js",
            "/redirect?next=/myns/loader.js",
            "/other/myns/loader.js",
            "/myns/other.js",
        ):
            rb = check_with_src(bad_src)
            self.assertEqual(rb.returncode, 1, "伪装 src %s 不得通过三方核验" % bad_src)
            self.assertIn("KPK-ENTRY-PAYLOAD", rb.stdout + rb.stderr)

    def test_install_post_check_fails_nonzero_when_enabled_flipped(self):
        src = self.make_minimal_plugin(self.tmp / "flip-src", pid="flip-plug", with_dom=False)
        fake_kimi = self.write_fake_kimi("flip_enabled")
        inst_p = self.kimi_home / "plugins" / "installed.json"
        mdir = self.kimi_home / "plugins" / "managed" / "flip-plug"
        inst_p.write_text(json.dumps({
            "version": 1,
            "plugins": [{"id": "flip-plug", "root": str(mdir), "enabled": False, "updatedAt": "before-flip"}],
        }), encoding="utf-8")
        r = run_py(INSTALL_SCRIPT, [
            "--source-dir", str(src), "--install", "--kimi-home", str(self.kimi_home), "--install-timeout", "30",
        ], env_extra={"KPK_KIMI_BIN": str(fake_kimi), "FAKE_KIMI_MODE": "flip_enabled", "KIMI_CODE_HOME": str(self.kimi_home)})
        self.assertNotEqual(r.returncode, 0, "官方安装后 enabled 被翻转时必须后置核验非零失败")
        self.assertIn("enabled 开关未保留", r.stderr)

    def test_packer_and_registration_reject_symlinks_not_silent_skip(self):
        import sys
        sys.path.insert(0, str(REPO / "scripts"))
        import registration_check
        src = self.make_minimal_plugin(self.tmp / "sym-src", pid="sym-plug", with_dom=False)
        (src / "real-data.txt").write_text("real content", encoding="utf-8")
        (src / "link-file.txt").symlink_to(src / "real-data.txt")
        (src / "scripts-link").symlink_to(src / "commands", target_is_directory=True)

        r_pack = run_py(INSTALL_SCRIPT, ["--source-dir", str(src), "--build-dir", str(self.tmp / "sym-out")])
        self.assertNotEqual(r_pack.returncode, 0, "包含符号链接的包必须拒绝打包而不是静默漏文件")
        self.assertIn("KPK-PACK-SYMLINK", r_pack.stdout + r_pack.stderr)

        mdir = self.kimi_home / "plugins" / "managed" / "sym-plug"
        shutil.copytree(str(src), str(mdir), symlinks=True)
        (self.kimi_home / "plugins" / "installed.json").write_text(json.dumps({
            "version": 1, "plugins": [{"id": "sym-plug", "root": str(mdir), "enabled": True}],
        }), encoding="utf-8")
        fs = registration_check.check_official_registration(src, self.kimi_home)
        self.assertIn("KPK-PACK-SYMLINK", [f["rule_id"] for f in fs], "官方注册核验也不能对软链静默放行造成假一致")

    def test_managed_only_symlink_detected_symmetric_with_kpkignore(self):
        import sys
        sys.path.insert(0, str(REPO / "scripts"))
        import registration_check
        src = self.make_minimal_plugin(self.tmp / "msym-src", pid="msym-plug", with_dom=False)
        (src / ".kpkignore").write_text("data/\n", encoding="utf-8")
        mdir = self.kimi_home / "plugins" / "managed" / "msym-plug"
        mdir.mkdir(parents=True)
        for pth in src.iterdir():
            dst = mdir / pth.name
            if pth.is_dir():
                shutil.copytree(str(pth), str(dst))
            else:
                shutil.copy2(str(pth), str(dst))

        # 先在 managed 放一个 .kpkignore 排除目录内的软链：按对称规则允许，不报也不误伤一致性
        (mdir / "data").mkdir()
        (mdir / "data" / "ignored-link").symlink_to(src / "kimi.plugin.json")
        # 再放两个非排除的 managed 独有软链（一个文件软链、一个目录软链）
        (mdir / "extra-file-link").symlink_to(mdir / "kimi.plugin.json")
        (mdir / "extra-dir-link").symlink_to(mdir / "scripts" if (mdir / "scripts").exists() else mdir, target_is_directory=True)

        inst_p = self.kimi_home / "plugins" / "installed.json"
        inst_p.write_text(json.dumps({
            "version": 1, "plugins": [{"id": "msym-plug", "root": str(mdir), "enabled": True}],
        }), encoding="utf-8")

        fs = registration_check.check_official_registration(src, self.kimi_home)
        self.assertIn("KPK-PACK-SYMLINK", [f["rule_id"] for f in fs], "managed 独有软链必须在注册核验中检出")

        r_check = run_py(INSTALL_SCRIPT, [
            "--source-dir", str(src), "--managed-dir", str(mdir), "--kimi-home", str(self.kimi_home), "--check",
        ])
        self.assertNotEqual(r_check.returncode, 0, "--check 在 managed 独有软链时必须非零失败")
        self.assertIn("KPK-PACK-SYMLINK", r_check.stdout + r_check.stderr)

        r_reg = run_py(INSTALL_SCRIPT, [
            "--source-dir", str(src), "--kimi-home", str(self.kimi_home), "--check-registered",
        ])
        self.assertNotEqual(r_reg.returncode, 0)
        self.assertIn("KPK-PACK-SYMLINK", r_reg.stdout + r_reg.stderr)


CHECK_SCRIPT = REPO / "scripts" / "check.py"

if __name__ == "__main__":
    unittest.main()
