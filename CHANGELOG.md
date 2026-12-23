# Changelog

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
