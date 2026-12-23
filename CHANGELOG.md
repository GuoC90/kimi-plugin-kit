# Changelog

## 0.3.0 - 2026-12-23

- 对齐客户端 `1.8.0` 插件子系统（基于 `app.asar` 源码逐段核实并在 1.8.0 运行进程实测）：确认五类 UI 依赖的官方 CSS 变量与 DOM 锚点、`name` 正则、Hook 20 事件与四字段约束均无回归。
- 检查器新增与扩展规则（全部按 TDD 补测试）：
  - `KPK-MANIFEST-SKILLS`：有非空 `./skills/` 目录却漏声明 `skills`（官方不会自动扫描 `./skills/`，只回退根 `SKILL.md`）。
  - `KPK-MANIFEST-SESSIONSTART`：校验新字段 `sessionStart` 结构、`skill` 必须是不含 `:` 的裸技能名且能在插件 `skills` 目录中找到（官方找不到只记 warn 日志）。
  - `KPK-MANIFEST-SYMLINK`：拦截包内指向插件根之外的符号链接。
  - `KPK-MANIFEST-PATH` 扩展：`skills`/`agents` 目标必须为目录，`commands` 必须为目录或 `.md` 文件。
  - `KPK-MANIFEST-FIELD` 扩展：禁止手写派生字段 `rootSkillFallback`；禁止根 `kimi.plugin.json` 与 `.kimi-plugin/plugin.json` 双份并存导致遮蔽。
  - `KPK-MANIFEST-MCP` 扩展：支持并校验 `stdio`/`http`/`sse` 与 `transport` 自动推断、stdio 非空 `command`、http/sse 合法 `http(s)://` `url`。
- 修复 `check.py` 检查 `.kimi-plugin/plugin.json` 时把 `.kimi-plugin` 误当插件根目录的问题（现以 `.kimi-plugin` 的上一级为插件根，同时支持 `--require-registered` 正确传根）。
- 规范文档（`SKILL.md`、`references/visual-spec.md` §7、`README.md`）补全：Hook 拦截退出码红线（仅 `exit 2` 或 `exit 0` JSON `permissionDecision:"deny"` 拦截，`exit 1`/超时 fail-open）、`skillInstructions`、根技能回退、单 MCP 子开关 `capabilities.mcpServers.*.enabled`、MCP `node` 内置运行时与 OAuth 清理、`skillOverrides` 目录 basename key、仓库子目录安装源（`#ref:子目录`/GitHub tree）与 Marketplace 字段精确值。骨架模板 `templates/plugin-package/kimi.plugin.json` 增加 `skillInstructions` 示例。

## 0.2.2 - 2026-12-23

- 清理评审小尾巴：`references/visual-spec.md` 旧名称与旧 `sync-skill.py` 维护文字改为 `kimi.plugin.json.version` 与 `install-plugin.py` 官方重装流程；`templates/plugin-package/host/plugin-state.mjs` 响应去掉多余 `plugin` 字段，严格只返回 `{enabled}`（补真实 HTTP 子进程测试验证）。
- Hook 新增硬拦截（`hooks/ui_guard.py`）：向 `desktop-dist/index.html` 通过 Edit/Write（按完整预览新增 `<script>` 标签多重集判定，加载 Skill 也不放行）或 Bash 重定向/`tee`/`sed -i` 手动塞 `<script>` 时 `exit 2` 拦截并引导走官方插件注册通道；纯删除 `<script>` 或非 script 修改不误拦。
- `SKILL.md` 强制工作流补充「改动受管文件后必须升版本、重打包、官方重装、跑 `--check` 与 `--check-registered` 并重跑受影响真实验证」规则。

## 0.2.1 - 2026-12-23

- 新增第 0 条最高硬原则：后续所有插件建设一律注册为官方插件统一管理（`kimi.plugin.json` + 官方通道安装至 `managed/<id>` + `installed.json` 托管 + 官方设置可见可启停），明确禁止裸 Skill 目录冒充插件、仅 `desktop-dist` 硬编码 `<script>` 野路子形态、手改 `installed.json` 或 `kimi -p` 模型代装、全局 `config.toml` 放插件 Hook。
- 新增官方注册托管核验模块 `scripts/registration_check.py`（`KPK-REGISTERED-*` 规则）；`install-plugin.py` 新增 `--check-registered` 与 `--kimi-home`，`check.py` 新增 `--require-registered` 与 `--kimi-home` 作为交付硬门禁。

## 0.2.0 - 2026-12-23

- 项目与 Skill 更名为 `kimi-plugin-kit`（原 `kimi-plugin-ui`），工作区移至 `~/codeing/kimi-plugin-kit`，仓库根改为官方插件包根。
- 转为 Kimi Code 官方原生插件（`kimi.plugin.json`），在桌面「设置 → 插件」可见并支持官方开关启停。
- 三条双闸门 Hook 从全局 `config.toml` 迁入 manifest `hooks` 字段（官方开关关闭即停 Hook、开启即恢复），不再依赖全局配置；版本源统一为 `kimi.plugin.json.version`。
- 规范从纯 UI 扩展为九大工程维度：官方注册与 Manifest/Interface、官方安装与启停联动（DOM loader 生命周期 `KPK-LIFECYCLE` 与官方 `commands` 兜底入口）、目录打包、配置与用户数据隔离、版本发布、安全秘密保护、幂等降级与性能、质量门与自检命令、客户端升级复核。
- 校验器规则前缀统一为 `KPK-`（兼容旧 `@kpi-ui` 标记识别，新模板输出 `@kpk-ui`），新增 `kimi.plugin.json` 静态校验；新增 `scripts/install-plugin.py` 打包与源/安装一致性核验，新增官方斜杠命令 `/kimi-plugin-kit:doctor` 与 `/kimi-plugin-kit:check-ui`。

## 0.1.0 - 2026-12-23

- 初版 Kimi Code 插件 UI 官方对齐规范：五类表面契约（`left-entry`、`right-entry`、`session-info-entry`、`side-widget`、`full-page`）与官方 CSS 变量白名单。
- 灰阶单色图标硬规则：线性 SVG `stroke="currentColor"`，禁止彩色 stroke/fill 与品牌彩色按钮背景。
- 五套可运行模板（含 `full-page` 宿主 overlay 与 `web/` 页面及浅/暗 `tokens-bridge.css`）。
- 纯标准库契约校验器 `scripts/ui_contract.py` 与 CLI `scripts/check.py`（输出 `rule_id` / 问题 / 修法）。
- 三角色 Hook `hooks/ui_guard.py`：`record-skill`（仅成功加载写状态）、`pretool-edit`（双闸门 + 原生 Edit 等价预览 + 放行审计 sha256）、`pretool-bash`（受控 loader 窄覆写拦截）。
- 镜像部署脚本 `scripts/sync-skill.py`（真实目录非软链、`.kpi-managed.json` 防误覆盖、`--check` 一致性校验）与 unittest 测试套件。
