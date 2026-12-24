#!/usr/bin/env python3
"""官方插件注册托管与运行文件一致性核验（只读 installed.json 与 managed 目录）。"""
import fnmatch
import json
import os
from pathlib import Path
import re
from urllib.parse import urlparse


def _f(rule_id, message, fix):
    return {"rule_id": rule_id, "level": "error", "message": message, "fix": fix}


def resolve_kimi_home(kimi_home=None):
    """KIMI_CODE_HOME 解析优先级：显式参数 > KIMI_CODE_HOME > KPK_KIMI_HOME（兼容） > ~/.kimi-code。"""
    if kimi_home is not None and str(kimi_home).strip():
        return Path(kimi_home).expanduser().resolve()
    env_kh = os.environ.get("KIMI_CODE_HOME")
    if env_kh and env_kh.strip():
        return Path(env_kh).expanduser().resolve()
    env_legacy = os.environ.get("KPK_KIMI_HOME")
    if env_legacy and env_legacy.strip():
        return Path(env_legacy).expanduser().resolve()
    return Path.home().joinpath(".kimi-code").resolve()


def find_manifest_path(source_root):
    source_root = Path(source_root)
    root_mf = source_root / "kimi.plugin.json"
    if root_mf.is_file():
        return root_mf
    alt_mf = source_root / ".kimi-plugin" / "plugin.json"
    if alt_mf.is_file():
        return alt_mf
    return root_mf


def load_kpkignore(source_root):
    f = Path(source_root) / ".kpkignore"
    if not f.is_file():
        return []
    out = []
    try:
        for line in f.read_text(encoding="utf-8", errors="replace").splitlines():
            s = line.strip()
            if not s or s.startswith("#"):
                continue
            s = s.replace("\\", "/")
            while s.startswith("./"):
                s = s[2:]
            out.append(s)
    except OSError:
        return []
    return out


def is_excluded_relpath(rel_posix, extra_patterns=None):
    parts = [p for p in rel_posix.split("/") if p]
    if not parts:
        return True
    if any(p in (".git", "__pycache__") for p in parts):
        return True
    if len(parts) > 1 and parts[0] in ("build", "tests", "docs"):
        return True
    name = parts[-1]
    name_l = name.lower()
    if name in (".DS_Store", ".gitignore", ".kpkignore"):
        return True
    if name == ".env" or (name.startswith(".env.") and name != ".env.example"):
        return True
    if name_l.endswith((".pyc", ".log", ".pem", ".key", ".p12")):
        return True
    if name_l.startswith("id_rsa"):
        return True

    for pat in extra_patterns or ():
        p = pat.strip()
        if not p:
            continue
        prefix = p.rstrip("/")
        if prefix and (rel_posix == prefix or rel_posix.startswith(prefix + "/")):
            return True
        if fnmatch.fnmatch(rel_posix, p) or ("/" not in p and fnmatch.fnmatch(name, p)):
            return True
    return False


def iter_package_files(root, extra_patterns=None):
    root = Path(root)
    out = {}
    if not root.is_dir():
        return out
    root_real = root.resolve()
    for dirpath, dirnames, filenames in os.walk(str(root_real), followlinks=False):
        cur = Path(dirpath)
        kept_dirs = []
        for d in sorted(dirnames):
            if d in (".git", "__pycache__"):
                continue
            dp = cur / d
            if dp.is_symlink():
                continue
            kept_dirs.append(d)
        dirnames[:] = kept_dirs
        for fname in sorted(filenames):
            fp = cur / fname
            if fp.is_symlink() or not fp.is_file():
                continue
            try:
                rel = fp.relative_to(root_real).as_posix()
            except ValueError:
                continue
            if is_excluded_relpath(rel, extra_patterns):
                continue
            out[rel] = fp.read_bytes()
    return out


def collect_expected(source_root):
    pats = load_kpkignore(source_root)
    return iter_package_files(source_root, pats)


def collect_actual(managed_dir, extra_patterns=None):
    return iter_package_files(managed_dir, extra_patterns)


def diff_summary(source_root, managed_dir):
    pats = load_kpkignore(source_root)
    expected = iter_package_files(source_root, pats)
    actual = iter_package_files(managed_dir, pats)
    missing = sorted(set(expected) - set(actual))
    extra = sorted(set(actual) - set(expected))
    changed = sorted(k for k in set(expected) & set(actual) if expected[k] != actual[k])
    return missing, extra, changed


_PEM_PRIVATE_RE = re.compile(rb"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----")
_AWS_KEY_RE = re.compile(rb"\bAKIA[0-9A-Z]{16}\b")


def find_secret_leaks(source_root, files_map=None):
    expected = files_map if files_map is not None else collect_expected(source_root)
    out = []
    for rel in sorted(expected):
        data = expected[rel]
        if b"\x00" in data[:8000]:
            continue
        if _PEM_PRIVATE_RE.search(data) or _AWS_KEY_RE.search(data):
            out.append(_f(
                "KPK-PACK-SECRET",
                "待打包文件 %s 含疑似私钥或云密钥明文内容，已拒绝打包（不输出秘密内容）" % rel,
                "将密钥/私钥移出插件目录或加入 .kpkignore，改用环境变量或 $KIMI_CODE_HOME 下 0600 权限的数据文件。",
            ))
    return out


def find_package_symlinks(root, extra_patterns=None):
    root = Path(root)
    if not root.is_dir():
        return []
    pats = extra_patterns if extra_patterns is not None else load_kpkignore(root)
    root_real = root.resolve()
    out = []
    for dirpath, dirnames, filenames in os.walk(str(root_real), followlinks=False):
        cur = Path(dirpath)
        next_dirs = []
        for d in sorted(dirnames):
            dp = cur / d
            try:
                rel_d = dp.relative_to(root_real).as_posix()
            except ValueError:
                continue
            if d in (".git", "__pycache__") or rel_d in ("build", "tests", "docs"):
                continue
            if dp.is_symlink():
                if not is_excluded_relpath(rel_d, pats):
                    out.append(rel_d)
                continue
            next_dirs.append(d)
        dirnames[:] = next_dirs
        for fname in sorted(filenames):
            fp = cur / fname
            try:
                rel = fp.relative_to(root_real).as_posix()
            except ValueError:
                continue
            if fp.is_symlink() and not is_excluded_relpath(rel, pats):
                out.append(rel)
    return sorted(set(out))


def check_package_symlinks(root, extra_patterns=None):
    root_path = Path(root).resolve()
    out = []
    for rel in find_package_symlinks(root_path, extra_patterns=extra_patterns):
        out.append(_f(
            "KPK-PACK-SYMLINK",
            "目录 %s 内存在符号链接 %s：为保证源与 managed 文件集精确比对，非忽略软链一律拒绝" % (root_path, rel),
            "将符号链接替换为真实文件（或确认它是 .kpkignore 明确排除的本地数据软链）后重新核验；源与 managed 两侧都会按同一规则检查。",
        ))
    return out


def has_dom_loader(source_root, files_map=None):
    expected = files_map if files_map is not None else collect_expected(source_root)
    for rel, data in expected.items():
        low = rel.lower()
        if not low.endswith((".js", ".mjs")):
            continue
        if low.startswith("desktop/") and low.endswith(".js"):
            return True
        if re.search(rb"@(?:kpk|kpi)-ui\s+kind=", data):
            return True
    return False


def resolve_desktop_dist(desktop_dist=None):
    if desktop_dist is not None and str(desktop_dist).strip():
        return Path(desktop_dist).expanduser().resolve()
    env_d = os.environ.get("KPK_DESKTOP_DIST_DIR")
    if env_d and env_d.strip():
        return Path(env_d).expanduser().resolve()
    candidates = [
        Path("/Applications/Kimi Code.app/Contents/Resources/desktop-dist"),
        Path.home() / "Applications" / "Kimi Code.app" / "Contents" / "Resources" / "desktop-dist",
    ]
    for c in candidates:
        if (c / "index.html").is_file():
            return c.resolve()
    return candidates[0].resolve()


def _script_srcs(html):
    srcs = []
    for tag_m in re.finditer(r"<script\b[^>]*>", html, re.I):
        tag = tag_m.group(0)
        m = re.search(r"\bsrc\s*=\s*(?:\"([^\"]*)\"|'([^']*)'|([^\s>]+))", tag, re.I)
        if m:
            srcs.append(m.group(1) if m.group(1) is not None else (m.group(2) if m.group(2) is not None else m.group(3)))
    return srcs


def check_entry_payload_consistency(source_root, desktop_dist=None):
    source_root = Path(source_root).resolve()
    cfg_path = source_root / "kpk.config.json"
    if not cfg_path.is_file():
        return []
    try:
        cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        return [_f("KPK-ENTRY-PAYLOAD", "kpk.config.json 读取或解析失败: %s" % exc, "修正 kpk.config.json 为合法 JSON 对象。")]
    if not isinstance(cfg, dict) or cfg.get("entryPayload") is None:
        return []
    ep = cfg.get("entryPayload")
    if not isinstance(ep, dict):
        return [_f("KPK-ENTRY-PAYLOAD", "kpk.config.json.entryPayload 必须是对象", "提供 source、payloadFile、tagSrcIncludes 字段。")]
    for k in ("source", "payloadFile", "tagSrcIncludes"):
        if not isinstance(ep.get(k), str) or not ep[k].strip():
            return [_f("KPK-ENTRY-PAYLOAD", "entryPayload.%s 缺失或不是非空字符串" % k, "补齐 entryPayload.%s 配置。" % k)]

    src_loader = (source_root / ep["source"]).resolve()
    try:
        src_loader.relative_to(source_root)
    except ValueError:
        return [_f("KPK-ENTRY-PAYLOAD", "entryPayload.source 越出插件根目录", "将 loader 源文件放在插件包根目录内。")]
    if not src_loader.is_file():
        return [_f("KPK-ENTRY-PAYLOAD", "entryPayload 源 loader 不存在: %s" % ep["source"], "创建或修正 entryPayload.source 指向的 loader 文件。")]

    expected_bytes = src_loader.read_bytes()
    reps = ep.get("replacements")
    if reps is not None:
        if not isinstance(reps, list):
            return [_f("KPK-ENTRY-PAYLOAD", "entryPayload.replacements 须为数组", "改为 [{\"from\": \"...\", \"to\": \"...\"}] 列表。")]
        for item in reps:
            if not isinstance(item, dict) or not isinstance(item.get("from"), str) or not item.get("from") or not isinstance(item.get("to"), str):
                return [_f("KPK-ENTRY-PAYLOAD", "entryPayload.replacements 每项须含非空 from 字符串与 to 字符串", "修正 replacements 条目结构。")]
            expected_bytes = expected_bytes.replace(item["from"].encode("utf-8"), item["to"].encode("utf-8"))

    dist = resolve_desktop_dist(desktop_dist)
    payload_path = (dist / ep["payloadFile"]).resolve()
    index_path = (dist / "index.html").resolve()
    try:
        payload_path.relative_to(dist)
        index_path.relative_to(dist)
    except ValueError:
        return [_f("KPK-ENTRY-PAYLOAD", "entryPayload.payloadFile 越出 desktop-dist 目录", "修正 payloadFile 为 desktop-dist 内相对路径。")]

    payload_match = False
    if payload_path.is_file():
        payload_match = payload_path.read_bytes() == expected_bytes
    tag_present = False
    if index_path.is_file():
        html = index_path.read_text(encoding="utf-8", errors="replace")
        dist_real = dist.resolve()
        index_parent = index_path.resolve().parent
        for src in _script_srcs(html):
            u = urlparse(src)
            if u.scheme or u.netloc or not u.path:
                continue
            norm_path = "/" + u.path.lstrip("/")
            if ep["tagSrcIncludes"] not in src and ep["tagSrcIncludes"] not in norm_path:
                continue
            if u.path.startswith("/"):
                cand = (dist_real / u.path.lstrip("/")).resolve()
            else:
                cand = (index_parent / u.path).resolve()
            try:
                cand.relative_to(dist_real)
            except ValueError:
                continue
            if cand == payload_path.resolve():
                tag_present = True
                break

    if payload_match and tag_present:
        return []
    return [_f(
        "KPK-ENTRY-PAYLOAD",
        "宿主引导载荷未同步（loader 三方一致性失败：载荷字节一致=%s，index.html 引导标签在位=%s；源=%s，目标=%s）" % (
            payload_match, tag_present, src_loader, payload_path
        ),
        "先官方安装插件使 managed 更新，再用插件自带维护脚本（如 desktop-entry.mjs --apply）刷新 desktop-dist 载荷并复核；刷新后请用户在方便时按一次 Cmd+R 让宿主加载新版 loader。",
    )]


def official_install_help(build_dir=None):
    path_hint = str(build_dir) if build_dir else "<干净打包目录>"
    return (
        "通过官方通道安装注册：① 工具封装官方 TUI：python3 <kit>/scripts/install-plugin.py --source-dir <插件源根> --install；"
        "② 桌面「设置 → 插件 → 自定义」输入 %s 点安装；③ 交互式 TUI 运行 /plugins install %s 并选 Trust and install。"
        "禁止手改 installed.json 或把裸 Skill 目录当插件交付。" % (path_hint, path_hint)
    )


def check_official_registration(source_root, kimi_home=None, check_entry_payload=True, desktop_dist=None):
    """返回 [{rule_id, level, message, fix}]；空列表代表已通过官方注册托管核验。"""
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
    if not cmd_ok and has_dom_loader(source_root):
        findings.append(_f(
            "KPK-REGISTERED-COMMANDS",
            "插件包含 DOM loader 但 manifest 未声明非空 commands（官方斜杠命令兜底入口缺失）",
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
            "插件 id %r 未在官方 %s 中注册（不是官方托管插件；裸 Skill 目录或非托管拷贝不算官方插件）" % (pid, inst_path),
            official_install_help(),
        ))
        return findings

    entry = entries[0]
    entry_root_raw = entry.get("root")
    entry_root = Path(entry_root_raw).expanduser().resolve() if isinstance(entry_root_raw, str) and entry_root_raw else None
    if entry_root != expected_managed:
        findings.append(_f(
            "KPK-REGISTERED-ROOT",
            "installed.json 中 root=%r 不是官方托管目录 %s" % (entry_root_raw, expected_managed),
            "通过官方安装通道重新安装到 managed/<id>。" + official_install_help(),
        ))

    if "enabled" not in entry or not isinstance(entry.get("enabled"), bool):
        findings.append(_f(
            "KPK-REGISTERED-ENABLED",
            "installed.json 记录中 enabled 字段缺失或非布尔值（官方开关状态异常）",
            "通过官方设置开关或官方 TUI /plugins enable、/plugins disable <id> 切换，让官方插件服务重写该字段。",
        ))

    missing, extra, changed = diff_summary(source_root, expected_managed)
    if missing or extra or changed:
        findings.append(_f(
            "KPK-REGISTERED-SYNC",
            "官方托管目录 %s 与交付源运行文件不一致（缺=%d 多=%d 不同=%d；示例差异: %s）" % (
                expected_managed, len(missing), len(extra), len(changed), (missing + extra + changed)[:3]
            ),
            "源改动后必须先通过官方安装通道更新 managed 副本（如 install-plugin.py --source-dir <源> --install），不要直接改 managed 文件。" + official_install_help(),
        ))

    findings.extend(check_package_symlinks(source_root))
    findings.extend(check_package_symlinks(expected_managed, extra_patterns=load_kpkignore(source_root)))

    if check_entry_payload:
        findings.extend(check_entry_payload_consistency(source_root, desktop_dist=desktop_dist))

    return findings
