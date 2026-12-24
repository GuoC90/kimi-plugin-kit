#!/usr/bin/env python3
"""CLI: 检查 kimi.plugin.json、插件目录或单文件是否符合 kimi-plugin-kit 规范。"""
import argparse
import json
import os
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ui_contract  # noqa: E402
import registration_check  # noqa: E402

CHECK_SUFFIXES = (".js", ".mjs", ".cjs", ".html", ".css")


def is_manifest_path(p):
    name = p.name
    if name == "kimi.plugin.json":
        return True
    return name == "plugin.json" and p.parent.name == ".kimi-plugin"


def _manifest_root(p):
    rp = Path(p).resolve()
    if rp.name == "plugin.json" and rp.parent.name == ".kimi-plugin":
        return rp.parent.parent
    return rp.parent


def _find_plugin_root(start):
    cur = Path(start).resolve()
    if cur.is_file():
        cur = cur.parent
    for cand in [cur] + list(cur.parents)[:10]:
        if (cand / "kimi.plugin.json").is_file() or (cand / ".kimi-plugin" / "plugin.json").is_file():
            return cand
    return None


def _dir_files(d):
    out = []
    for dirpath, dirnames, filenames in os.walk(str(d)):
        dirnames[:] = sorted(x for x in dirnames if x not in (".git", "__pycache__", "node_modules"))
        for fname in sorted(filenames):
            fp = Path(dirpath) / fname
            if is_manifest_path(fp) or fp.suffix.lower() in CHECK_SUFFIXES:
                out.append(fp.resolve())
    return sorted(set(out))


def _filter_findings(findings, text, no_style=False, respect_exemptions=False):
    ex = ui_contract.extract_style_exemptions(text) if respect_exemptions else set()
    out = []
    for f in findings:
        if no_style and f.get("level", "error") == "style":
            continue
        if respect_exemptions and f["rule_id"] in ex:
            continue
        out.append(f)
    return out


def _check_one_path(p, plugin_root, explicit_single, args):
    text = p.read_bytes().decode("utf-8", errors="strict")
    if is_manifest_path(p):
        root = _manifest_root(p)
        findings = ui_contract.check_manifest(text, plugin_root=root, check_dir_name=False)
        return "manifest", findings, text, root

    kind_override = args.kind if (explicit_single and args.kind != "auto") else None
    if kind_override:
        role = kind_override
    elif explicit_single:
        if p.suffix.lower() == ".mjs" and not ("@kpk-ui" in text or "@kpi-ui" in text):
            role = ui_contract.classify_file(p, text, plugin_root=plugin_root, explicit=False)
        else:
            role = ui_contract.classify_file(p, text, plugin_root=plugin_root, explicit=True)
    else:
        role = ui_contract.classify_file(p, text, plugin_root=plugin_root, explicit=False)

    if role == "manifest":
        root = _manifest_root(p) if is_manifest_path(p) else (plugin_root or p.parent)
        return role, ui_contract.check_manifest(text, plugin_root=root, check_dir_name=False), text, root
    if role == "loader":
        return role, ui_contract.check_text(text, path=str(p)) + ui_contract.check_js_syntax(text, path=str(p)), text, plugin_root
    if role == "page":
        return role, ui_contract.check_html(text, path=str(p)), text, plugin_root
    if role == "css":
        return role, ui_contract.check_text(text, path=str(p), file_type="css"), text, plugin_root
    if role == "plain-css":
        return role, [], text, plugin_root
    return "script", ui_contract.check_js_syntax(text, path=str(p)), text, plugin_root


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="check.py",
        description="检查 Kimi Code 插件目录、manifest 或 UI/脚本文件是否符合 kimi-plugin-kit 规范",
    )
    parser.add_argument("files", nargs="*", help="待检查的插件目录、kimi.plugin.json 或代码/HTML/CSS 文件路径")
    parser.add_argument("--json", action="store_true", help="以 JSON 输出结果")
    parser.add_argument("--require-registered", action="store_true", help="额外核验插件已官方注册到 managed/installed.json（含可选 entryPayload 核验）")
    parser.add_argument("--kimi-home", help="KIMI_CODE_HOME 根目录（默认 KIMI_CODE_HOME 环境变量或 ~/.kimi-code）")
    parser.add_argument("--desktop-dist", help="entryPayload 核验用 desktop-dist 目录覆盖（默认 KPK_DESKTOP_DIST_DIR 或系统桌面目录）")
    parser.add_argument("--no-style", action="store_true", help="不报告 level=style 的建议级提示")
    parser.add_argument("--respect-exemptions", action="store_true", help="尊重文件内 @kpk-style-exempt 精确豁免注释（默认严格全报）")
    parser.add_argument("--kind", choices=("auto", "manifest", "loader", "page", "script", "css"), default="auto",
                        help="显式单文件时的角色覆盖（目录内文件始终按角色自动分类）")
    parser.add_argument("--session-id", help="把本会话记录为已阅读规范（闸门 1 自证），并打印写入的状态文件路径")
    args = parser.parse_args(argv)

    if not args.files:
        parser.print_usage(sys.stderr)
        print("错误：至少提供一个待检查文件或插件目录路径", file=sys.stderr)
        return 2

    expanded = []
    missing = []
    reg_roots = []

    for f in args.files:
        p = Path(f)
        if not p.exists():
            missing.append(f)
            continue
        if p.is_dir():
            rp = p.resolve()
            if registration_check.find_manifest_path(rp).is_file():
                expected = registration_check.collect_expected(rp)
                for rel in sorted(expected):
                    fp = rp / rel
                    if is_manifest_path(fp) or fp.suffix.lower() in CHECK_SUFFIXES:
                        expanded.append((fp, rp, False))
                reg_roots.append(rp)
            else:
                for fp in _dir_files(rp):
                    expanded.append((fp, None, False))
            continue
        if p.is_file():
            rp = p.resolve()
            if is_manifest_path(rp):
                root = _manifest_root(rp)
                expanded.append((rp, root, True))
                reg_roots.append(root)
            else:
                pr = _find_plugin_root(rp)
                expanded.append((rp, pr, True))
            continue
        missing.append(f)

    results = {}
    total_findings = 0
    seen_keys = set()
    for p, pr, explicit_single in expanded:
        key = str(p)
        if key in seen_keys:
            continue
        seen_keys.add(key)
        try:
            _, fs, text, _ = _check_one_path(p, pr, explicit_single, args)
            if args.respect_exemptions:
                fs = _filter_findings(fs, text, no_style=False, respect_exemptions=True)
            results[key] = fs
        except (OSError, UnicodeDecodeError) as exc:
            results[key] = [{
                "rule_id": "KPK-FILE-READ",
                "level": "error",
                "message": "读取或 UTF-8 解码文件失败: %s" % exc,
                "fix": "确保检查目标为可读 UTF-8 文本文件。",
            }]

    checked_roots = []
    if args.require_registered:
        for r in reg_roots:
            if r not in checked_roots:
                checked_roots.append(r)
    for root in checked_roots:
        key = str(root / "kimi.plugin.json") if (root / "kimi.plugin.json").is_file() else str(root)
        reg_fs = registration_check.check_official_registration(
            root, args.kimi_home, check_entry_payload=True, desktop_dist=args.desktop_dist
        )
        if key in results:
            results[key] = results[key] + reg_fs
        else:
            results[key] = reg_fs
            seen_keys.add(key)

    if args.no_style:
        for k in list(results.keys()):
            results[k] = [f for f in results[k] if f.get("level", "error") != "style"]

    total_findings = sum(len(v) for v in results.values())

    if args.json:
        print(json.dumps({"files": results, "missing": missing, "total": total_findings}, ensure_ascii=False, indent=2))
    else:
        for f in missing:
            print("[错误] 文件或目录不存在/不可读: %s" % f)
        for f, fs in results.items():
            if not fs:
                print("[通过] %s" % f)
            else:
                print("[不合规] %s（%d 项违规）" % (f, len(fs)))
                for i, item in enumerate(fs, 1):
                    lvl = item.get("level", "error")
                    print("  %d. [%s] (%s) %s" % (i, item["rule_id"], lvl, item["message"]))
                    print("     修法: %s" % item["fix"])
        if total_findings:
            print("共 %d 项规范违规，请按修法修正后重跑 check.py。" % total_findings)

    if args.session_id and not missing:
        sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "hooks"))
        try:
            import ui_guard  # noqa: E402
            sf = ui_guard.record_session_attestation(args.session_id, source="check.py")
            print("[kpk-guard] 闸门 1 自证状态已写入: %s" % sf)
        except Exception as exc:
            print("[错误] 写入闸门 1 自证状态失败: %s" % exc, file=sys.stderr)
            return 2

    if missing:
        return 2
    return 1 if total_findings else 0


if __name__ == "__main__":
    sys.exit(main())
