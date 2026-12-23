#!/usr/bin/env python3
"""官方插件注册托管核验：验证插件已通过官方通道登记在 managed 并受官方开关管理（只读）。"""
import json
import os
from pathlib import Path

MANAGED_FILES = ("kimi.plugin.json", "VERSION", "CHANGELOG.md", "README.md")
MANAGED_DIRS = ("skills", "references", "templates", "scripts", "hooks", "commands", "locales")
SKIP_DIRS = {"__pycache__"}
SKIP_FILES = {".DS_Store"}


def is_excluded_file(fname):
    return fname in SKIP_FILES or fname.endswith(".pyc") or fname.endswith(".log") or fname == ".env"


def find_manifest_path(source_root):
    root_mf = source_root / "kimi.plugin.json"
    if root_mf.is_file():
        return root_mf
    alt_mf = source_root / ".kimi-plugin" / "plugin.json"
    if alt_mf.is_file():
        return alt_mf
    return root_mf


def collect_expected(source_root):
    out = {}
    for name in MANAGED_FILES:
        p = source_root / name
        if p.is_file():
            out[name] = p.read_bytes()
    alt_mf = source_root / ".kimi-plugin" / "plugin.json"
    if alt_mf.is_file():
        out[".kimi-plugin/plugin.json"] = alt_mf.read_bytes()
    for dname in MANAGED_DIRS:
        d = source_root / dname
        if not d.is_dir():
            continue
        for root, dirs, files in os.walk(str(d)):
            dirs[:] = sorted(x for x in dirs if x not in SKIP_DIRS)
            for fname in sorted(files):
                if is_excluded_file(fname):
                    continue
                fp = Path(root) / fname
                out[fp.relative_to(source_root).as_posix()] = fp.read_bytes()
    return out


def collect_actual(managed_dir):
    out = {}
    if not managed_dir.is_dir():
        return out
    for root, dirs, files in os.walk(str(managed_dir)):
        dirs[:] = sorted(x for x in dirs if x not in SKIP_DIRS)
        for fname in sorted(files):
            if is_excluded_file(fname):
                continue
            fp = Path(root) / fname
            out[fp.relative_to(managed_dir).as_posix()] = fp.read_bytes()
    return out


def resolve_kimi_home(kimi_home=None):
    if kimi_home:
        return Path(kimi_home).expanduser().resolve()
    return Path(os.environ.get("KPK_KIMI_HOME") or str(Path.home() / ".kimi-code")).resolve()


def diff_summary(source_root, managed_dir):
    expected = collect_expected(source_root)
    actual = collect_actual(managed_dir)
    missing = sorted(set(expected) - set(actual))
    extra = sorted(set(actual) - set(expected))
    changed = sorted(k for k in set(expected) & set(actual) if expected[k] != actual[k])
    return missing, extra, changed


def _f(rule_id, message, fix):
    return {"rule_id": rule_id, "message": message, "fix": fix}


def official_install_help(build_dir=None):
    path_hint = str(build_dir) if build_dir else "<干净打包目录>"
    return (
        "必须通过官方通道安装注册：① 桌面「设置 → 插件 → 自定义」输入 %s 点安装；"
        "或 ② 交互式 TUI 运行 /plugins install %s 并确认 Trust and install。"
        "禁止手改 installed.json 或把裸 Skill 目录当插件交付。" % (path_hint, path_hint)
    )


def check_official_registration(source_root, kimi_home=None):
    """返回 [{rule_id, message, fix}]；空列表代表已通过官方注册托管核验。"""
    source_root = Path(source_root).resolve()
    kh = resolve_kimi_home(kimi_home)
    findings = []

    mf_path = find_manifest_path(source_root)
    try:
        manifest = json.loads(mf_path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        return [_f("KPK-REGISTERED-ENTRY", "无法读取源插件清单 %s: %s" % (mf_path, exc), "确保源插件根存在合法 kimi.plugin.json（或 .kimi-plugin/plugin.json）。")]

    pid = manifest.get("name")
    cmd_decl = manifest.get("commands")
    cmd_ok = (isinstance(cmd_decl, str) and cmd_decl.strip() != "") or (
        isinstance(cmd_decl, list) and len(cmd_decl) > 0
    )
    if not cmd_ok:
        findings.append(_f(
            "KPK-REGISTERED-COMMANDS",
            "manifest 未声明非空 commands（官方斜杠命令兜底入口缺失，官方开关无法管理命令入口）",
            "在 kimi.plugin.json 声明 \"commands\": \"./commands/\" 并提供至少一个命令 .md 文件。",
        ))

    inst_path = kh / "plugins" / "installed.json"
    try:
        installed = json.loads(inst_path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        installed = {}
    plugins = installed.get("plugins") if isinstance(installed, dict) else None
    entries = [p for p in (plugins or []) if isinstance(p, dict) and p.get("id") == pid]

    expected_managed = (kh / "plugins" / "managed" / str(pid)).resolve()
    if not entries:
        findings.append(_f(
            "KPK-REGISTERED-ENTRY",
            "插件 id %r 未在官方 %s 中注册（不是官方托管插件；裸 ~/.kimi-code/skills 目录或非托管脚本不算官方插件）" % (pid, inst_path),
            official_install_help(),
        ))
        return findings

    entry = entries[0]
    entry_root_raw = entry.get("root")
    entry_root = Path(entry_root_raw).expanduser().resolve() if isinstance(entry_root_raw, str) and entry_root_raw else None
    if entry_root != expected_managed:
        findings.append(_f(
            "KPK-REGISTERED-ROOT",
            "installed.json 中 root=%r 不是官方托管目录 %s（运行目录不受官方托管）" % (entry_root_raw, expected_managed),
            "卸载非托管记录并通过官方安装通道重新安装到 managed/<id>。" + official_install_help(),
        ))

    if "enabled" not in entry or not isinstance(entry.get("enabled"), bool):
        findings.append(_f(
            "KPK-REGISTERED-ENABLED",
            "installed.json 记录中 enabled 字段缺失或非布尔值（官方开关状态异常）",
            "通过官方设置开关或 /plugins enable、/plugins disable 让官方插件服务规范重写该字段。",
        ))

    missing, extra, changed = diff_summary(source_root, expected_managed)
    if missing or extra or changed:
        findings.append(_f(
            "KPK-REGISTERED-SYNC",
            "官方托管目录 %s 与交付源运行文件不一致（缺=%d 多=%d 不同=%d；示例差异: %s）" % (
                expected_managed, len(missing), len(extra), len(changed), (missing + extra + changed)[:3]
            ),
            "源改动后必须先重新打包，再走官方安装通道更新 managed 副本，不要直接改 managed 文件。" + official_install_help(),
        ))

    return findings
