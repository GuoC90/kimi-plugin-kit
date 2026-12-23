---
description: 自检 kimi-plugin-kit 插件的版本一致性、规范检查与官方安装状态
---

请执行 kimi-plugin-kit 插件自检，不要手工伪造任何状态：

1. 读取本插件根目录的 `kimi.plugin.json`（若环境变量 `KIMI_PLUGIN_ROOT` 不可用，使用 `~/.kimi-code/plugins/managed/kimi-plugin-kit` 路径），确认 `version` 字段。
2. 运行 `python3 <插件根>/scripts/check.py <插件根>/kimi.plugin.json` 并报告是否全过。
3. 用只读 Python 脚本读取 `~/.kimi-code/plugins/installed.json`（不要修改它），报告本插件 `kimi-plugin-kit` 的 `enabled`、`root` 记录，并核对 `root` 下 `kimi.plugin.json` 的 `version` 是否与第 1 步一致。
4. 若源仓位于 `~/codeing/kimi-plugin-kit`，运行 `python3 ~/codeing/kimi-plugin-kit/scripts/install-plugin.py --check` 检查源仓打包源与已安装副本是否一致。
5. 把以上结果汇总成简洁的中文自检报告（正常项/异常项与最小修复建议）告诉用户。
