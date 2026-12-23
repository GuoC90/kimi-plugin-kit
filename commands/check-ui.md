---
description: 按 kimi-plugin-kit 工程与 UI 规范检查指定插件文件
---

用户要检查的目标文件/参数：$ARGUMENTS

请严格执行：
1. 先用 `Skill` 工具加载本插件的工程规范 Skill（参数 `skill` 写 `kimi-plugin-kit`；若当前列表显示带前缀则按列表名）。
2. 对参数中给出的每个文件路径，运行 `python3 ~/.kimi-code/plugins/managed/kimi-plugin-kit/scripts/check.py <文件...>`（若 `$ARGUMENTS` 为空，先请用户给出要检查的文件路径，不要盲目扫描无关目录）。
3. 如果检查不通过，按 `[KPK-*]` 规则编号、问题与修法逐条向用户解释；只有用户明确要求修复时才进行修改，修改后重跑 `check.py` 直到全过。
