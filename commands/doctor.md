---
description: 自检 kimi-plugin-kit 插件的版本一致性、规范检查、Hook 与官方安装状态
---

请执行 kimi-plugin-kit 自检（只读检查为主，不手工伪造任何状态，不改 `installed.json`）：

1. 定位插件根：优先 `KIMI_PLUGIN_ROOT` 指向的目录（须存在 `kimi.plugin.json` 且 `name` 为 `kimi-plugin-kit`），否则用 `$KIMI_CODE_HOME/plugins/managed/kimi-plugin-kit`（`KIMI_CODE_HOME` 未设置时默认 `~/.kimi-code/plugins/managed/kimi-plugin-kit`）。读取 `kimi.plugin.json` 的 `version`。
2. 运行 `python3 "<插件根>/scripts/check.py" "<插件根>"` 与 `python3 "<插件根>/scripts/check.py" "<插件根>/kimi.plugin.json" --require-registered`，报告是否 exit 0（后者验证 `managed` 文件集与 `installed.json` 注册状态一致；源码目录若刚修改未重装，`KPK-REGISTERED-SYNC` 差异属预期提示，需说明）。
3. 用只读 Python 脚本读取 `$KIMI_CODE_HOME/plugins/installed.json`（不修改它），报告本插件 `kimi-plugin-kit` 的 `enabled`、`root` 记录，并核对 `root` 下 `kimi.plugin.json` 的 `version` 是否一致。
4. 若用户另指定了源码目录（或已知源仓路径），用 `python3 "<源根>/scripts/install-plugin.py" --source-dir "<源根>" --check` 核对源与已安装副本一致（`--source-dir` 默认取当前目录，切勿漏传而误查别的目录）。
5. 简要核对本插件运行能力文件在位：`hooks/ui_guard.py`、`scripts/ui_contract.py`、`scripts/registration_check.py`、`testing/lifecycle-harness.mjs`，以及 manifest `hooks` 声明的 Hook 命令脚本文件都存在。
6. 把结果汇总成简洁的中文自检报告（正常项 / 异常项与最小修复建议；安装更新建议给出 `python3 <源根>/scripts/install-plugin.py --source-dir <源根> --install` 官方安装命令）告诉用户。
