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

REPO_OR_PKG_DIR = Path(__file__).resolve().parents[1]

KCM_SRC_FILES = (
    "src/panel-app.js",
    "src/panel-app/patch/loader.js",
    "src/content/widget-structure.js",
    "src/content/bookmarks.js",
    "src/content/session-tidy.js",
    "src/content.js",
)


def _is_desktop_index_html(abs_p):
    return abs_p.name == "index.html" and abs_p.parent.name == "desktop-dist"


def _script_tag_counter(text):
    return Counter(re.findall(r"<script\b[^>]*>", text, re.I))


def _index_injection_msg(target_desc):
    return (
        "[kpk] 拦截向桌面启动页 desktop-dist/index.html 手动新增 <script> 标签：" + str(target_desc) + "\n"
        "原因：硬编码往启动页塞 <script> 属于非官方托管注入，官方「设置 → 插件」开关无法管理它。"
        "加载了 kimi-plugin-kit Skill 也不允许这样绕过官方插件体系。\n"
        "正确做法：按 kimi-plugin-kit 第 0 条红线把插件做成 kimi.plugin.json 官方插件包，打包后通过桌面「设置 → 插件 → 自定义」"
        "（或交互式 TUI /plugins install）官方安装到 managed/<id>，入口使用官方 commands 斜杠命令与插件 Hook/生命周期能力。"
    )


def _state_dir():
    return Path(os.environ.get("KPK_STATE_DIR", str(Path.home() / ".kimi-code" / "kpk-guard-state")))


def _plugin_root():
    return Path(
        os.environ.get("KPK_PLUGIN_ROOT")
        or os.environ.get("KIMI_PLUGIN_ROOT")
        or str(REPO_OR_PKG_DIR)
    ).resolve()


def _source_repo_dir():
    return Path(
        os.environ.get("KPK_SOURCE_REPO_DIR", str(Path.home() / "codeing" / "kimi-plugin-kit"))
    ).expanduser()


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
    return "%s:%s" % (pid, short) if pid != short else pid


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


def _known_plugin_roots():
    return [
        (Path.home() / "codeing" / "TV project" / "kimi-plugins" / "activation-mint").resolve(),
        (Path.home() / ".kimi-code" / "plugins" / "managed" / "activation-mint").resolve(),
    ]


def _find_plugin_root(abs_p):
    known = _known_plugin_roots()
    for kp in known:
        try:
            abs_p.relative_to(kp)
            return kp, True
        except ValueError:
            continue
    cur = abs_p.parent
    for _ in range(9):
        if (cur / "kimi.plugin.json").is_file():
            return cur, False
        if cur.parent == cur:
            break
        cur = cur.parent
    return None, False


def is_controlled_target(abs_p, preview, disk_text):
    try:
        resolved = Path(abs_p).resolve()
    except OSError:
        resolved = Path(abs_p)

    excluded_roots = {
        REPO_OR_PKG_DIR.resolve(),
        _plugin_root(),
        _source_repo_dir().resolve(),
        (Path.home() / ".kimi-code" / "skills" / "kimi-plugin-ui").resolve(),
        (Path.home() / ".kimi-code" / "skills" / "kimi-plugin-kit").resolve(),
    }
    for er in excluded_roots:
        try:
            resolved.relative_to(er)
            return False
        except ValueError:
            continue

    preview_s = preview if isinstance(preview, str) else ""
    disk_s = disk_text if isinstance(disk_text, str) else ""
    combined = disk_s + "\n" + preview_s
    has_explicit = any(k in combined for k in ("@kpk-ui", "@kpi-ui", "kpk-ui:kind", "kpi-ui:kind"))

    suffix = resolved.suffix.lower()
    if suffix == ".md":
        return False
    if suffix not in (".js", ".html", ".css"):
        return False
    if suffix == ".css":
        return has_explicit
    if has_explicit:
        return True

    plugin_root, _ = _find_plugin_root(resolved)
    if plugin_root is not None:
        try:
            rel = resolved.relative_to(plugin_root)
        except ValueError:
            rel = None
        if rel is not None:
            parts = rel.parts
            if parts and parts[0] == "desktop" and suffix == ".js" and "node_modules" not in parts:
                return True
            if parts and parts[0] == "web" and resolved.name == "index.html":
                return True
        if "aside.side" in combined or ("session-info" in combined and "sit-link" in combined):
            return True

    norm = resolved.as_posix()
    if "kimi-code-monitor-gc/src/" in norm:
        for kcm_rel in KCM_SRC_FILES:
            if norm.endswith("/" + kcm_rel):
                return True
    return False


def _read_state(session_id):
    sf = _state_dir() / (_safe_sid(session_id) + ".json")
    try:
        return json.loads(sf.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def _gate1(session_id, target_desc):
    installed_v = _current_version()
    pid = _plugin_id()
    state = _read_state(session_id)
    state_pid = (state.get("plugin") or state.get("skill")) if isinstance(state, dict) else None
    ok = bool(
        installed_v and state and isinstance(state, dict)
        and state_pid == pid
        and state.get("version") == installed_v
    )
    if ok:
        return True, ""
    lines = [
        "[kpk 闸门 1] 拦截：当前会话尚未成功加载本插件规范 Skill，或加载时版本与当前插件版本不一致。",
        "请先调用 Skill(skill=\"%s\") 成功加载本插件规范，再重新执行本次写入。" % _skill_call_hint(),
        "插件: %s；目标: %s" % (pid, target_desc),
        "当前插件版本: %s；本会话记录状态版本: %s" % (installed_v, (state or {}).get("version") if isinstance(state, dict) else "无"),
    ]
    try:
        src_manifest = _source_repo_dir() / "kimi.plugin.json"
        if src_manifest.is_file():
            src_v = json.loads(src_manifest.read_text(encoding="utf-8")).get("version")
            if installed_v and src_v and src_v != installed_v:
                lines.append(
                    "检测到源仓版本 (%s) 与当前运行插件版本 (%s) 不一致，请先重新打包并通过官方「设置 → 插件」更新安装，再重新加载 Skill。"
                    % (src_v, installed_v)
                )
    except (OSError, ValueError):
        pass
    return False, "\n".join(lines)


def _append_audit(session_id, abs_p, action, preview):
    state_dir = _state_dir()
    state_dir.mkdir(parents=True, exist_ok=True)
    rec = {
        "session_id": str(session_id or ""),
        "path": str(Path(abs_p).resolve()),
        "action": action,
        "preview_sha256": hashlib.sha256(preview.encode("utf-8")).hexdigest(),
        "ts": time.time(),
    }
    line = (json.dumps(rec, ensure_ascii=False) + "\n").encode("utf-8")
    fd = os.open(str(state_dir / "audit.jsonl"), os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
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

    version = _current_version()
    if not version:
        return 0
    state_dir = _state_dir()
    state_dir.mkdir(parents=True, exist_ok=True)
    pid = _plugin_id()
    state_obj = {
        "skill": pid,
        "plugin": pid,
        "version": version,
        "session_id": str(payload.get("session_id") or ""),
        "ts": time.time(),
    }
    target = state_dir / (_safe_sid(payload.get("session_id")) + ".json")
    tmp = state_dir / (".state-%s-%d.tmp" % (_safe_sid(payload.get("session_id")), os.getpid()))
    tmp.write_text(json.dumps(state_obj, ensure_ascii=False), encoding="utf-8")
    os.replace(str(tmp), str(target))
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
        added_tags = _script_tag_counter(preview) - _script_tag_counter(disk_text or "")
        if added_tags:
            sys.stderr.write(_index_injection_msg(str(abs_p)) + "\n")
            return 2

    if not is_controlled_target(abs_p, preview, disk_text):
        return 0

    session_id = payload.get("session_id")
    g1_ok, g1_msg = _gate1(session_id, str(abs_p))
    if not g1_ok:
        sys.stderr.write(g1_msg + "\n")
        return 2

    findings = ui_contract.check_text(preview, path=str(abs_p))
    if abs_p.suffix.lower() == ".js":
        findings = findings + ui_contract.check_js_syntax(preview, path=str(abs_p))
    if findings:
        out = [
            "[kpk 闸门 2] 拦截：写入后的完整内容违反 kimi-plugin-kit 契约（共 %d 项，已全部列出，磁盘未改动）：" % len(findings),
            "目标文件: %s" % abs_p,
        ]
        for i, f in enumerate(findings, 1):
            out.append("  %d. [%s] %s" % (i, f["rule_id"], f["message"]))
            out.append("     修法: %s" % f["fix"])
        out.append("规范参考: %s" % (_plugin_root() / "references" / "visual-spec.md"))
        out.append("模板目录: %s" % (_plugin_root() / "templates"))
        sys.stderr.write("\n".join(out) + "\n")
        return 2

    _append_audit(session_id, abs_p, action, preview)
    return 0


def _is_loader_target(raw_target, cwd_str):
    t = raw_target.strip().strip('"').strip("'")
    if not t:
        return False
    norm = t.replace("\\", "/")
    if re.search(r"(?:^|/)desktop/loader[^/]*\.js$", norm):
        return True
    p = Path(t)
    if not p.is_absolute():
        p = Path(cwd_str) / p
    try:
        if p.is_file():
            head = p.open("rb").read(4096).decode("utf-8", errors="ignore")
            if "@kpk-ui" in head or "@kpi-ui" in head:
                return True
    except OSError:
        pass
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
