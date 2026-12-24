#!/usr/bin/env python3
"""SessionStart 示例 Hook：幂等拉起本地只读 /plugin-state 服务（非敏感布尔与插件 id），失败不阻塞会话。"""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import urllib.request

PLUGIN_ROOT = Path(__file__).resolve().parents[1]
STATE_PORT = 17890  # 若修改此处端口，请同步修改 host/plugin-state.mjs 默认 PORT 与各 loader 的 STATE_URL


def _node_bin():
    found = shutil.which("node")
    if found:
        return found
    for c in (Path.home() / "codeing" / "node" / "bin" / "node", Path.home() / ".local" / "bin" / "node"):
        if c.is_file():
            return str(c)
    return None


def _read_pid():
    try:
        return json.loads((PLUGIN_ROOT / "kimi.plugin.json").read_text(encoding="utf-8")).get("name")
    except (OSError, ValueError):
        return None


def main():
    try:
        raw = sys.stdin.read() or "{}"
        _ = json.loads(raw)
    except Exception:
        pass

    try:
        pid = _read_pid()
        if not pid:
            return 0
        url = "http://127.0.0.1:%d/plugin-state" % STATE_PORT
        try:
            with urllib.request.urlopen(url, timeout=0.6) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                if isinstance(data, dict) and data.get("plugin") == pid and "enabled" in data:
                    return 0
        except Exception:
            pass

        node = _node_bin()
        if not node:
            return 0
        kh = Path(os.environ.get("KIMI_CODE_HOME") or (Path.home() / ".kimi-code"))
        data_dir = kh / str(pid)
        data_dir.mkdir(parents=True, exist_ok=True)
        try:
            os.chmod(str(data_dir), 0o700)
        except OSError:
            pass
        log_path = data_dir / "plugin-state.log"
        env = dict(os.environ)
        env["PORT"] = str(STATE_PORT)
        env["PLUGIN_ID"] = str(pid)
        env["KIMI_CODE_HOME"] = str(kh)
        with open(str(log_path), "ab") as logf:
            subprocess.Popen(
                [node, str(PLUGIN_ROOT / "host" / "plugin-state.mjs")],
                cwd=str(PLUGIN_ROOT),
                env=env,
                stdin=subprocess.DEVNULL,
                stdout=logf,
                stderr=logf,
                start_new_session=True,
            )
    except Exception:
        return 0
    return 0


if __name__ == "__main__":
    sys.exit(main())
