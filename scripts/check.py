#!/usr/bin/env python3
"""CLI: 检查 kimi.plugin.json 或插件 UI 文件（.js/.html/.css）是否符合 kimi-plugin-kit 规范。"""
import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ui_contract  # noqa: E402
import registration_check  # noqa: E402


def is_manifest_path(p):
    name = p.name
    if name == "kimi.plugin.json":
        return True
    return name == "plugin.json" and p.parent.name == ".kimi-plugin"


def check_one(path_str, require_registered=False, kimi_home=None):
    p = Path(path_str)
    if not p.is_file():
        return None
    text = p.read_bytes().decode("utf-8", errors="strict")
    if is_manifest_path(p):
        resolved = p.resolve()
        plugin_root = resolved.parent.parent if (resolved.name == "plugin.json" and resolved.parent.name == ".kimi-plugin") else resolved.parent
        findings = ui_contract.check_manifest(text, plugin_root=plugin_root, check_dir_name=False)
        if require_registered:
            findings = findings + registration_check.check_official_registration(plugin_root, kimi_home)
        return findings
    findings = ui_contract.check_text(text, path=str(p))
    if p.suffix.lower() == ".js":
        findings = findings + ui_contract.check_js_syntax(text, path=str(p))
    return findings


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="check.py",
        description="检查 kimi.plugin.json 与 Kimi Code 插件 UI/生命周期文件是否符合 kimi-plugin-kit 规范",
    )
    parser.add_argument("files", nargs="*", help="待检查的 kimi.plugin.json 或 .js / .html / .css 文件路径")
    parser.add_argument("--json", action="store_true", help="以 JSON 输出结果")
    parser.add_argument("--require-registered", action="store_true", help="额外核验该插件已作为官方插件注册到官方 managed/installed.json")
    parser.add_argument("--kimi-home", help="KIMI_CODE_HOME 根目录（默认 KPK_KIMI_HOME 或 ~/.kimi-code）")
    args = parser.parse_args(argv)

    if not args.files:
        parser.print_usage(sys.stderr)
        print("错误：至少提供一个待检查文件路径", file=sys.stderr)
        return 2

    results = {}
    missing = []
    total_findings = 0
    for f in args.files:
        fs = check_one(f, require_registered=args.require_registered, kimi_home=args.kimi_home)
        if fs is None:
            missing.append(f)
        else:
            results[f] = fs
            total_findings += len(fs)

    if args.json:
        print(json.dumps({"files": results, "missing": missing, "total": total_findings}, ensure_ascii=False, indent=2))
    else:
        for f in missing:
            print("[错误] 文件不存在或不是普通文件: %s" % f)
        for f, fs in results.items():
            if not fs:
                print("[通过] %s" % f)
            else:
                print("[不合规] %s（%d 项违规）" % (f, len(fs)))
                for i, item in enumerate(fs, 1):
                    print("  %d. [%s] %s" % (i, item["rule_id"], item["message"]))
                    print("     修法: %s" % item["fix"])
        if total_findings:
            print("共 %d 项规范违规，请按修法修正后重跑 check.py。" % total_findings)

    if missing:
        return 2 if not results else 1
    return 1 if total_findings else 0


if __name__ == "__main__":
    sys.exit(main())
