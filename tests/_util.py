import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys

REPO = Path(__file__).resolve().parents[1]
MANIFEST = json.loads((REPO / "kimi.plugin.json").read_text(encoding="utf-8"))
VERSION = MANIFEST["version"]
PLUGIN_ID = MANIFEST["name"]


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, str(path))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def run_py(script_path, args=None, env_extra=None, stdin_data=None, raw_stdin=None, cwd=None):
    env = os.environ.copy()
    if env_extra:
        env.update(env_extra)
    input_text = raw_stdin if raw_stdin is not None else (
        json.dumps(stdin_data, ensure_ascii=False) if stdin_data is not None else ""
    )
    return subprocess.run(
        [sys.executable, str(script_path)] + list(args or []),
        input=input_text,
        capture_output=True,
        text=True,
        env=env,
        cwd=str(cwd) if cwd else None,
        timeout=30,
    )


def rule_ids(findings):
    return [f["rule_id"] for f in findings]
