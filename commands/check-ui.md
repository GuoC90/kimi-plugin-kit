---
description: 按 kimi-plugin-kit 工程与 UI 规范检查指定插件目录或文件
---

用户要检查的目标（插件目录、manifest 或文件路径）：$ARGUMENTS

请严格执行：
1. 若当前上下文尚未加载本插件规范 Skill，先用 `Skill` 工具加载当前 Skill 列表里显示的本插件规范全名（本机实测为 `kimi-plugin-kit:kimi-plugin-kit`；若列表显示其他全名以列表为准，不要调用裸名 `kimi-plugin-kit`）。若上下文已包含本规范全文（如刚斜杠激活），可改为运行检查器加 `--session-id` 自证。
2. 定位本规范工具包根目录：优先环境变量 `KIMI_PLUGIN_ROOT`（若指向本工具包），否则 `$KIMI_CODE_HOME/plugins/managed/kimi-plugin-kit`（`KIMI_CODE_HOME` 未设置时用 `~/.kimi-code`）。
3. 若 `$ARGUMENTS` 为空，先请用户给出要检查的插件目录或文件路径，不要盲目扫描无关目录。
4. 运行 `python3 "<工具包根>/scripts/check.py" <参数中的目录或文件...>`（原样透传路径参数，多个路径分别作为参数传入）。默认检查器会严格报告包括 `style` 级建议在内的全部结果；如需查看官方注册托管与载荷核验，追加 `--require-registered`。
5. 按 `[KPK-*]` 规则编号、等级（error/style）与修法逐条向用户解释；只有用户明确要求修复时才修改文件（遵守「不改用户原产品设计」红线），修改后重跑直到 exit 0。
