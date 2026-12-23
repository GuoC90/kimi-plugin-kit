#!/usr/bin/env python3
import json
import sys


def main():
    try:
        payload = json.loads(sys.stdin.read() or "{}")
    except ValueError:
        return 0
    # 官方插件 Hook：cwd 为插件根，可用环境变量 KIMI_PLUGIN_ROOT；此处仅演示安全读取，不输出秘密
    _ = payload.get("session_id"), payload.get("cwd")
    return 0


if __name__ == "__main__":
    sys.exit(main())
