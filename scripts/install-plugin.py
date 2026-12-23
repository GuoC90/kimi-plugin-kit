#!/usr/bin/env python3
"""打包干净的官方安装源（目录 + zip）并校验源与官方 managed 安装副本一致；不手改 installed.json。"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import sys
import time
import zipfile

SCRIPT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPT_DIR))
import ui_contract  # noqa: E402
import registration_check  # noqa: E402

MANAGED_FILES = ("kimi.plugin.json", "VERSION", "CHANGELOG.md", "README.md")
MANAGED_DIRS = ("skills", "references", "templates", "scripts", "hooks", "commands", "locales")
SKIP_DIRS = {"__pycache__"}
SKIP_FILES = {".DS_Store"}


def sha256_bytes(b):
    return hashlib.sha256(b).hexdigest()


def collect_expected(source_root):
    return registration_check.collect_expected(source_root)


def collect_actual(managed_dir):
    return registration_check.collect_actual(managed_dir)


def validate_source(source_root):
    errors = []
    manifest_path = registration_check.find_manifest_path(source_root)
    if not manifest_path.is_file():
        return ["源目录缺少 kimi.plugin.json（或 .kimi-plugin/plugin.json）"], {}
    text = manifest_path.read_text(encoding="utf-8")
    mfind = ui_contract.check_manifest(text, plugin_root=source_root, check_dir_name=False)
    for f in mfind:
        errors.append("[%s] %s → %s" % (f["rule_id"], f["message"], f["fix"]))
    try:
        manifest = json.loads(text)
    except ValueError:
        return errors or ["kimi.plugin.json JSON 解析失败"], {}

    version = str(manifest.get("version") or "")
    vfile = source_root / "VERSION"
    if not vfile.is_file() or not vfile.read_text(encoding="utf-8").strip():
        errors.append("VERSION 镜像文件缺失或为空（必须与 manifest version 一致）")
    else:
        vv = vfile.read_text(encoding="utf-8").strip()
        if vv != version:
            errors.append("VERSION 文件 %s 与 manifest version %s 不一致" % (vv, version))
    changelog = source_root / "CHANGELOG.md"
    if not changelog.is_file():
        errors.append("CHANGELOG.md 缺失（顶部版本标题必须与 manifest version 一致）")
    else:
        m = re.search(r"^##\s+([^\s]+)", changelog.read_text(encoding="utf-8"), re.M)
        if not m or not ui_contract.SEMVER_RE.match(m.group(1)):
            errors.append("CHANGELOG 顶部未找到合法 SemVer 版本标题")
        elif m.group(1) != version:
            errors.append("CHANGELOG 顶部版本 %s 与 manifest version %s 不一致" % (m.group(1), version))

    for tpl in sorted((source_root / "templates").glob("*/loader.js")) if (source_root / "templates").is_dir() else []:
        for f in ui_contract.check_file(tpl):
            errors.append("模板 %s [%s] %s" % (tpl.relative_to(source_root), f["rule_id"], f["message"]))
        for f in ui_contract.check_js_syntax(tpl.read_bytes().decode("utf-8"), path=str(tpl)):
            errors.append("模板 %s [%s] %s" % (tpl.relative_to(source_root), f["rule_id"], f["message"]))

    for extra_tpl in (
        source_root / "templates" / "full-page" / "web" / "index.html",
        source_root / "templates" / "full-page" / "web" / "tokens-bridge.css",
    ):
        if extra_tpl.is_file():
            for f in ui_contract.check_file(extra_tpl):
                errors.append("模板 %s [%s] %s" % (extra_tpl.relative_to(source_root), f["rule_id"], f["message"]))
        elif (source_root / "templates" / "full-page").exists():
            errors.append("缺少 full-page 模板必需文件 %s" % extra_tpl.relative_to(source_root))

    pkg_manifest = source_root / "templates" / "plugin-package" / "kimi.plugin.json"
    if pkg_manifest.is_file():
        for f in ui_contract.check_manifest(pkg_manifest.read_text(encoding="utf-8"), plugin_root=pkg_manifest.parent, check_dir_name=False):
            errors.append("plugin-package 模板 manifest [%s] %s" % (f["rule_id"], f["message"]))

    return errors, manifest


def run_check(source_root, managed_dir):
    errors, manifest = validate_source(source_root)
    if errors:
        for e in errors:
            print("[validate] %s" % e)
        return 1

    expected = collect_expected(source_root)
    actual = collect_actual(managed_dir)
    missing = sorted(set(expected) - set(actual))
    extra = sorted(set(actual) - set(expected))
    changed = sorted(k for k in set(expected) & set(actual) if expected[k] != actual[k])

    if missing or extra or changed:
        print("[install-check] 源与官方安装副本不一致 (%s): 缺少=%s 多出=%s 内容不同=%s" % (managed_dir, missing, extra, changed))
        return 1
    print("[install-check] OK: %d 个受管运行文件与安装目录一致 (version=%s)" % (len(expected), manifest.get("version")))
    return 0


def run_pack(source_root, build_dir):
    errors, manifest = validate_source(source_root)
    if errors:
        for e in errors:
            print("[validate] %s" % e)
        return 1

    src_real = source_root.resolve()
    build_real = build_dir.resolve()
    if build_real == src_real or build_dir.resolve() in (Path("/").resolve(), Path.home().resolve()):
        print("[install] 拒绝把 build 目录设为源根或系统根目录: %s" % build_dir, file=sys.stderr)
        return 1

    import tempfile
    build_dir.parent.mkdir(parents=True, exist_ok=True)
    staging = Path(tempfile.mkdtemp(prefix=".kpk-build-", dir=str(build_dir.parent)))
    expected = collect_expected(source_root)
    moved_old = None
    try:
        for rel, data in expected.items():
            dst = staging / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            dst.write_bytes(data)
            src_file = source_root / rel
            mode = (src_file.stat().st_mode & 0o777) if src_file.exists() else 0o644
            os.chmod(str(dst), mode)

        if build_dir.exists():
            moved_old = build_dir.parent / (build_dir.name + ".prev-%d-%d" % (int(time.time()), os.getpid()))
            os.rename(str(build_dir), str(moved_old))
        os.rename(str(staging), str(build_dir))
    except Exception:
        if moved_old is not None and moved_old.exists() and not build_dir.exists():
            os.rename(str(moved_old), str(build_dir))
        raise
    finally:
        if staging.exists():
            shutil.rmtree(str(staging))

    zip_path = build_dir.parent / ("%s-%s.zip" % (manifest.get("name"), manifest.get("version")))
    zip_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_zip = zip_path.with_suffix(".zip.tmp")
    with zipfile.ZipFile(str(tmp_zip), "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for rel in sorted(expected):
            zf.write(str(build_dir / rel), arcname=rel)
    os.replace(str(tmp_zip), str(zip_path))
    if moved_old is not None and moved_old.exists():
        print("[install] 旧构建目录已保留为备份以便回滚: %s" % moved_old)

    print("[install] 干净官方安装源已生成: %s（%d 个文件）" % (build_dir, len(expected)))
    print("[install] 可选 zip 安装包: %s" % zip_path)
    print("[install] 下一步官方安装（任选其一，均为官方 PluginService.installPlugin 原生通道）：")
    print("  1) 桌面「设置 → 插件 → 自定义」输入上述目录路径点击安装（运行中的桌面立即重载）。")
    print("  2) 交互式 TUI 输入 /plugins install %s 并在确认弹窗选 Trust and install（按提示 /reload 或新会话生效）。" % build_dir)
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description="kimi-plugin-kit 官方插件打包与安装一致性检查（不改 installed.json）")
    parser.add_argument("--source-dir", help="源插件包根目录（默认仓库根或 KPK_SOURCE_DIR）")
    parser.add_argument("--build-dir", help="干净打包输出目录（默认 build/install-src 或 KPK_BUILD_DIR）")
    parser.add_argument("--managed-dir", help="官方 managed 安装目录（默认 ~/.kimi-code/plugins/managed/<id> 或 KPK_MANAGED_DIR）")
    parser.add_argument("--check", action="store_true", help="只校验源受管集合与 managed 目录哈希一致，不写入任何文件")
    parser.add_argument("--check-registered", action="store_true", help="校验已作为官方插件注册到 managed/installed.json 且受官方开关与托管约束")
    parser.add_argument("--kimi-home", help="KIMI_CODE_HOME 根目录（默认 KPK_KIMI_HOME 或 ~/.kimi-code）")
    args = parser.parse_args(argv)

    source_root = Path(
        args.source_dir or os.environ.get("KPK_SOURCE_DIR") or str(SCRIPT_DIR.parent)
    ).resolve()

    manifest_file = source_root / "kimi.plugin.json"
    default_id = "kimi-plugin-kit"
    if manifest_file.is_file():
        try:
            default_id = json.loads(manifest_file.read_text(encoding="utf-8")).get("name") or default_id
        except ValueError:
            pass

    build_dir = Path(
        args.build_dir or os.environ.get("KPK_BUILD_DIR") or str(source_root / "build" / "install-src")
    ).resolve()
    managed_dir = Path(
        args.managed_dir or os.environ.get("KPK_MANAGED_DIR") or str(Path.home() / ".kimi-code" / "plugins" / "managed" / default_id)
    )

    if args.check_registered:
        findings = registration_check.check_official_registration(source_root, args.kimi_home)
        if findings:
            for i, f in enumerate(findings, 1):
                print("%d. [%s] %s" % (i, f["rule_id"], f["message"]))
                print("   修法: %s" % f["fix"])
            return 1
        print("[registered-check] OK: %s 已官方注册在 managed/%s 且启用状态与托管文件正常" % (default_id, default_id))
        return 0
    if args.check:
        return run_check(source_root, managed_dir)
    return run_pack(source_root, build_dir)


if __name__ == "__main__":
    sys.exit(main())
