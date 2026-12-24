#!/usr/bin/env python3
"""kimi-plugin-kit 静态契约校验器（纯 Python 标准库，兼容 Python 3.9）。"""
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
from urllib.parse import urlparse

KINDS = ("left-entry", "right-entry", "session-info-entry", "side-widget", "full-page")

TEXT_COLORS = {"var(--color-text)", "var(--color-text-muted)", "var(--color-text-faint)", "currentColor", "inherit"}
BG_ALLOWED_VALUES = {
    "transparent", "inherit", "currentColor", "none",
    "var(--color-bg)", "var(--color-hover)", "var(--color-selected)", "var(--color-fill-1)",
    "var(--color-sidebar-bg)", "var(--color-surface-raised)", "var(--color-line)",
    "var(--sb-hover)", "var(--sb-selected)",
}

FONT_WEIGHTS = {"400", "500", "var(--weight-regular)", "var(--weight-medium)", "inherit"}
COLOR_HEX_OR_FN = re.compile(r"(?:#[0-9a-fA-F]{3,8}\b|\b(?:rgba?|hsla?|hwb|lab|lch|oklab|oklch)\()", re.I)
SVG_ALLOWED_PAINT = {"none", "currentColor"}

_CSS_NAMED_WORDS = (
    "aliceblue antiquewhite aqua aquamarine azure beige bisque black blanchedalmond blue blueviolet brown "
    "burlywood cadetblue chartreuse chocolate coral cornflowerblue cornsilk crimson cyan darkblue darkcyan "
    "darkgoldenrod darkgray darkgreen darkgrey darkkhaki darkmagenta darkolivegreen darkorange darkorchid darkred "
    "darksalmon darkseagreen darkslateblue darkslategray darkslategrey darkturquoise darkviolet deeppink deepskyblue "
    "dimgray dimgrey dodgerblue firebrick floralwhite forestgreen fuchsia gainsboro ghostwhite gold goldenrod gray "
    "green greenyellow grey honeydew hotpink indianred indigo ivory khaki lavender lavenderblush lawngreen "
    "lemonchiffon lightblue lightcoral lightcyan lightgoldenrodyellow lightgray lightgreen lightgrey lightpink "
    "lightsalmon lightseagreen lightskyblue lightslategray lightslategrey lightsteelblue lightyellow lime limegreen "
    "linen magenta maroon mediumaquamarine mediumblue mediumorchid mediumpurple mediumseagreen mediumslateblue "
    "mediumspringgreen mediumturquoise mediumvioletred midnightblue mintcream mistyrose moccasin navajowhite navy "
    "oldlace olive olivedrab orange orangered orchid palegoldenrod palegreen paleturquoise palevioletred papayawhip "
    "peachpuff peru pink plum powderblue purple rebeccapurple red rosybrown royalblue saddlebrown salmon sandybrown "
    "seagreen seashell sienna silver skyblue slateblue slategray slategrey snow springgreen steelblue tan teal "
    "thistle tomato turquoise violet wheat white whitesmoke yellow yellowgreen"
).split()
NAMED_COLOR_RE = re.compile(r"\b(?:" + "|".join(_CSS_NAMED_WORDS) + r")\b", re.I)
BORDER_NAMED_COLOR_RE = NAMED_COLOR_RE

MIX_ALLOWED_VARS = {
    "--color-text", "--color-text-muted", "--color-text-faint", "--color-bg", "--color-hover",
    "--color-selected", "--color-fill-1", "--color-sidebar-bg", "--color-surface-raised", "--color-line",
    "--sb-hover", "--sb-selected",
}


def _color_mix_ok(val):
    if not val.startswith("color-mix("):
        return False
    for vm in re.finditer(r"var\(\s*(--[\w-]+)\s*(?:,\s*([^)]*))?\)", val):
        if vm.group(1) not in MIX_ALLOWED_VARS:
            return False
        fb = vm.group(2)
        if fb and (COLOR_HEX_OR_FN.search(fb) or NAMED_COLOR_RE.search(fb)):
            return False
    rem = re.sub(r"var\([^()]*\)", " ", val)
    if COLOR_HEX_OR_FN.search(rem) or NAMED_COLOR_RE.search(rem):
        return False
    return True

TEMPLATE_HINTS = {
    "left-entry": "templates/left-entry/loader.js",
    "right-entry": "templates/right-entry/loader.js",
    "session-info-entry": "templates/session-info-entry/loader.js",
    "side-widget": "templates/side-widget/loader.js",
    "full-page": "templates/full-page/loader.js 与 templates/full-page/web/index.html",
}


def find_node():
    env_node = os.environ.get("KPK_NODE_BIN")
    if env_node and Path(env_node).is_file():
        return env_node
    which = shutil.which("node")
    if which:
        return which
    for candidate in (Path.home() / "codeing" / "node" / "bin" / "node", Path.home() / ".local" / "bin" / "node"):
        if candidate.is_file():
            return str(candidate)
    return None


def _find_js_runtime():
    node = find_node()
    if node:
        return node, {}
    if os.environ.get("KPK_NO_ELECTRON_FALLBACK") == "1":
        return None, {}
    candidates = []
    custom = os.environ.get("KPK_ELECTRON_BIN")
    if custom:
        candidates.append(Path(custom))
    candidates.extend([
        Path("/Applications/Kimi Code.app/Contents/MacOS/Kimi Code"),
        Path.home() / "Applications" / "Kimi Code.app" / "Contents" / "MacOS" / "Kimi Code",
    ])
    for c in candidates:
        try:
            if c.is_file():
                return str(c), {"ELECTRON_RUN_AS_NODE": "1"}
        except OSError:
            continue
    return None, {}


_JS_SYNTAX_CACHE = {}


def _run_node_check_stdin(rt, env_extra, text, module_mode):
    args = [rt]
    if module_mode:
        args.append("--input-type=module")
    args.extend(["--check", "-"])
    env = os.environ.copy()
    env.update(env_extra)
    r = subprocess.run(args, input=text.encode("utf-8"), capture_output=True, timeout=10, env=env)
    if r.returncode == 0:
        return True, ""
    err = (r.stderr or b"").decode("utf-8", errors="replace")
    err = err.replace("[stdin]", Path("input.js").name).strip()
    lines = [ln for ln in err.splitlines() if ln.strip() and not ln.strip().startswith(("at ", "Node.js ", "import "))]
    msg = " ".join(" ".join(lines).split())
    if len(msg) > 500:
        msg = msg[:500] + "..."
    return False, msg or ("exit code %d" % r.returncode)


def check_js_syntax(text, path=None):
    if os.environ.get("KPK_ALLOW_NO_NODE") == "1":
        rt_probe, _ = _find_js_runtime()
        if not rt_probe:
            return []
    rt, env_extra = _find_js_runtime()
    if not rt:
        return [_finding(
            "KPK-JS-RUNTIME",
            "未找到可用的 Node 或客户端 Electron 运行时，无法执行 JS 语法检查（禁止静默跳过冒充通过）",
            "安装/配置 node 到 PATH，或用 KPK_NODE_BIN 指定 node 路径；仅在不需 JS 检查的特殊环境可显式设 KPK_ALLOW_NO_NODE=1 跳过。",
            level="error",
        )]
    sfx = Path(path or "").suffix.lower()
    cache_key = (hashlib.sha256(text.encode("utf-8")).hexdigest(), sfx, rt)
    if cache_key in _JS_SYNTAX_CACHE:
        return list(_JS_SYNTAX_CACHE[cache_key])
    try:
        if sfx == ".cjs":
            ok, msg = _run_node_check_stdin(rt, env_extra, text, False)
        elif sfx == ".mjs":
            ok, msg = _run_node_check_stdin(rt, env_extra, text, True)
        else:
            ok, msg = _run_node_check_stdin(rt, env_extra, text, False)
            if not ok:
                ok2, msg2 = _run_node_check_stdin(rt, env_extra, text, True)
                if ok2:
                    ok = True
        out = [] if ok else [_finding(
            "KPK-JS-SYNTAX",
            "JavaScript 语法检查未通过（node --check stdin）: %s" % msg,
            "修复未闭合的括号/引号/模板字符串或语法错误后，重新运行 scripts/check.py 复检。",
            level="error",
        )]
    except Exception as exc:
        out = [_finding(
            "KPK-JS-SYNTAX",
            "执行 JS 语法检查异常: %s" % exc,
            "确认本机 Node 或客户端运行时可用（或用 KPK_NODE_BIN 指定 node 路径）后重试。",
            level="error",
        )]
    if len(_JS_SYNTAX_CACHE) > 512:
        _JS_SYNTAX_CACHE.clear()
    _JS_SYNTAX_CACHE[cache_key] = out
    return list(out)


def extract_style_exemptions(text):
    if not isinstance(text, str):
        return set()
    return set(re.findall(r"@kpk-style-exempt\s*:\s*(KPK-[A-Z0-9]+(?:-[A-Z0-9]+)*)", text))


def classify_file(path, text, plugin_root=None, explicit=False):
    """文件角色：manifest | loader | page | script | css。"""
    p = Path(str(path))
    name = p.name
    suffix = p.suffix.lower()
    if name == "kimi.plugin.json" or (name == "plugin.json" and p.parent.name == ".kimi-plugin"):
        return "manifest"
    if suffix == ".css":
        if explicit or detect_kind(text if isinstance(text, str) else "", "css")[1]:
            return "css"
        return "plain-css"
    if suffix == ".html":
        return "page"
    text_s = text if isinstance(text, str) else ""
    if suffix in (".js", ".mjs", ".cjs"):
        if detect_kind(text_s, "js")[1]:
            return "loader"
        if suffix in (".js", ".mjs"):
            parts = p.parts
            rel_parts = parts
            if plugin_root is not None:
                try:
                    rel_parts = p.resolve().relative_to(Path(plugin_root).resolve()).parts
                except (ValueError, OSError):
                    rel_parts = parts
            if "node_modules" not in rel_parts and ".git" not in rel_parts:
                if rel_parts and rel_parts[0] == "desktop":
                    return "loader"
                stem = p.stem.lower()
                if "loader" in stem or "loader" in [x.lower() for x in rel_parts[:-1]]:
                    return "loader"
                if stem in ("left-entry", "right-entry", "session-info-entry", "side-widget", "full-page"):
                    return "loader"
        if explicit and suffix == ".js":
            return "loader"
        return "script"
    return "script"


def check_html(text, path=None):
    """HTML 页面检查：有 full-page kind 标记按 full-page 契约；普通 Web 页查 viewport/title 与通用 CSS。"""
    kind, has_marker = detect_kind(text, "html")
    if has_marker and kind == "full-page":
        return check_text(text, path=path, file_type="html")
    findings = []
    rules = _parse_css_rules(_extract_css_chunks(text, "html"))
    _check_svg(text, kind if kind in KINDS else None, findings)
    _check_generic_decls(rules, kind if kind in KINDS else None, findings)
    metas = [_parse_attrs(m.group(0)) for m in re.finditer(r"<meta\b[^>]*>", text, re.I)]
    title_m = re.search(r"<title>(.*?)</title\s*>", text, re.S | re.I)
    title_txt = re.sub(r"\s+", " ", title_m.group(1)).strip() if title_m else ""
    issues = []
    if not any(m.get("name", "").lower() == "viewport" and m.get("content", "").strip() for m in metas):
        issues.append('缺少非空 content 的 <meta name="viewport">')
    if not title_txt:
        issues.append("<title> 必须非空")
    if issues:
        findings.append(_finding("KPK-PAGE-HTML", "Web 页面 HTML 基础信息不完整: " + "; ".join(issues), "补齐 viewport meta 与非空 <title>。", level="error"))
    return findings


def _finding(rule_id, message, fix, kind=None, level="error"):
    hint = TEMPLATE_HINTS.get(kind or "", "templates/")
    return {
        "rule_id": rule_id,
        "level": level,
        "message": message,
        "fix": "%s（参考模板：%s）" % (fix, hint),
    }


def _parse_attrs(tag_text):
    attrs = {}
    for m in re.finditer(r"([a-zA-Z_:][-a-zA-Z0-9_:.]*)\s*=\s*(?:\"([^\"]*)\"|'([^']*)'|([^\s>]+))", tag_text):
        key = m.group(1).lower()
        val = m.group(2) if m.group(2) is not None else (m.group(3) if m.group(3) is not None else m.group(4))
        attrs[key] = val
    return attrs


def _extract_css_chunks(text, file_type):
    if file_type == "css":
        return re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    chunks = []
    for m in re.finditer(r"<style\b[^>]*>(.*?)</style\s*>", text, re.S | re.I):
        chunks.append(m.group(1))
    for m in re.finditer(r"\bstyle\s*=\s*(?:\"([^\"]*)\"|'([^']*)')", text):
        body = m.group(1) if m.group(1) is not None else m.group(2)
        chunks.append(".kpi-inline-probe { %s }" % body)
    if file_type in ("js", None):
        for m in re.finditer(r"`([^`]*)`", text, re.S):
            body = m.group(1)
            if "<style" in body:
                continue
            if "{" in body and ":" in body and "function " not in body and "=>" not in body:
                chunks.append(body)
    css = "\n".join(chunks)
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    return css


def _parse_css_rules(css):
    rules = []

    def walk(segment, context_selector):
        i = 0
        last = 0
        n = len(segment)
        while i < n:
            ch = segment[i]
            if ch == "{":
                header = segment[last:i].strip()
                depth = 1
                j = i + 1
                while j < n and depth > 0:
                    if segment[j] == "{":
                        depth += 1
                    elif segment[j] == "}":
                        depth -= 1
                    j += 1
                body = segment[i + 1:j - 1] if depth == 0 else segment[i + 1:]
                sel_full = (context_selector + " " + header).strip() if context_selector else header
                if "{" in body:
                    walk(body, sel_full)
                else:
                    for part in header.split(","):
                        p = part.strip()
                        if p:
                            full_sel = (context_selector + " " + p).strip() if context_selector else p
                            rules.append((full_sel, _parse_decls(body)))
                i = j
                last = i
            elif ch == "}":
                i += 1
                last = i
            else:
                i += 1

    walk(css, "")
    return rules


def _parse_decls(body):
    decls = []
    for m in re.finditer(r"(?:^|;)\s*(--[a-zA-Z0-9_-]+|[a-zA-Z][a-zA-Z0-9-]*)\s*:\s*([^;]*)", body):
        prop = m.group(1)
        val = " ".join(m.group(2).strip().split())
        decls.append((prop, val))
    return decls


def _values_for(rules, selector_pred, prop):
    vals = []
    for sel, decls in rules:
        if selector_pred(sel):
            for p, v in decls:
                if p.lower() == prop.lower():
                    vals.append(v)
    return vals


def _has_decl(rules, selector_pred, prop, allowed=None, contains=None):
    vals = _values_for(rules, selector_pred, prop)
    for v in vals:
        if allowed is not None and v in allowed:
            return True
        if contains is not None and contains in v:
            return True
    return False


def _single_class_pred(suffix):
    pat = re.compile(r"^\.[\w-]*" + re.escape(suffix) + r"$")
    return lambda sel: bool(pat.match(sel.strip()))


def _pseudo_pred(base_suffix, pseudo_text):
    base_pat = re.compile(r"\.[\w-]*" + re.escape(base_suffix))
    return lambda sel: base_pat.search(sel) is not None and pseudo_text in sel


def _contains_pred(sub):
    return lambda sel: sub in sel


def _check_generic_decls(rules, kind, findings):
    seen_keys = set()

    def add_once(rule_id, key, message, fix):
        ident = (rule_id, key)
        if ident in seen_keys:
            return
        seen_keys.add(ident)
        findings.append(_finding(rule_id, message, fix, kind))

    font_size_var = re.compile(r"^var\(\s*--text-(xs|sm|base)(?:\s*,\s*(\d+(?:\.\d+)?)px)?\s*\)$")
    fallback_map = {"xs": 12.0, "sm": 13.0, "base": 14.0}

    for sel, decls in rules:
        for prop, val in decls:
            pl = prop.lower()
            if pl.startswith("--"):
                continue
            key = (sel, pl, val)
            if pl == "font-size":
                ok = val == "inherit"
                m = font_size_var.match(val)
                if m:
                    ok = True
                    if m.group(2) is not None and float(m.group(2)) != fallback_map[m.group(1)]:
                        ok = False
                if not ok:
                    add_once(
                        "KPK-FONT-SIZE", key,
                        "规则 %s 的 font-size 使用了非官方档位值 %r（禁 10/11/15/18px 等脱轨字号）" % (sel.strip(), val),
                        "改为官方变量：12px 用 var(--text-xs)、13px 用 var(--text-sm)、14px 用 var(--text-base)（或带对应 px 回退的 var(--text-xs, 12px)）。",
                    )
            elif pl == "font-weight":
                if val not in FONT_WEIGHTS:
                    add_once(
                        "KPK-FONT-WEIGHT", key,
                        "规则 %s 的 font-weight 值 %r 不在官方字重白名单内" % (sel.strip(), val),
                        "改用 var(--weight-regular)（400）或 var(--weight-medium)（500）。",
                    )
            elif pl == "font-family":
                if "," in val or '"' in val or "'" in val or any(k in val for k in ("Arial", "sans-serif", "PingFang", "Helvetica", "Microsoft YaHei")):
                    add_once(
                        "KPK-FONT-FAMILY", key,
                        "规则 %s 硬编码了字体栈 font-family: %s" % (sel.strip(), val),
                        "面板与按钮统一写 font-family: var(--font-ui)。",
                    )
            elif pl in ("color", "background", "background-color", "border-color", "outline-color",
                        "border", "border-top", "border-bottom", "border-left", "border-right"):
                bad_hex = bool(COLOR_HEX_OR_FN.search(val))
                bad_text = pl == "color" and val not in TEXT_COLORS
                bg_ok = (val in BG_ALLOWED_VALUES) or _color_mix_ok(val)
                bad_bg = pl in ("background", "background-color") and not bg_ok
                border_named = pl in (
                    "border", "border-top", "border-bottom", "border-left", "border-right", "border-color"
                ) and bool(BORDER_NAMED_COLOR_RE.search(val) or "var(--color-accent" in val)
                if bad_hex or bad_text or bad_bg or border_named:
                    add_once(
                        "KPK-COLOR-TOKEN", key,
                        "规则 %s 的 %s: %s 使用了硬编码颜色、非灰阶文字色或白名单外的彩色背景/边框色" % (sel.strip(), pl, val),
                        "文字/图标色用 var(--color-text)、var(--color-text-muted)、var(--color-text-faint) 或 currentColor/inherit；背景只用 transparent、var(--color-bg)、var(--color-hover)、var(--color-selected)、var(--color-fill-1)、var(--color-sidebar-bg)、var(--color-surface-raised)、var(--color-line) 或 var(--sb-hover)/var(--sb-selected)；边框用 var(--color-line)（桥接 CSS 中 --* 定义不受限）。",
                    )
            elif pl in ("stroke", "fill"):
                if val not in SVG_ALLOWED_PAINT and not val.startswith("var(--color-text"):
                    add_once(
                        "KPK-SVG-COLOR", key,
                        "CSS 规则 %s 的 %s 使用了非单色值 %s" % (sel.strip(), pl, val),
                        "图标描边/填充只允许 stroke=\"currentColor\"、fill=\"none\"（或 currentColor），颜色由外层 CSS color 灰阶变量控制。",
                    )


def _check_svg(text, kind, findings):
    blocks = re.findall(r"<svg\b[^>]*>.*?</svg\s*>", text, re.S | re.I)
    if not blocks:
        return
    stroke_widths = []
    for block in blocks:
        m = re.match(r"<svg\b[^>]*>", block, re.S | re.I)
        if not m:
            continue
        root_tag = m.group(0)
        attrs = _parse_attrs(root_tag)
        for dim in ("width", "height"):
            dv = attrs.get(dim, "")
            dynamic_dim = any(tok in dv for tok in ("+", "${", "'", '"'))
            if not dynamic_dim and dv not in ("16", "14", "16px", "14px", "var(--p-ic-md)", "var(--p-ic-sm)"):
                findings.append(_finding(
                    "KPK-SVG-ICON",
                    "SVG 根标签 %s 属性=%r 不在 14/16px（或 --p-ic-md/--p-ic-sm）规范内" % (dim, dv),
                    "将图标根 <svg> 的 width 与 height 设为 16（或紧凑场景 14），CSS 尺寸可用 var(--p-ic-md)/var(--p-ic-sm)。",
                    kind,
                ))
                break
        if attrs.get("fill") != "none":
            findings.append(_finding(
                "KPK-SVG-ICON",
                "SVG 根标签必须设置 fill=\"none\" 保持线性图标（当前 %r）" % attrs.get("fill"),
                "在 <svg> 根标签补上 fill=\"none\"。",
                kind,
            ))
        if attrs.get("stroke") != "currentColor":
            findings.append(_finding(
                "KPK-SVG-ICON",
                "SVG 根标签未统一使用 stroke=\"currentColor\"（当前 %r）" % attrs.get("stroke"),
                "在 <svg> 根标签设置 stroke=\"currentColor\"，不在单个图标上写死颜色。",
                kind,
            ))
        if attrs.get("stroke-linecap") != "round" or attrs.get("stroke-linejoin") != "round":
            findings.append(_finding(
                "KPK-SVG-ICON",
                "SVG 图标线帽/转角未使用 round（stroke-linecap=%r, stroke-linejoin=%r）" % (
                    attrs.get("stroke-linecap"), attrs.get("stroke-linejoin")),
                "在 <svg> 根标签加 stroke-linecap=\"round\" stroke-linejoin=\"round\"。",
                kind,
            ))
        sw = attrs.get("stroke-width")
        if sw is not None:
            stroke_widths.append(sw)
        if sw != "1.5":
            findings.append(_finding(
                "KPK-SVG-ICON",
                "SVG 图标 stroke-width 须统一为 1.5（当前 %r）" % sw,
                "在 <svg> 根标签统一设置 stroke-width=\"1.5\"。",
                kind,
            ))

        for tag_m in re.finditer(r"<[a-zA-Z][^>]*>", block):
            tattrs = _parse_attrs(tag_m.group(0))
            for paint in ("stroke", "fill"):
                if paint in tattrs:
                    pv = tattrs[paint]
                    if pv not in SVG_ALLOWED_PAINT and not pv.startswith("var(--color-text"):
                        findings.append(_finding(
                            "KPK-SVG-COLOR",
                            "SVG 内出现非单色 %s=\"%s\"（彩色图标违规）" % (paint, pv),
                            "改为 stroke=\"currentColor\"、fill=\"none\"（或 fill=\"currentColor\"），禁止 #hex/rgb/颜色关键字等彩色值。",
                            kind,
                        ))
    if stroke_widths and len(set(stroke_widths)) > 1:
        findings.append(_finding(
            "KPK-SVG-ICON",
            "文件内 SVG 的 stroke-width 不一致: %s" % sorted(set(stroke_widths)),
            "所有图标 stroke-width 统一使用 1.5。",
            kind,
        ))


def _check_left_entry(text, rules, kind, findings):
    btns = [m.group(0) for m in re.finditer(r"<button\b[^>]*>", text, re.I)]
    entry_btns = []
    for b in btns:
        a = _parse_attrs(b)
        if "side-entry" in a.get("class", ""):
            entry_btns.append(a)
    spans = re.findall(r"<span\b([^>]*)>(.*?)</span\s*>", text, re.S | re.I)
    label_texts = []
    for attrs_raw, inner in spans:
        cls = _parse_attrs("<span " + attrs_raw + ">").get("class", "")
        if "label" in cls and "${" not in inner:
            label_texts.append(inner.strip())

    struct_ok = True
    if "aside.side" not in text or ("button.search" not in text and ".side-footer" not in text):
        struct_ok = False
    if not entry_btns or not any(a.get("type") == "button" for a in entry_btns):
        struct_ok = False
    if "<svg" not in text or not label_texts:
        struct_ok = False
    for lt in label_texts:
        if not lt:
            struct_ok = False
    if not struct_ok:
        findings.append(_finding(
            "KPK-LEFT-STRUCT",
            "left-entry 挂载锚点或按钮结构不合规（需挂 aside.side 内、button.search 后或 .side-footer 前固定锚点；<button type=\"button\"> + 线性 SVG + 非空 label span）",
            "使用 button.search 之后或 .side-footer 之前的挂载位置，按钮 class 形如 <ns>-side-entry 配 type=\"button\"，文字 span 非空。",
            kind,
        ))
    long_labels = [lt for lt in label_texts if re.fullmatch(r"[一-鿿]+", lt) and not (2 <= len(lt) <= 6)]
    if long_labels:
        findings.append(_finding(
            "KPK-STYLE-LABEL",
            "left-entry 中文 label 建议 2–6 字（当前 %d 字：%s），避免侧栏过宽或省略过短" % (len(long_labels[0]), long_labels[0]),
            "非业务强约束时精简为 2–6 个汉字；若为固定业务名称可保留或用精确豁免注释说明。",
            kind,
            level="style",
        ))

    base_pred = _single_class_pred("side-entry")
    checks = [
        ("display", {"flex"}), ("align-items", {"center"}), ("gap", {"var(--sb-gap)", "var(--space-2)"}),
        ("width", {"100%"}), ("min-width", {"0"}),
        ("padding", {"8px calc(var(--sb-pad-x) - var(--sb-inset))"}),
        ("border", {"none"}), ("border-radius", {"var(--radius-sm)"}), ("background", {"transparent"}),
        ("color", {"var(--color-text)"}), ("font-family", {"var(--font-ui)"}),
        ("font-size", {"var(--text-sm)"}), ("font-weight", {"var(--weight-medium)", "500"}),
        ("line-height", {"var(--leading-tight)", "1.25"}), ("cursor", {"pointer"}),
    ]
    missing = [p for p, allowed in checks if not _has_decl(rules, base_pred, p, allowed=allowed)]
    if missing:
        findings.append(_finding(
            "KPK-LEFT-STYLE",
            "left-entry 按钮基础样式未精确对齐官方 .btn-new-chat，缺失或不符属性: %s" % ", ".join(missing),
            "在基础按钮规则中按 visual-spec 设置 gap:var(--sb-gap)、padding:8px calc(var(--sb-pad-x) - var(--sb-inset))、border-radius:var(--radius-sm)、font-size:var(--text-sm)、font-weight:var(--weight-medium)、color:var(--color-text) 等官方变量。",
            kind,
        ))

    label_pred = _contains_pred("side-label")
    if not (_has_decl(rules, label_pred, "overflow", allowed={"hidden"})
            and _has_decl(rules, label_pred, "text-overflow", allowed={"ellipsis"})
            and _has_decl(rules, label_pred, "white-space", allowed={"nowrap"})):
        findings.append(_finding(
            "KPK-LEFT-STYLE",
            "left-entry 文字 span 缺少省略号截断（overflow:hidden / text-overflow:ellipsis / white-space:nowrap）",
            "给入口文字 span 规则补齐 overflow:hidden; min-width:0; text-overflow:ellipsis; white-space:nowrap。",
            kind,
        ))

    hover_pred = _pseudo_pred("side-entry", ":hover")
    focus_pred = _pseudo_pred("side-entry", ":focus-visible")
    state_bad = []
    if not _has_decl(rules, hover_pred, "background", allowed={"var(--sb-hover)", "var(--color-hover)"}):
        state_bad.append("hover 背景须为 var(--sb-hover) 或 var(--color-hover)")
    if not (_has_decl(rules, focus_pred, "box-shadow", allowed={"var(--p-focus-ring)"})
            and _has_decl(rules, focus_pred, "outline", allowed={"none"})):
        state_bad.append("focus-visible 须 outline:none 且 box-shadow:var(--p-focus-ring)")
    if state_bad:
        findings.append(_finding("KPK-LEFT-STATE", "; ".join(state_bad), "补齐官方灰阶 hover 背景与 --p-focus-ring 焦点环规则，不用彩色 hover。", kind))


def _check_right_entry(text, rules, kind, findings):
    btns = []
    for m in re.finditer(r"<button\b[^>]*>", text, re.I):
        a = _parse_attrs(m.group(0))
        if "right-entry" in a.get("class", ""):
            btns.append(a)
    list_pred = _contains_pred("right-list")
    list_ok = _has_decl(rules, list_pred, "display", allowed={"flex"}) and \
        _has_decl(rules, list_pred, "flex-direction", allowed={"column"})
    if not btns or not any(a.get("type") == "button" for a in btns) or "<svg" not in text or not list_ok:
        findings.append(_finding(
            "KPK-RIGHT-STRUCT",
            "right-entry 结构不合规：需纵向 flex 列表容器 + 带 type=\"button\" 的入口行按钮 + SVG 图标 + 文字 span",
            "参照 templates/right-entry/loader.js 的列表容器与行结构，图标 14px（或 16px）单色线性。",
            kind,
        ))

    base_pred = _single_class_pred("right-entry")
    checks = [
        ("height", {"32px"}), ("width", {"100%"}), ("min-width", {"0"}), ("display", {"flex"}),
        ("align-items", {"center"}), ("gap", {"var(--space-1)"}), ("font-family", {"var(--font-ui)"}),
        ("font-size", {"var(--text-base)"}), ("line-height", {"20px"}),
        ("border-radius", {"var(--radius-md)", "var(--radius-button)"}),
        ("background", {"transparent", "var(--color-fill-1)"}),
        ("color", {"var(--color-text-muted)", "var(--color-text)"}),
    ]
    missing = [p for p, allowed in checks if not _has_decl(rules, base_pred, p, allowed=allowed)]
    if missing:
        findings.append(_finding(
            "KPK-RIGHT-STYLE",
            "right-entry 行按钮样式未对齐官方 .ui-button--md，不符属性: %s" % ", ".join(missing),
            "设置 height:32px、gap:var(--space-1)、font-size:var(--text-base)、line-height:20px、圆角 var(--radius-md)、文字 var(--color-text-muted)、背景 transparent。",
            kind,
        ))

    state_bad = []
    if not _has_decl(rules, _pseudo_pred("right-entry", ":hover"), "background", allowed={"var(--color-hover)"}):
        state_bad.append(":hover 背景须为 var(--color-hover)")
    if not (_has_decl(rules, _pseudo_pred("right-entry", ":focus-visible"), "box-shadow", allowed={"var(--p-focus-ring)"})
            and _has_decl(rules, _pseudo_pred("right-entry", ":focus-visible"), "outline", allowed={"none"})):
        state_bad.append(":focus-visible 缺少 var(--p-focus-ring)")
    if not _has_decl(rules, _pseudo_pred("right-entry", ":disabled"), "color", allowed={"var(--color-text-faint)"}):
        state_bad.append(":disabled 文字色须为 var(--color-text-faint)")
    if state_bad:
        findings.append(_finding("KPK-RIGHT-STATE", "; ".join(state_bad), "按官方 .ui-button 补齐 hover / focus-visible / disabled 灰阶状态规则。", kind))


def _check_sit(text, rules, kind, findings):
    links = []
    for m in re.finditer(r"<button\b[^>]*>", text, re.I):
        a = _parse_attrs(m.group(0))
        if "sit-link" in a.get("class", "") and a.get("type") == "button":
            links.append(a)
    has_section = "<section" in text or bool(_values_for(rules, _contains_pred("sit-section"), "padding"))
    has_label = "sit-label" in text
    if not links or not has_section or not has_label or "<svg" not in text:
        findings.append(_finding(
            "KPK-SIT-STRUCT",
            "session-info-entry 需为「分组 section + 分组标题（sit-label）+ 多行 <button type=\"button\" 入口（sit-link）>」结构并含图标",
            "参照 templates/session-info-entry/loader.js 的 section / 标题 / 行按钮结构。",
            kind,
        ))

    bad = []
    sec_pred = _single_class_pred("sit-section")
    if not _has_decl(rules, sec_pred, "padding", allowed={"var(--space-3) var(--space-4) var(--space-4)"}):
        bad.append("分组 section padding 应为 var(--space-3) var(--space-4) var(--space-4)")
    div_pred = lambda s: "sit-section" in s and (":before" in s or "::before" in s or ":after" in s or "::after" in s)
    if not (_has_decl(rules, div_pred, "height", allowed={"var(--p-hairline)"})
            and _has_decl(rules, div_pred, "background", allowed={"var(--color-line)"})):
        bad.append("相邻分组分隔线应为 height:var(--p-hairline)、background:var(--color-line)（左右留 var(--space-4)）")

    label_pred = _contains_pred("sit-label")
    for prop, allowed in (("min-height", {"32px"}), ("font-size", {"var(--text-xs)"}),
                          ("font-weight", {"var(--weight-regular)", "400"}), ("color", {"var(--color-text)"}),
                          ("gap", {"var(--space-2)"})):
        if not _has_decl(rules, label_pred, prop, allowed=allowed):
            bad.append("分组标题 sit-label 的 %s 不符官方值" % prop)

    link_pred = _single_class_pred("sit-link")
    link_checks = [
        ("min-height", {"28px"}), ("display", {"flex"}), ("gap", {"var(--space-2)"}),
        ("padding", {"0 var(--space-2)"}), ("border-radius", {"var(--radius-md)"}),
        ("background", {"transparent"}), ("color", {"var(--color-text-muted)"}),
        ("font-size", {"var(--text-xs)"}),
    ]
    for prop, allowed in link_checks:
        if not _has_decl(rules, link_pred, prop, allowed=allowed):
            bad.append("入口行 sit-link 的 %s 不符官方 .sit-link 值" % prop)
    if not _has_decl(rules, link_pred, "margin", contains="calc(-1 * var(--space-2))"):
        bad.append("入口行 margin 未使用 calc(-1 * var(--space-2)) 负外边距对齐 16px 网格")
    if not _has_decl(rules, link_pred, "width", contains="calc(100% + var(--space-4))"):
        bad.append("入口行 width 未使用 calc(100% + var(--space-4)) 补偿负外边距")

    icon_pred = lambda s: "sit-link" in s and ("svg" in s or "icon" in s) and ":" not in s
    if not _has_decl(rules, icon_pred, "color", allowed={"var(--color-text-faint)"}):
        bad.append("会话详情入口图标颜色必须为 var(--color-text-faint)（官方 .sit-link 图标浅灰规则）")

    text_pred = _contains_pred("sit-text")
    if not (_has_decl(rules, text_pred, "overflow", allowed={"hidden"})
            and _has_decl(rules, text_pred, "text-overflow", allowed={"ellipsis"})):
        bad.append("入口文字 span 缺少省略号截断规则")

    if bad:
        findings.append(_finding("KPK-SIT-STYLE", "; ".join(bad), "按 visual-spec 的 session-info-entry 数值表修正（对齐官方 .sit-section/.sit-label/.sit-link）。", kind))

    state_bad = []
    if not _has_decl(rules, _pseudo_pred("sit-link", ":hover"), "background", allowed={"var(--color-hover)"}):
        state_bad.append(":hover 只应改变背景为 var(--color-hover)")
    if not _has_decl(rules, _pseudo_pred("sit-link", ":focus-visible"), "box-shadow", allowed={"var(--p-focus-ring)"}):
        state_bad.append(":focus-visible 缺少 box-shadow:var(--p-focus-ring)")
    if not _has_decl(rules, _pseudo_pred("sit-link", ":disabled"), "color", allowed={"var(--color-text-faint)"}):
        state_bad.append(":disabled 颜色应为 var(--color-text-faint)")
    if state_bad:
        findings.append(_finding("KPK-SIT-STATE", "; ".join(state_bad), "按官方 .sit-link 状态规则补齐 hover/focus-visible/disabled（不改彩色文字）。", kind))


def _check_widget(text, rules, kind, findings):
    root_pred = _single_class_pred("side-widget")
    if not _has_decl(rules, root_pred, "font-family", allowed={"var(--font-ui)"}):
        findings.append(_finding(
            "KPK-WIDGET-ROOT",
            "side-widget 根容器必须显式声明 font-family: var(--font-ui)（并与左侧栏 .side-footer 前挂载锚点配合）",
            "给面板根类（形如 .xxx-side-widget）设置 font-family: var(--font-ui)，挂载在 aside.side 的 .col 下 .side-footer 之前。",
            kind,
        ))
    if "aside.side" not in text or "side-footer" not in text:
        findings.append(_finding(
            "KPK-WIDGET-ROOT",
            "side-widget 挂载代码未明确锚定 aside.side 内的 .side-footer 位置",
            "挂载根节点放在 aside.side 内 .col 的 .side-footer 之前，保留幂等守卫。",
            kind,
        ))

    for sel, decls in rules:
        if "side-widget" not in sel:
            continue
        for p, v in decls:
            if p.lower() == "border-radius" and v not in ("var(--radius-xs)", "var(--radius-sm)", "var(--radius-md)", "0"):
                findings.append(_finding(
                    "KPK-WIDGET-ROOT",
                    "side-widget 面板内 border-radius 应使用 --radius-xs/sm/md 官方变量（当前 %s）" % v,
                    "圆角改用 var(--radius-xs)（4px）、var(--radius-sm)（6px）或 var(--radius-md)（8px）。",
                    kind,
                ))

    btns = [m.group(0) for m in re.finditer(r"<button\b[^>]*>", text, re.I)]
    non_typed = [b for b in btns if _parse_attrs(b).get("type") != "button"]
    if non_typed or not btns:
        findings.append(_finding(
            "KPK-WIDGET-CHILD",
            "side-widget 内存在缺少 type=\"button\" 的 <button>（或未使用语义化 button 子项）",
            "所有面板内可点击子项（徽标、标题触发器、图标按钮）使用 <button type=\"button\"> 并补齐 hover/focus 样式。",
            kind,
        ))

    hover_ok = any(pseudo in s and _has_decl(rules, lambda x, ss=s: x == ss, "background", allowed={"var(--color-hover)", "var(--sb-hover)", "var(--color-fill-1)"}) for s, _ in rules for pseudo in (":hover",))
    focus_ok = any(":focus-visible" in s for s, _ in rules) and any(
        _has_decl(rules, lambda x, ss=s: x == ss, "box-shadow", allowed={"var(--p-focus-ring)"}) for s, _ in rules if ":focus-visible" in s
    )
    if not (hover_ok and focus_ok):
        findings.append(_finding(
            "KPK-WIDGET-STATE",
            "side-widget 交互子项缺少官方灰阶 hover（var(--color-hover)）或 focus-visible（var(--p-focus-ring)）规则",
            "为徽标按钮、行按钮等交互子项补齐 :hover { background: var(--color-hover) } 与 :focus-visible { outline:none; box-shadow: var(--p-focus-ring) }。",
            kind,
        ))


def _check_full_page(text, rules, file_type, kind, findings):
    if file_type == "html":
        metas = [_parse_attrs(m.group(0)) for m in re.finditer(r"<meta\b[^>]*>", text, re.I)]
        title_m = re.search(r"<title>(.*?)</title\s*>", text, re.S | re.I)
        title_txt = re.sub(r"\s+", " ", title_m.group(1)).strip() if title_m else ""
        meta_issues = []
        if not any(m.get("name", "").lower() == "viewport" and m.get("content", "").strip() for m in metas):
            meta_issues.append('缺少非空 content 的 <meta name="viewport">')
        if not title_txt:
            meta_issues.append("<title> 必须非空且与入口名称一致")
        if not any(m.get("name", "").lower() in ("kpk-ui:kind", "kpi-ui:kind") and m.get("content") == "full-page" for m in metas):
            meta_issues.append('<meta name="kpk-ui:kind" content="full-page"> 不正确')
        if meta_issues:
            findings.append(_finding("KPK-PAGE-HTML", "full-page HTML 基础 meta 不合规: " + "; ".join(meta_issues),
                                     "补齐 viewport、非空 <title> 与 <meta name=\"kpk-ui:kind\" content=\"full-page\">。", kind, level="error"))

        style_issues = []
        if not any(m.get("name", "").lower() == "color-scheme" and m.get("content", "").strip() == "light dark" for m in metas):
            style_issues.append('建议 <meta name="color-scheme" content="light dark">')
        if "tokens-bridge.css" not in text:
            style_issues.append("宿主 overlay iframe 页面建议引入官方桥接样式 tokens-bridge.css")
        media_ms = re.findall(r"@media[^{]*max-width\s*:\s*(\d+(?:\.\d+)?)px", text)
        narrow_ok = any(float(v) <= 560.0 for v in media_ms)
        if not narrow_ok:
            style_issues.append("建议补 @media (max-width: 560px)（或更窄断点）窄宽单列规则")
        for minw in re.findall(r"min-width\s*:\s*(\d+)px", text):
            if int(minw) > 560:
                style_issues.append("存在大于 560px 的固定 min-width:%spx，窄面板下可能横向溢出" % minw)
        if "min-width:0" not in re.sub(r"\s+", "", text):
            style_issues.append("建议容器补 min-width:0 收缩约束")
        if style_issues:
            findings.append(_finding("KPK-PAGE-STYLE", "full-page Web 页面视觉/桥接建议项: " + "; ".join(style_issues),
                                     "若页面仅嵌入宿主 overlay 使用，建议按 templates/full-page/web/index.html 补桥接与窄宽保护；若同时直接在内置浏览器打开可保留现状。", kind, level="style"))
        return

    issues = []
    if 'role="region"' not in text and "role='region'" not in text:
        issues.append('overlay 根节点缺少 role="region"')
    aria_vals = re.findall(r'aria-label\s*=\s*"([^"]*)"', text)
    aria_vals += re.findall(r"aria-label\s*=\s*'([^']*)'", text)
    if not any(v.strip() for v in aria_vals):
        issues.append("overlay 缺少非空 aria-label")
    if "getSidebarRight" not in text or "style.left" not in text:
        issues.append("缺少 getSidebarRight 左栏右缘偏移并赋值 style.left（左侧栏固定露出，overlay 从侧栏右缘铺起）")
    if not any(p == "background" and v == "var(--color-bg)" for s, d in rules for p, v in d):
        issues.append("overlay 背景未使用 var(--color-bg)")
    for bad in ("overlay-header", "overlay-title", "overlay-status", "返回对话", "在独立窗口打开"):
        if bad in text:
            issues.append("full-page 契约不留顶部栏，检测到顶栏类名/按钮文案 %r（请改由左栏入口点击 toggle 或 Esc 进出）" % bad)
    root_pred = lambda s: ("overlay" in s) and not any(t in s for t in ("body", "header", "btn", "button", "iframe", "title", "status", ":"))
    for prop, allowed, label in (
        ("position", {"fixed"}, "position: fixed"),
        ("top", {"0", "0px"}, "top: 0"),
        ("right", {"0", "0px"}, "right: 0"),
        ("bottom", {"0", "0px"}, "bottom: 0"),
    ):
        if not _has_decl(rules, root_pred, prop, allowed=allowed):
            issues.append("overlay 根容器未声明 %s（须占满左栏右侧空间）" % label)
    body_pred = lambda s: "overlay" in s and "body" in s and ":" not in s
    if not _has_decl(rules, body_pred, "flex", allowed={"1"}):
        issues.append("overlay 主体容器（overlay-body）未声明 flex: 1 占满高度")
    if not _has_decl(rules, body_pred, "min-height", allowed={"0", "0px"}):
        issues.append("overlay 主体容器（overlay-body）未声明 min-height: 0")
    if "keydown" not in text or "'Escape'" not in text and '"Escape"' not in text:
        issues.append("缺少 Escape 键退出监听（keydown + Escape）")
    z_ok = any(p == "z-index" and v.startswith("var(") for s, d in rules for p, v in d)
    if not z_ok:
        issues.append("overlay z-index 未通过 CSS 变量统一管理")
    if issues:
        findings.append(_finding("KPK-PAGE-OVERLAY", "full-page 宿主 overlay 骨架不合规: " + "; ".join(issues),
                                 "按 templates/full-page/loader.js 补齐无顶栏 overlay（position:fixed; top/right/bottom:0，getSidebarRight 赋 style.left，body flex:1 min-height:0，role/aria-label，Escape 退出，z-index 变量）；进出由左栏入口 toggle 或 Esc 完成。", kind))

    iframe_count = len(re.findall(r"createElement\(\s*['\"]iframe['\"]\s*\)", text))
    if iframe_count != 1 or ".style.display" not in text:
        findings.append(_finding(
            "KPK-PAGE-IFRAME",
            "overlay iframe 必须为单例（document.createElement('iframe') 仅一处）且通过隐藏/显示切换保留页面状态（当前创建调用 %d 处）" % iframe_count,
            "把 iframe 元素缓存在闭包变量中只创建一次，收起时设置 style.display='none' 而非移除 DOM，重开时恢复显示。",
            kind,
        ))


def detect_kind(text, file_type):
    m = re.search(r"@(?:kpk|kpi)-ui\s+kind=([A-Za-z0-9_-]+)", text)
    if m:
        return m.group(1), True
    for mt in re.finditer(r"<meta\b[^>]*>", text, re.I):
        a = _parse_attrs(mt.group(0))
        if a.get("name", "").lower() in ("kpk-ui:kind", "kpi-ui:kind"):
            return a.get("content", ""), True
    return None, False


def check_text(text, path=None, file_type=None):
    if not isinstance(text, str):
        return [{
            "rule_id": "KPK-MARKER",
            "level": "error",
            "message": "输入内容不是字符串",
            "fix": "传入 UTF-8 文本内容。",
        }]
    if file_type is None:
        pstr = str(path or "")
        if pstr.endswith(".html"):
            file_type = "html"
        elif pstr.endswith(".css"):
            file_type = "css"
        elif pstr.endswith((".js", ".mjs", ".cjs")):
            file_type = "js"
        else:
            file_type = "html" if ("<meta" in text and "@kpi-ui kind=" not in text) else "js"

    findings = []
    css = _extract_css_chunks(text, file_type)
    rules = _parse_css_rules(css)

    kind, has_marker = detect_kind(text, file_type)
    kind_valid = kind in KINDS
    if file_type != "css":
        if not has_marker:
            findings.append(_finding(
                "KPK-MARKER",
                "缺少契约标记（JS 需 /* @kpk-ui kind=<kind> */，HTML 需 <meta name=\"kpk-ui:kind\" content=\"full-page\">）",
                "在文件头添加契约标记，kind 取值: %s。" % " | ".join(KINDS),
            ))
        elif not kind_valid:
            findings.append(_finding(
                "KPK-MARKER",
                "契约标记的 kind 不合法: %r（合法值: %s）" % (kind, ", ".join(KINDS)),
                "把契约标记 kind 改为五类之一：%s。" % ", ".join(KINDS),
            ))

    _check_svg(text, kind if kind_valid else None, findings)
    _check_generic_decls(rules, kind if kind_valid else None, findings)

    if file_type == "css":
        return findings

    if file_type == "js":
        guard_names = re.findall(r"window\.(__[A-Za-z0-9_]+(?:Loaded|Boot))", text)
        guard_ok = False
        for name in set(guard_names):
            if re.search(r"if\s*\(\s*window\." + re.escape(name) + r"\s*\)", text) and \
                    re.search(r"window\." + re.escape(name) + r"\s*=", text):
                guard_ok = True
        if not guard_ok:
            findings.append(_finding(
                "KPK-IDEMPOTENT",
                "JS loader 缺少 window.__<ns>Boot 幂等守卫（需 if (window.__xxxLoaded) return 并置 true）",
                "在脚本顶部添加：if (window.__myPluginBoot) { return; } window.__myPluginBoot = true;。",
                kind if kind_valid else None,
            ))
        _check_lifecycle(text, kind if kind_valid else None, findings)
        has_click_binding = bool(re.search(r"addEventListener\(\s*['\"]click['\"]", text)) or ".onclick" in text
        if kind_valid and kind == "full-page":
            has_click_binding = has_click_binding or bool(
                re.search(r"addEventListener\(\s*['\"]kpi-left-entry:toggle['\"]", text)
            )
        if not has_click_binding:
            findings.append(_finding(
                "KPK-CLICK",
                "JS 文件未找到点击/开关事件绑定（addEventListener('click', ...)）",
                "给入口按钮绑定 addEventListener('click', ...)；无顶栏 full-page overlay 可监听左栏 'kpi-left-entry:toggle' 事件实现点击进出。",
                kind if kind_valid else None,
            ))

    if kind_valid:
        k = kind
        if k == "left-entry":
            _check_left_entry(text, rules, k, findings)
        elif k == "right-entry":
            _check_right_entry(text, rules, k, findings)
        elif k == "session-info-entry":
            _check_sit(text, rules, k, findings)
        elif k == "side-widget":
            _check_widget(text, rules, k, findings)
        elif k == "full-page":
            _check_full_page(text, rules, file_type, k, findings)

    return findings


def check_file(path):
    p = Path(path).resolve()
    text = p.read_bytes().decode("utf-8", errors="strict")
    pr = None
    for cur in [p.parent] + list(p.parents)[:9]:
        if (cur / "kimi.plugin.json").is_file():
            pr = cur
            break
    role = classify_file(p, text, plugin_root=pr, explicit=(p.suffix.lower() == ".js"))
    if role == "manifest":
        root = p.parent.parent if (p.name == "plugin.json" and p.parent.name == ".kimi-plugin") else p.parent
        return check_manifest(text, plugin_root=root, check_dir_name=False)
    if role == "loader":
        return check_text(text, path=str(p)) + check_js_syntax(text, path=str(p))
    if role == "page":
        return check_html(text, path=str(p))
    if role == "css":
        return check_text(text, path=str(p), file_type="css")
    if role == "plain-css":
        return []
    return check_js_syntax(text, path=str(p))


def _function_body(text, name):
    esc = re.escape(name)
    patterns = [
        r"(?:async\s+)?function\s+" + esc + r"\s*\([^)]*\)\s*\{",
        r"(?:const|let|var)\s+" + esc + r"\s*=\s*(?:async\s+)?(?:\([^)]*\)|[A-Za-z_$][\w$]*)\s*=>\s*\{",
        r"(?:const|let|var)\s+" + esc + r"\s*=\s*(?:async\s+)?function(?:\s+" + esc + r")?\s*\([^)]*\)\s*\{",
        r"(?<![\w$.])" + esc + r"\s*=\s*function\s*\([^)]*\)\s*\{",
        r"(?<![\w$.])" + esc + r"\s*\([^)]*\)\s*\{",
    ]
    for pat in patterns:
        m = re.search(pat, text)
        if not m:
            continue
        brace = text.index("{", m.start())
        depth = 0
        for i in range(brace, len(text)):
            if text[i] == "{":
                depth += 1
            elif text[i] == "}":
                depth -= 1
                if depth == 0:
                    return text[brace + 1:i]
    return None


def _check_lifecycle(text, kind, findings):
    """DOM 注入 loader 的官方启停生命周期结构检查（作用域限定到 teardown 函数体，防外部诱饵）。"""
    issues = []
    if _function_body(text, "isPluginEnabled") is None:
        issues.append("缺少 isPluginEnabled() 官方启用状态查询函数")
    tb = _function_body(text, "teardown")
    if tb is None:
        issues.append("缺少 teardown() 完整卸载函数")
    else:
        if ".remove(" not in tb and ".style.display" not in tb:
            issues.append("teardown() 内缺少移除 DOM（.remove()）或隐藏节点处理")
        def _has_timer_clear(body):
            return ("clearInterval" in body) or ("clearTimeout" in body)
        timer_ok = _has_timer_clear(tb)
        if not timer_ok:
            for helper_name in re.findall(r"\b([a-zA-Z_]\w*)\s*\(\s*\)", tb):
                if helper_name in ("teardown", "setTimeout", "setInterval", "clearTimeout", "clearInterval"):
                    continue
                hb = _function_body(text, helper_name)
                if hb and _has_timer_clear(hb):
                    timer_ok = True
                    break
        if not timer_ok:
            issues.append("teardown()（及其清理函数）内缺少真实 clearInterval/clearTimeout 清理定时器句柄")
        if not re.search(r"\b(?:mounted|window\.__[A-Za-z0-9_]*Mounted)\s*=\s*false", tb):
            issues.append("teardown() 内缺少把挂载状态复位为 false（mounted = false）以支持重新挂载")
    if "setInterval" not in text and "setTimeout" not in text:
        issues.append("缺少 setInterval/setTimeout 启用状态轮询")
    if "visibilitychange" not in text and "'focus'" not in text and '"focus"' not in text:
        issues.append("缺少 visibilitychange 或 focus 前台补查触发")
    if issues:
        findings.append(_finding(
            "KPK-LIFECYCLE",
            "DOM 注入 loader 的官方启停生命周期结构不完整: " + "; ".join(issues),
            "参照 templates/ 下 loader 模板补齐 isPluginEnabled()、teardown()（函数体内完成移除 DOM/隐藏 overlay、清定时器并把 mounted 置回 false）以及定时轮询+visibilitychange/focus 触发；禁止只用终身一次守卫导致官方开关失效。",
            kind,
        ))


HOOK_EVENTS = {
    "PreToolUse", "PostToolUse", "PostToolUseFailure", "PermissionRequest", "PermissionResult",
    "UserPromptSubmit", "UserPromptQueued", "TurnStarted", "Stop", "StopFailure", "Interrupt",
    "SessionStart", "SessionEnd", "SessionHeartbeat", "SubagentStart", "SubagentStop", "TaskStarted",
    "PreCompact", "PostCompact", "Notification",
}
PLUGIN_NAME_RE = re.compile(r"^[A-Za-z0-9_-]+(\.[A-Za-z0-9_-]+)*(@[A-Za-z0-9_-]+)?$")
SEMVER_RE = re.compile(r"^(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)(?:-((?:0|[1-9]\d*|\d*[a-zA-Z-][0-9a-zA-Z-]*)(?:\.(?:0|[1-9]\d*|\d*[a-zA-Z-][0-9a-zA-Z-]*))*))?(?:\+([0-9a-zA-Z-]+(?:\.[0-9a-zA-Z-]+)*))?$")
FORBIDDEN_MANIFEST_KEYS = ("tools", "apps", "inject", "configFile", "config_file", "bootstrap")


def _mfindings(cid, msg, fix):
    return {"rule_id": cid, "level": "error", "message": msg, "fix": fix}


def _is_safe_rel_dot_path(rel_path):
    if not isinstance(rel_path, str) or not rel_path.startswith("./"):
        return False
    norm = rel_path.replace("\\", "/")
    parts = Path(norm).parts
    return ".." not in parts and norm not in ("./", ".//") or (norm == "./" and ".." not in parts)


def _path_inside_root(rel_path, plugin_root):
    norm = rel_path.replace("\\", "/") if isinstance(rel_path, str) else ""
    p = Path(norm)
    if not _is_safe_rel_dot_path(rel_path):
        return False, None
    root = Path(plugin_root).resolve()
    target = (root / p).resolve()
    try:
        target.relative_to(root)
    except ValueError:
        return False, target
    return True, target


def _skill_md_name(md_path, default_name, plugin_id):
    try:
        head = md_path.read_bytes()[:8192].decode("utf-8", errors="ignore")
    except OSError:
        head = ""
    name = default_name
    if head.startswith("---"):
        end = head.find("\n---", 3)
        fm = head[3:end if end != -1 else 3000]
        m = re.search(r"^name\s*:\s*([^\n#]+?)\s*$", fm, re.M)
        if m:
            val = m.group(1).strip().strip("\"'").strip()
            if val:
                name = val
    prefix = (plugin_id + ":").lower()
    if plugin_id and name.lower().startswith(prefix):
        name = name[len(prefix):]
    return name.lower()


def _collect_plugin_skill_names(plugin_root, data):
    plugin_id = str(data.get("name") or "")
    found = set()

    def record(md, default_name, parent_name):
        if not md.is_file():
            return parent_name
        base = _skill_md_name(md, default_name, plugin_id)
        if parent_name and base != parent_name and not base.startswith(parent_name + "."):
            full = parent_name + "." + base
        else:
            full = base
        found.add(base)
        found.add(full)
        return full

    def walk_dir(cur, parent_name, depth, is_root=False):
        has_md = (cur / "SKILL.md").is_file()
        next_parent = record(cur / "SKILL.md", cur.name, parent_name) if has_md else parent_name
        if is_root:
            try:
                for f in sorted(cur.glob("*.md")):
                    if f.name != "SKILL.md" and f.is_file():
                        record(f, f.stem, parent_name)
            except OSError:
                pass
        if depth >= 6:
            return
        try:
            entries = sorted(os.listdir(str(cur)))
        except OSError:
            return
        for name in entries:
            if name.startswith(".") or name == "node_modules":
                continue
            sub = cur / name
            if sub.is_dir():
                walk_dir(sub, next_parent, depth + 1, is_root=False)

    skills_val = data.get("skills")
    if skills_val is None:
        record(plugin_root / "SKILL.md", plugin_root.name, "")
        return found
    if isinstance(skills_val, str):
        roots = [skills_val]
    elif isinstance(skills_val, list):
        roots = [x for x in skills_val if isinstance(x, str)]
    else:
        roots = []

    for item in roots:
        ok, target = _path_inside_root(item, plugin_root)
        if not ok or target is None or not target.is_dir():
            continue
        walk_dir(target, "", 0, is_root=True)
    return found


def _is_http_url(val):
    if not isinstance(val, str) or not val.strip():
        return False
    try:
        u = urlparse(val.strip())
    except ValueError:
        return False
    return u.scheme in ("http", "https") and bool(u.netloc)


def check_manifest(text, plugin_root=None, check_dir_name=False):
    """kimi.plugin.json 静态契约检查，返回 [{rule_id, message, fix}]。"""
    out = []
    try:
        data = json.loads(text) if isinstance(text, str) else text
    except ValueError as exc:
        return [_mfindings("KPK-MANIFEST-JSON", "kimi.plugin.json 不是合法 JSON: %s" % exc, "修正 JSON 语法（去尾逗号/注释）后重试。")]
    if not isinstance(data, dict):
        return [_mfindings("KPK-MANIFEST-JSON", "kimi.plugin.json 顶层必须是 JSON 对象", "使用 JSON 对象结构。")]

    name = data.get("name")
    if not isinstance(name, str) or not PLUGIN_NAME_RE.match(name):
        out.append(_mfindings("KPK-MANIFEST-NAME", "manifest name %r 不符合官方 id 正则" % name,
                              "name 改为满足 [A-Za-z0-9_-]+(\.[A-Za-z0-9_-]+)*(@[A-Za-z0-9_-]+)? 的英文标识（如 my-plugin）。"))
    elif check_dir_name and plugin_root is not None and Path(plugin_root).name != name:
        out.append(_mfindings("KPK-MANIFEST-NAME", "安装目录名 %s 与 manifest name %s 不一致" % (Path(plugin_root).name, name),
                              "保持插件目录 id 与 kimi.plugin.json 的 name 一致。"))

    ver = data.get("version")
    if not isinstance(ver, str) or not SEMVER_RE.match(ver):
        out.append(_mfindings("KPK-MANIFEST-VERSION", "version %r 不是合法 SemVer 版本号" % ver,
                              "version 改为语义化版本如 1.0.0（三段数字，可带 -alpha.1 或 +build）。"))

    iface = data.get("interface")
    if not isinstance(data.get("description"), str) or not data.get("description", "").strip():
        out.append(_mfindings("KPK-MANIFEST-FIELD", "description 缺失或为空", "补充非空中文插件说明 description。"))
    if not isinstance(data.get("license"), str) or not data.get("license", "").strip():
        out.append(_mfindings("KPK-MANIFEST-FIELD", "license 缺失或为空", "补充许可证标识如 MIT。"))
    if not isinstance(iface, dict) or not isinstance(iface.get("displayName"), str) or not iface.get("displayName", "").strip():
        out.append(_mfindings("KPK-MANIFEST-FIELD", "interface.displayName 缺失或为空", "在 interface 中填写中文友好展示名 displayName。"))
    elif not isinstance(iface.get("shortDescription"), str) or not iface.get("shortDescription", "").strip():
        out.append(_mfindings("KPK-MANIFEST-FIELD", "interface.shortDescription 缺失或为空", "补充一句话简介 shortDescription。"))

    for k in FORBIDDEN_MANIFEST_KEYS:
        if k in data:
            item = _mfindings("KPK-MANIFEST-FORBIDDEN", "manifest 含官方不消费并报 info 级诊断的字段 %s" % k,
                              "删除字段 %s（官方不消费该字段并报 info 提示；UI 入口请按路线 A/B 规范处理）。" % k)
            item["level"] = "error"
            out.append(item)


    for field in ("skills", "commands", "agents"):
        if field not in data:
            continue
        val = data[field]
        items = [val] if isinstance(val, str) else (val if isinstance(val, list) else None)
        if items is None or not all(isinstance(x, str) for x in items):
            out.append(_mfindings("KPK-MANIFEST-PATH", "%s 字段须为 ./ 路径字符串或字符串数组" % field, '改为例如 "./%s/"。' % field))
            continue
        for item in items:
            ok = True
            target = None
            if plugin_root is not None:
                ok, target = _path_inside_root(item, plugin_root)
            elif not _is_safe_rel_dot_path(item):
                ok = False
            if not ok:
                out.append(_mfindings("KPK-MANIFEST-PATH", "%s 路径 %r 不是 ./ 开头或越出了插件根目录" % (field, item),
                                      "所有插件内部路径以 ./ 开头，且解析符号链接后仍位于插件根内。"))
            elif plugin_root is not None and target is not None:
                if not target.exists():
                    out.append(_mfindings("KPK-MANIFEST-PATH", "%s 声明的路径 %s 不存在" % (field, item),
                                          "创建该目录/文件，或修正清单中的相对路径。"))
                elif field in ("skills", "agents") and not target.is_dir():
                    out.append(_mfindings("KPK-MANIFEST-PATH", "%s 声明的路径 %s 不是目录（官方对非目录只报 warn 并忽略）" % (field, item),
                                          "把 %s 指向技能/代理所在的目录（如 ./skills/）。" % field))
                elif field == "commands" and not target.is_dir() and not target.name.endswith(".md"):
                    out.append(_mfindings("KPK-MANIFEST-PATH", "commands 声明的文件 %s 不是目录或 .md 文件（官方只报 warn 并忽略）" % item,
                                          "指向命令目录或具体 .md 文件。"))

    if plugin_root is not None:
        pr_path = Path(plugin_root)
        if "skills" not in data:
            sd = pr_path / "skills"
            if sd.is_dir() and any(sd.iterdir()):
                out.append(_mfindings("KPK-MANIFEST-SKILLS",
                                      "插件根存在非空 skills/ 目录但未声明 skills 字段（官方不会自动扫描 skills/，仅回退根 SKILL.md）",
                                      '在 kimi.plugin.json 中显式添加 "skills": "./skills/"。'))
        if (pr_path / "kimi.plugin.json").is_file() and (pr_path / ".kimi-plugin" / "plugin.json").is_file():
            out.append(_mfindings("KPK-MANIFEST-FIELD",
                                  "同时存在根 kimi.plugin.json 与 .kimi-plugin/plugin.json，后者会被官方遮蔽（shadowedManifestPath）",
                                  "只保留根 kimi.plugin.json，移除 .kimi-plugin/plugin.json 避免改错文件。"))
        pr_real = pr_path.resolve()
        if pr_real.is_dir():
            for dirpath, dirnames, filenames in os.walk(str(pr_real), followlinks=False):
                dirnames[:] = [d for d in dirnames if d != ".git"]
                for entry in list(dirnames) + filenames:
                    fp = Path(dirpath) / entry
                    if not fp.is_symlink():
                        continue
                    real = Path(os.path.realpath(str(fp)))
                    try:
                        real.relative_to(pr_real)
                    except ValueError:
                        out.append(_mfindings("KPK-MANIFEST-SYMLINK",
                                              "包内符号链接 %s 指向插件根之外（官方子目录安装会拒绝，相关路径解析也会越界）" % str(fp.relative_to(pr_real)),
                                              "删除越界符号链接，把真实文件放进插件包目录内。"))

    if "rootSkillFallback" in data:
        out.append(_mfindings("KPK-MANIFEST-FIELD",
                              "rootSkillFallback 是官方根据根 SKILL.md 自动派生的字段，手写会被覆盖忽略",
                              "删除 rootSkillFallback；如需根级单技能回退，省略 skills 并在根放 SKILL.md。"))

    if "sessionStart" in data:
        ss = data.get("sessionStart")
        if not isinstance(ss, dict) or not isinstance(ss.get("skill"), str) or not ss.get("skill", "").strip():
            out.append(_mfindings("KPK-MANIFEST-SESSIONSTART",
                                  "sessionStart 须为包含非空 skill 字符串的对象",
                                  '改为 {"sessionStart": {"skill": "<技能裸名>"}}。'))
        else:
            sname = ss["skill"].strip()
            if ":" in sname:
                out.append(_mfindings("KPK-MANIFEST-SESSIONSTART",
                                      "sessionStart.skill %r 含 ':' 前缀，官方按裸技能名查找会静默失败（仅记 warn 日志）" % sname,
                                      "去掉 <插件id>: 前缀，只写技能裸名。"))
            elif plugin_root is not None:
                known = _collect_plugin_skill_names(Path(plugin_root), data)
                low = sname.lower()
                if low not in known and not any(n.endswith("." + low) for n in known):
                    out.append(_mfindings("KPK-MANIFEST-SESSIONSTART",
                                          "sessionStart.skill %r 在本插件 skills 目录中未找到对应技能（官方仅记 warn 日志，不会注入）" % sname,
                                          "改为插件 skills 目录内真实存在的技能裸名（frontmatter name 或目录名）。"))

    spp = data.get("systemPromptPath")
    if spp is not None:
        ok = _is_safe_rel_dot_path(spp)
        target = None
        if ok and plugin_root is not None:
            ok, target = _path_inside_root(spp, plugin_root)
        if not ok:
            out.append(_mfindings("KPK-MANIFEST-PATH", "systemPromptPath %r 须为插件根内 ./ 路径" % spp, "改为 ./SYSTEM.md 等根内相对路径。"))
        elif plugin_root is not None and target is not None:
            if not target.is_file():
                out.append(_mfindings("KPK-MANIFEST-PATH", "systemPromptPath 指向的文件不存在: %s" % spp, "创建该 UTF-8 文本文件。"))
            elif len(target.read_bytes()) > 32 * 1024:
                out.append(_mfindings("KPK-MANIFEST-PROMPT", "systemPromptPath 文件超过 32KB 上限", "精简系统提示到 32KB 以内（官方超限会忽略）。"))

    sp = data.get("systemPrompt")
    if sp is not None:
        if not isinstance(sp, str) or len(sp.encode("utf-8")) > 32 * 1024:
            out.append(_mfindings("KPK-MANIFEST-PROMPT", "systemPrompt 非字符串或超过 32KB（32768 字节）上限", "精简 systemPrompt 至 32KB 以内。"))

    mcp = data.get("mcpServers")
    if mcp is not None:
        if not isinstance(mcp, dict):
            out.append(_mfindings("KPK-MANIFEST-MCP", "mcpServers 必须是对象", '改为 {"name": {"command": ...}} 结构。'))
        else:
            for sname, cfg in mcp.items():
                if not isinstance(cfg, dict):
                    out.append(_mfindings("KPK-MANIFEST-MCP", "mcpServers.%s 配置必须是对象" % sname, "修正该 MCP server 配置。"))
                    continue
                transport = cfg.get("transport")
                cmd = cfg.get("command")
                url = cfg.get("url")
                if "transport" in cfg:
                    eff_transport = transport if isinstance(transport, str) and transport in ("stdio", "http", "sse") else "__invalid__"
                else:
                    eff_transport = "stdio" if isinstance(cmd, str) else ("http" if isinstance(url, str) else None)
                if eff_transport == "stdio":
                    if not isinstance(cmd, str) or not cmd.strip():
                        out.append(_mfindings("KPK-MANIFEST-MCP", "mcpServers.%s stdio 服务缺少非空 command（官方解析失败仅 warn 并跳过）" % sname,
                                              "补充 command（PATH 命令名或插件根内 ./ 脚本）。"))
                    else:
                        if cmd.startswith("./"):
                            cmd_ok, _ = _path_inside_root(cmd, plugin_root) if plugin_root is not None else (_is_safe_rel_dot_path(cmd), None)
                        else:
                            cmd_ok = bool(re.fullmatch(r"[A-Za-z0-9_.-]+", cmd)) and cmd not in (".", "..")
                        if not cmd_ok:
                            out.append(_mfindings("KPK-MANIFEST-MCP", "mcpServers.%s.command %r 不合法（须为 PATH 纯命令名或插件根内 ./ 路径，禁止裸路径如 bin/x 或绝对路径）" % (sname, cmd),
                                                  "使用 PATH 命令名（如 node/python3/sh）或插件根内 ./ 脚本路径。"))
                elif eff_transport in ("http", "sse"):
                    if not _is_http_url(url):
                        out.append(_mfindings("KPK-MANIFEST-MCP", "mcpServers.%s %s 服务 url %r 非法（须为 http:// 或 https:// 合法 URL）" % (sname, eff_transport, url),
                                              "填写合法的 http(s):// 服务地址（可带本机 127.0.0.1 端口）。"))
                elif eff_transport == "__invalid__":
                    out.append(_mfindings("KPK-MANIFEST-MCP",
                                          "mcpServers.%s transport %r 非法（必须是字符串 stdio/http/sse，且不要写 null）" % (sname, transport),
                                          "修正 transport 为 stdio/http/sse 或删除该字段交给官方推断。"))
                else:
                    out.append(_mfindings("KPK-MANIFEST-MCP",
                                          "mcpServers.%s 既无有效 command 也无有效 url（stdio 需非空 command，http/sse 需 http(s) url）" % sname,
                                          "提供合法 command 或 url，确保 transport 为 stdio/http/sse。"))
                cwd = cfg.get("cwd")
                if cwd is not None:
                    cwd_ok = _is_safe_rel_dot_path(cwd)
                    if cwd_ok and plugin_root is not None:
                        ok_c, _ = _path_inside_root(cwd, plugin_root)
                        cwd_ok = ok_c
                    if not cwd_ok:
                        out.append(_mfindings("KPK-MANIFEST-MCP", "mcpServers.%s.cwd %r 须为插件根内 ./ 路径" % (sname, cwd), '改为 "./" 或 "./host/" 等根内相对目录。'))

    hooks = data.get("hooks")
    if hooks is not None:
        if not isinstance(hooks, list):
            out.append(_mfindings("KPK-MANIFEST-HOOKS", "hooks 必须是数组", "按官方 hooks 数组格式声明。"))
        else:
            for idx, h in enumerate(hooks):
                if not isinstance(h, dict):
                    out.append(_mfindings("KPK-MANIFEST-HOOKS", "hooks[%d] 不是对象" % idx, "改为包含 event/command/timeout 的对象。"))
                    continue
                extra_keys = set(h.keys()) - {"event", "matcher", "command", "timeout"}
                ev_ok = isinstance(h.get("event"), str) and h["event"] in HOOK_EVENTS
                cmd_ok = isinstance(h.get("command"), str) and h["command"].strip() != ""
                t = h.get("timeout", 30)
                t_ok = isinstance(t, int) and not isinstance(t, bool) and 1 <= t <= 600
                if extra_keys or not ev_ok or not cmd_ok or not t_ok or ("matcher" in h and not isinstance(h["matcher"], str)):
                    out.append(_mfindings(
                        "KPK-MANIFEST-HOOKS",
                        "hooks[%d] 不合法（多余键 %s；event=%r；command 非空=%s；timeout=%r 须 1–600 整数）" % (
                            idx, sorted(extra_keys), h.get("event"), cmd_ok, h.get("timeout")),
                        "hooks 每项仅保留 event/matcher/command/timeout 四字段，event 用官方事件名，timeout 为 1–600 整数。",
                    ))

    return out
