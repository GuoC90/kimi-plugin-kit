#!/usr/bin/env python3
"""kimi-plugin-kit 双闸门 Hook（manifest 驱动，纯标准库，兼容 Python 3.9，5s 超时内毫秒级执行）。"""
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import re
import shlex
import sys
import time

SCRIPT_HOME = Path(__file__).resolve().parents[1] / "scripts"
if str(SCRIPT_HOME) not in sys.path:
    sys.path.insert(0, str(SCRIPT_HOME))

import ui_contract  # noqa: E402
import registration_check  # noqa: E402

REPO_OR_PKG_DIR = Path(__file__).resolve().parents[1]
STATE_TTL_SECONDS = 7 * 24 * 3600
AUDIT_MAX_BYTES = 5 * 1024 * 1024


def _is_desktop_index_html(abs_p):
    try:
        rp = Path(abs_p).resolve()
    except OSError:
        rp = Path(abs_p)
    if rp.name != "index.html" or rp.parent.name != "desktop-dist":
        return False
    p2 = rp.parent.parent
    p3 = p2.parent
    p4 = p3.parent
    if p2.name == "Resources" and p3.name == "Contents" and p4.name.endswith(".app"):
        return True
    for env_key in ("KPK_DESKTOP_DIST_DIR", "KPK_TEST_DESKTOP_DIST"):
        val = os.environ.get(env_key)
        if val and val.strip():
            try:
                if rp == (Path(val).expanduser().resolve() / "index.html"):
                    return True
            except OSError:
                pass
    return False


def _script_src_keys(text):
    keys = []
    tags = re.findall(r"<script\b[^>]*>", text or "", re.I)
    for tag in tags:
        m = re.search(r"\bsrc\s*=\s*(?:\"([^\"]*)\"|'([^']*)'|([^\s>]+))", tag, re.I)
        if m:
            src = m.group(1) if m.group(1) is not None else (m.group(2) if m.group(2) is not None else m.group(3))
            pathname = (src or "").split("#", 1)[0].split("?", 1)[0]
            keys.append(("src", pathname))
        else:
            keys.append(("inline", tag))
    return Counter(keys), len(tags)


def _index_injection_msg(target_desc):
    return (
        "[kpk] 拦截向桌面启动页 desktop-dist/index.html 手动新增 <script> 标签：" + str(target_desc) + "\n"
        "原因：新增启动页脚本标签属于宿主渲染层引导注入，官方「设置 → 插件」开关不会直接管理该标签本身。\n"
        "请按路线选择合规做法：\n"
        "- 路线 A（纯官方能力，推荐新建插件）：官方安装到 managed，入口使用官方 commands、MCP/Skill 与内置浏览器打开页面，无需新增 <script>；\n"
        "- 路线 B（官方托管 + 已授权存量 DOM 增强）：插件本体先官方注册托管，存量历史引导标签仅在用户知情同意后由插件自带维护脚本（默认只读、显式 --apply 写入）维护，loader 须实现 /plugin-state 官方开关生命周期。\n"
        "注意：Hook 仅防呆拦截 Edit/Write 与简单 shell 直写，不是阻止任意子进程写盘的沙箱；已有标签仅改 ?v= 参数或删除标签不会被本规则误拦。"
    )


def _state_dir():
    raw = os.environ.get("KPK_STATE_DIR")
    if raw and raw.strip():
        return Path(raw)
    return registration_check.resolve_kimi_home() / "kpk-guard-state"


def _plugin_root():
    return Path(
        os.environ.get("KPK_PLUGIN_ROOT")
        or os.environ.get("KIMI_PLUGIN_ROOT")
        or str(REPO_OR_PKG_DIR)
    ).resolve()


def _source_repo_dir():
    raw = os.environ.get("KPK_SOURCE_REPO_DIR")
    return Path(raw).expanduser() if raw and raw.strip() else None


def _manifest():
    try:
        return json.loads((_plugin_root() / "kimi.plugin.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _plugin_id():
    m = _manifest()
    name = m.get("name")
    return name if isinstance(name, str) and name else "kimi-plugin-kit"


def _current_version():
    m = _manifest()
    v = m.get("version")
    if isinstance(v, str) and v.strip():
        return v.strip()
    try:
        v2 = (_plugin_root() / "VERSION").read_text(encoding="utf-8").strip()
        return v2 or None
    except OSError:
        return None


def _skill_names():
    names = set()
    sdir = _plugin_root() / "skills"
    if sdir.is_dir():
        for sub in sdir.iterdir():
            sk = sub / "SKILL.md"
            if sk.is_file():
                try:
                    txt = sk.read_text(encoding="utf-8")
                    m = re.search(r"^name:\s*['\"]?([A-Za-z0-9_.:-]+)['\"]?\s*$", txt, re.M)
                    if m:
                        names.add(m.group(1))
                except OSError:
                    pass
    if not names:
        names.add(_plugin_id())
    return names


def _skill_call_hint():
    pid = _plugin_id()
    names = sorted(_skill_names())
    short = names[0] if names else pid
    return "%s:%s" % (pid, short)


def _safe_sid(raw_sid):
    s = re.sub(r"[^A-Za-z0-9_-]", "", str(raw_sid or ""))
    return s or "unknown"


def detect_line_ending_style(raw):
    has_crlf = False
    has_lf = False
    has_lone_cr = False
    i = 0
    n = len(raw)
    while i < n:
        ch = raw[i]
        if ch == "\r":
            if i + 1 < n and raw[i + 1] == "\n":
                has_crlf = True
                i += 1
            else:
                has_lone_cr = True
        elif ch == "\n":
            has_lf = True
        i += 1
    if has_lone_cr or (has_crlf and has_lf):
        return "mixed"
    if has_crlf:
        return "crlf"
    return "lf"


def compute_edit_preview(raw, old_string, new_string, replace_all=False):
    if not isinstance(raw, str) or not isinstance(old_string, str) or not old_string:
        return None
    if not isinstance(new_string, str) or old_string == new_string:
        return None
    style = detect_line_ending_style(raw)
    view = raw.replace("\r\n", "\n") if style == "crlf" else raw
    count = view.count(old_string)
    if count == 0:
        return None
    if count > 1 and replace_all is not True:
        return None
    model_text = view.replace(old_string, new_string, -1 if replace_all is True else 1)
    if style == "crlf":
        return model_text.replace("\r\n", "\n").replace("\n", "\r\n")
    return model_text


def _read_disk_text(abs_p):
    try:
        if abs_p.is_file():
            return abs_p.read_bytes().decode("utf-8", errors="strict")
    except (OSError, UnicodeDecodeError):
        pass
    return None


def _resolve_path(raw_path, payload):
    cwd = payload.get("cwd")
    if not isinstance(cwd, str) or not cwd:
        cwd = os.getcwd()
    p = Path(raw_path)
    if not p.is_absolute():
        p = Path(cwd) / p
    return p.resolve()


def _find_plugin_root(abs_p):
    cur = Path(abs_p).resolve().parent
    for _ in range(10):
        if (cur / "kimi.plugin.json").is_file() or (cur / ".kimi-plugin" / "plugin.json").is_file():
            return cur
        if cur.parent == cur:
            break
        cur = cur.parent
    return None


def _controlled_role(abs_p, preview, disk_text):
    resolved = Path(abs_p).resolve()
    suffix = resolved.suffix.lower()
    if suffix not in (".js", ".mjs", ".cjs", ".html", ".css"):
        return None

    preview_s = preview if isinstance(preview, str) else ""
    disk_s = disk_text if isinstance(disk_text, str) else ""
    combined = disk_s + "\n" + preview_s
    has_explicit = bool(re.search(r"@(?:kpk|kpi)-ui\s+kind=|kpk-ui:kind|kpi-ui:kind", combined))
    plugin_root = _find_plugin_root(resolved)

    if plugin_root is not None:
        try:
            rel = resolved.relative_to(plugin_root)
            if "node_modules" in rel.parts or ".git" in rel.parts:
                return None
        except ValueError:
            pass

    if not has_explicit and plugin_root is None:
        return None
    if suffix == ".css" and not has_explicit:
        return None

    role = ui_contract.classify_file(resolved, preview_s, plugin_root=plugin_root, explicit=False)
    # 磁盘或预览任一方带契约标记时保持受控 loader/css 角色，禁止通过删除预览里的标记降级成 script/plain-css 逃逸闸门 2
    if has_explicit and role in ("script", "plain-css"):
        role = "loader" if suffix in (".js", ".mjs", ".cjs") else "css"
    return role


def is_controlled_target(abs_p, preview, disk_text):
    return _controlled_role(abs_p, preview, disk_text) is not None


def _read_state(session_id):
    sf = _state_dir() / (_safe_sid(session_id) + ".json")
    try:
        return json.loads(sf.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def _prune_stale_states(state_dir):
    cutoff = time.time() - STATE_TTL_SECONDS
    try:
        entries = list(state_dir.glob("*.json"))
    except OSError:
        return
    for fp in entries:
        try:
            if fp.is_file() and fp.stat().st_mtime < cutoff:
                fp.unlink()
        except OSError:
            pass


def record_session_attestation(session_id, source="check.py"):
    raw_sid = str(session_id or "").strip()
    if not raw_sid:
        raise ValueError("session_id 不能为空")
    state_dir = _state_dir()
    state_dir.mkdir(parents=True, exist_ok=True)
    try:
        os.chmod(str(state_dir), 0o700)
    except OSError:
        pass
    _prune_stale_states(state_dir)
    pid = _plugin_id()
    state_obj = {
        "skill": pid,
        "plugin": pid,
        "version": _current_version(),
        "session_id": raw_sid,
        "source": source,
        "ts": time.time(),
    }
    target = state_dir / (_safe_sid(raw_sid) + ".json")
    tmp = state_dir / (".state-%s-%d.tmp" % (_safe_sid(raw_sid), os.getpid()))
    tmp.write_text(json.dumps(state_obj, ensure_ascii=False), encoding="utf-8")
    os.replace(str(tmp), str(target))
    return target


def _gate1(session_id, target_desc):
    pid = _plugin_id()
    state = _read_state(session_id)
    ok = False
    if isinstance(state, dict):
        state_pid = state.get("plugin") or state.get("skill")
        ok = state_pid == pid
    if ok:
        return True, ""
    lines = [
        "[kpk 闸门 1] 拦截：当前会话尚未记录加载本插件规范 Skill（或状态已被 SessionEnd 清理）。",
        "请先调用 Skill(skill=\"%s\") 成功加载本插件规范（若当前 Skill 列表显示不同名称，以列表全名为准）后重试。" % _skill_call_hint(),
        "若上下文已包含本规范全文（如刚经斜杠/提及加载），可运行以下命令自证后重试：",
        "python3 \"%s\" \"%s\" --session-id \"<你的session_id>\"" % (_plugin_root() / "scripts" / "check.py", str(target_desc)),
        "插件: %s；目标: %s" % (pid, target_desc),
        "当前插件版本: %s；本会话记录状态版本: %s" % (_current_version(), (state or {}).get("version") if isinstance(state, dict) else "无"),
    ]
    try:
        srepo = _source_repo_dir()
        if srepo is not None:
            src_manifest = srepo / "kimi.plugin.json"
            if src_manifest.is_file():
                src_v = json.loads(src_manifest.read_text(encoding="utf-8")).get("version")
                installed_v = _current_version()
                if installed_v and src_v and src_v != installed_v:
                    lines.append(
                        "提示：源仓版本 (%s) 与当前运行插件版本 (%s) 不一致，正式交付前请打包并通过官方通道更新安装。" % (src_v, installed_v)
                    )
    except (OSError, ValueError):
        pass
    return False, "\n".join(lines)


def _append_audit(session_id, abs_p, action, preview, style_only=False, exempted=None):
    state_dir = _state_dir()
    state_dir.mkdir(parents=True, exist_ok=True)
    audit_path = state_dir / "audit.jsonl"
    try:
        if audit_path.is_file() and audit_path.stat().st_size > AUDIT_MAX_BYTES:
            os.replace(str(audit_path), str(state_dir / "audit.1.jsonl"))
    except OSError:
        pass
    rec = {
        "session_id": str(session_id or ""),
        "path": str(Path(abs_p).resolve()),
        "action": action,
        "preview_sha256": hashlib.sha256(preview.encode("utf-8")).hexdigest(),
        "ts": time.time(),
    }
    if style_only:
        rec["style_only"] = True
    if exempted:
        rec["exempted"] = sorted(set(exempted))
    line = (json.dumps(rec, ensure_ascii=False) + "\n").encode("utf-8")
    fd = os.open(str(audit_path), os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
    try:
        os.write(fd, line)
    finally:
        os.close(fd)


def cmd_record_skill(payload):
    if not isinstance(payload, dict):
        return 0
    ev = payload.get("hook_event_name")
    if ev is not None and ev != "PostToolUse":
        return 0
    if payload.get("tool_name") is not None and payload.get("tool_name") != "Skill":
        return 0
    ti = payload.get("tool_input")
    if not isinstance(ti, dict):
        return 0
    raw_skill = ti.get("skill") or ti.get("name")
    if not isinstance(raw_skill, str):
        return 0
    s = raw_skill.strip()

    candidates = set(_skill_names()) | {_plugin_id()}
    matched = any(s == c or s.endswith(":" + c) for c in candidates if c)
    if not matched:
        return 0

    if payload.get("error"):
        return 0
    tr = payload.get("tool_response")
    if isinstance(tr, dict) and (tr.get("is_error") or tr.get("isError") or tr.get("error")):
        return 0

    tool_output = payload.get("tool_output")
    if tool_output is not None:
        if not isinstance(tool_output, str) or not tool_output.strip():
            return 0
        if "Tool execution failed" in tool_output or tool_output.lstrip().startswith("Error:"):
            return 0
    elif not isinstance(tr, dict):
        return 0

    if not payload.get("session_id"):
        return 0
    if not _current_version():
        return 0
    record_session_attestation(payload.get("session_id"), source="skill-tool")
    return 0


def cmd_cleanup_session(payload):
    if not isinstance(payload, dict):
        return 0
    state_dir = _state_dir()
    sid = payload.get("session_id")
    if sid:
        sf = state_dir / (_safe_sid(sid) + ".json")
        try:
            if sf.is_file():
                sf.unlink()
        except OSError:
            pass
    _prune_stale_states(state_dir)
    return 0


def cmd_pretool_edit(payload):
    ti = payload.get("tool_input")
    if not isinstance(ti, dict):
        return 0
    raw_path = ti.get("path") or ti.get("file_path")
    if not isinstance(raw_path, str) or not raw_path.strip():
        return 0
    abs_p = _resolve_path(raw_path.strip(), payload)
    disk_text = _read_disk_text(abs_p)

    tool_name = payload.get("tool_name")
    is_write = tool_name == "Write" or (tool_name not in ("Write", "Edit") and "content" in ti and "old_string" not in ti)
    if is_write:
        content = ti.get("content")
        if not isinstance(content, str):
            return 0
        action = "Write"
        preview = content
    else:
        if disk_text is None:
            return 0
        preview = compute_edit_preview(disk_text, ti.get("old_string"), ti.get("new_string"), ti.get("replace_all") is True)
        if preview is None:
            return 0
        action = "Edit"

    if _is_desktop_index_html(abs_p):
        old_keys, old_n = _script_src_keys(disk_text or "")
        new_keys, new_n = _script_src_keys(preview)
        added = sum((new_keys - old_keys).values())
        if added or new_n > old_n:
            sys.stderr.write(_index_injection_msg(str(abs_p)) + "\n")
            return 2

    role = _controlled_role(abs_p, preview, disk_text)
    if role is None:
        return 0

    session_id = payload.get("session_id")
    if role != "script":
        g1_ok, g1_msg = _gate1(session_id, str(abs_p))
        if not g1_ok:
            sys.stderr.write(g1_msg + "\n")
            return 2

    if role == "loader":
        findings = ui_contract.check_text(preview, path=str(abs_p)) + ui_contract.check_js_syntax(preview, path=str(abs_p))
    elif role == "page":
        findings = ui_contract.check_html(preview, path=str(abs_p))
    elif role == "script":
        findings = ui_contract.check_js_syntax(preview, path=str(abs_p))
    else:
        findings = ui_contract.check_text(preview, path=str(abs_p))

    exempt_set = ui_contract.extract_style_exemptions(preview)
    blocking = []
    style_items = []
    exempted = []
    for f in findings:
        if f.get("level", "error") == "style":
            style_items.append(f)
        elif f["rule_id"] in exempt_set:
            exempted.append(f["rule_id"])
        else:
            blocking.append(f)

    if blocking:
        out = [
            "[kpk 闸门 2] 拦截：写入后的完整内容违反 kimi-plugin-kit 契约（共 %d 项 error，已全部列出，磁盘未改动）：" % len(blocking),
            "目标文件: %s" % abs_p,
        ]
        for i, f in enumerate(blocking, 1):
            out.append("  %d. [%s] %s" % (i, f["rule_id"], f["message"]))
            out.append("     修法: %s" % f["fix"])
        out.append("规范参考: %s" % (_plugin_root() / "references" / "visual-spec.md"))
        out.append("模板目录: %s" % (_plugin_root() / "templates"))
        sys.stderr.write("\n".join(out) + "\n")
        return 2

    _append_audit(session_id, abs_p, action, preview, style_only=bool(style_items), exempted=exempted)
    return 0


def _is_loader_target(raw_target, cwd_str):
    t = raw_target.strip().strip('"').strip("'")
    if not t:
        return False
    norm = t.replace("\\", "/")
    if re.search(r"(?:^|/)desktop/[^/]*loader[^/]*\.js$", norm):
        return True
    p = Path(t)
    if not p.is_absolute():
        p = Path(cwd_str) / p
    try:
        rp = p.resolve()
        disk_text = _read_disk_text(rp)
        if disk_text is None and rp.exists():
            return False
        return _controlled_role(rp, disk_text or "", disk_text) == "loader"
    except OSError:
        return False


def _is_index_html_target(raw_target, cwd_str):
    t = raw_target.strip().strip('"').strip("'")
    if not t:
        return False
    p = Path(t)
    if not p.is_absolute():
        p = Path(cwd_str) / p
    try:
        rp = p.resolve()
    except OSError:
        rp = p
    return _is_desktop_index_html(rp)


def _bash_overwrite_targets(command, cwd_str, target_pred=None):
    targets = []
    lex = shlex.shlex(command, posix=True, punctuation_chars=True)
    lex.whitespace_split = True
    try:
        tokens = list(lex)
    except ValueError:
        tokens = command.split()

    segments = []
    cur = []
    for tok in tokens:
        if tok and all(ch in "|;&()\n" for ch in tok):
            if cur:
                segments.append(cur)
                cur = []
        else:
            cur.append(tok)
    if cur:
        segments.append(cur)

    for seg in segments:
        for i, tok in enumerate(seg):
            if re.fullmatch(r"\d*>>?", tok) or re.fullmatch(r"\d*>[^>].*", tok):
                rest = re.sub(r"^\d*>+", "", tok)
                if rest:
                    targets.append(rest)
                elif i + 1 < len(seg):
                    targets.append(seg[i + 1])
        for i, tok in enumerate(seg):
            base = os.path.basename(tok)
            if base == "tee":
                for j in range(i + 1, len(seg)):
                    tj = seg[j]
                    if not tj.startswith("-"):
                        targets.append(tj)
            if base == "sed":
                opts = seg[i + 1:]
                has_inplace = any(
                    (t.startswith("-") and not t.startswith("--") and "i" in t[1:]) or t.startswith("--in-place")
                    for t in opts
                )
                if has_inplace:
                    files = []
                    script_seen = False
                    j = 0
                    while j < len(opts):
                        tj = opts[j]
                        if tj in ("-e", "--expression", "-f", "--file"):
                            script_seen = True
                            j += 2
                            continue
                        if (
                            tj.startswith("--expression=") or tj.startswith("--file=")
                            or (tj.startswith("-e") and len(tj) > 2)
                            or (tj.startswith("-f") and len(tj) > 2)
                        ):
                            script_seen = True
                            j += 1
                            continue
                        if tj == "-i" and j + 1 < len(opts) and opts[j + 1] == "":
                            j += 2
                            continue
                        if tj.startswith("-"):
                            j += 1
                            continue
                        if not script_seen:
                            script_seen = True
                        else:
                            files.append(tj)
                        j += 1
                    targets.extend(files)
    pred = target_pred or _is_loader_target
    return [t for t in targets if pred(t, cwd_str)]


def cmd_pretool_bash(payload):
    ti = payload.get("tool_input")
    if not isinstance(ti, dict):
        return 0
    command = ti.get("command")
    if not isinstance(command, str) or not command.strip():
        return 0
    raw_cwd = payload.get("cwd")
    cwd_str = raw_cwd if isinstance(raw_cwd, str) and raw_cwd else os.getcwd()
    if "<script" in command.lower() and _bash_overwrite_targets(command, cwd_str, _is_index_html_target):
        sys.stderr.write(_index_injection_msg("Bash direct write to desktop-dist/index.html") + "\n")
        return 2

    hits = _bash_overwrite_targets(command, cwd_str)
    if not hits:
        return 0
    session_id = payload.get("session_id")
    g1_ok, g1_msg = _gate1(session_id, hits[0])
    if not g1_ok:
        sys.stderr.write(g1_msg + "\n另：请勿用 Bash（重定向/tee/sed -i）直写受控 loader 文件，请改用 Edit/Write 工具以便执行契约校验。\n")
        return 2
    sys.stderr.write(
        "[kpk] 拦截 Bash 直写受控入口文件 (%s)：重定向/tee/sed -i 绕过完整预览契约校验。"
        "请改用 Edit/Write 工具修改，Edit/Write 会自动经过闸门 1 与闸门 2 校验。\n" % ", ".join(hits)
    )
    return 2


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if not argv:
        return 0
    handlers = {
        "record-skill": cmd_record_skill,
        "cleanup-session": cmd_cleanup_session,
        "pretool-edit": cmd_pretool_edit,
        "pretool-bash": cmd_pretool_bash,
    }
    handler = handlers.get(argv[0])
    if handler is None:
        return 0
    try:
        payload = json.loads(sys.stdin.read() or "{}")
    except Exception:
        return 0
    try:
        return int(handler(payload) or 0)
    except Exception:
        return 0


if __name__ == "__main__":
    sys.exit(main())
