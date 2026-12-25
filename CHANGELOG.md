# Changelog

## 0.8.3 - 2026-12-25

- 重写 `README.md` 为面向 GitHub 的「英文主文 + 顶部中文简介」展示版：加入 CI 徽章、五类模板速查表、两条入口路线、官方安装方式、命令/Skill/CLI、规则边界与开发 CI 说明，去掉易过时的硬编码版本号。
- 补齐 manifest 已声明的 MIT `LICENSE` 文件（随包分发）。

## 0.8.2 - 2026-12-25

- 新增 GitHub Actions CI（`.github/workflows/ci.yml`）：`push` 到 `main`、PR 与手动触发时在 `ubuntu-22.04` 的 Python 3.9/3.12 矩阵上跑全量 `unittest`、JS 语法检查、`check.py` 契约检查与打包 zip denylist/版本一致性校验。
- 新增 `.kpkignore` 排除 `.github/`，避免 CI 配置被对称打包器复制进官方安装包与 `managed` 目录。

## 0.8.1 - 2026-12-24

- 全库一致性与文档契约自查修订（无规则行为变更）：
  - 消除 `DESIGN.md` 与 `SKILL.md` 铁律四中关于 `teardown` 移除监听的泛化表述与左栏/整页常驻总线状态监听（脚本初始化单次注册、不在 `teardown` 移除）之间的自相矛盾，明确清理作用域。
  - 对齐 `classify_file` 与 `check_js_syntax` 的真实实现：补全文档中 `.cjs` 标记 loader、`.mjs` 目录/stem 归类、`loader` 上级目录与五类 kind 文件名识别描述；`check_js_syntax` `.js` module 复测条件按代码实际改为「script 失败即复测，module 通过即采纳」。
  - 补全官方 TUI `/plugins marketplace [<source>]` 子命令说明（与 `visual-spec.md` §7.5 一致）；在 `README.md`、`DESIGN.md` 补全 `lifecycle-harness.mjs` 的 `combo` 端到端模式用法与 `test_lifecycle_runtime.py` 对应测试说明。
  - 清理 `DESIGN.md` 残留的 `activation-mint`/`tvmint` 特定项目验收段为通用交付核验表述、补 §3.2/§3.3 间缺失空行；`README.md` 去掉骨架检查多余的 `--no-style` 与插件不存在的 MCP 能力表述。
  - 给 v0.1.0 历史文档 `docs/PLAN.md` 顶部加「历史归档 · 非现行规范」醒目声明（避免旧 `sync-skill.py`/`VERSION` 权威源/顶栏方案误导读者）；同步 `templates/plugin-package/locales/zh-CN.json` 的 `longDescription` 与骨架 manifest 一致。

## 0.8.0 - 2026-12-24

- 按用户决定回退并撤下「插件专属图标」整套规范与配套工具：删除 `KPK-MANIFEST-ICON` 检查规则（含 `interface`/`marketplace.json`/`iconUrl` 强校验与字节一致性检查）、`scripts/local-marketplace.py`、`scripts/marketplace_proxy.py`、图标生成测试与 fixture、`assets/icon.png` 与根 `marketplace.json` 要求，以及骨架 `templates/plugin-package` 中的图标资产与 `marketplace.json`。`SKILL.md`、`visual-spec.md`、`README.md`、`docs/DESIGN.md` 与多语言描述同步移除图标规范条款；本机已卸载对应 LaunchAgent 并撤销 `launchctl` 的 `KIMI_CODE_PLUGIN_MARKETPLACE_URL` 环境变量，恢复官方默认 marketplace 与本地目录安装模式。
- **保留**另一项优化不变：`full-page` 整页无顶部栏、占满左栏右侧空间、左栏入口点击 toggle 进出（`kpi-left-entry:toggle` / `kpi-fullpage:state` 双向同步 `.is-open` 与 `aria-pressed`、Esc 退出、单例 iframe）及对应 `KPK-PAGE-OVERLAY`/`KPK-CLICK` 规则与运行时测试。

## 0.7.0 - 2026-12-24

- 新增 `scripts/marketplace_proxy.py`（附 `tests/test_marketplace_proxy.py`），默认取代静态快照文件成为「本地插件专属图标在设置列表生效」的标准方式，**取消「图标与官方最新目录二选一」的限制**：
  - 本地只读代理只绑 `127.0.0.1`（默认 `17893`，被占则报错提示换端口），仅开放 `GET /marketplace.json`、`GET /healthz`（写方法一律 405），响应 `Cache-Control: no-store`；官方后端每次拉目录都会实时请求该回环地址。
  - 官方目录按 60s 内存 TTL 缓存 + 磁盘最近缓存兜底拉取官方在线 JSON（官方更新自动跟随；断网时回退最近缓存不空窗）；本地插件图标条目（图标 PNG base64 data URI）**每次现场读盘重算**，TTL 内改图也即时生效。支持在配置中追加多个 `--source-dir` 而不重启代理。
  - 为本地条目自动维护干净暂存安装源目录（对称 denylist、按内容指纹原子更新），避免官方复制 `.git`/`tests`/`build`。
  - 提供 `install`（写配置、安装 macOS LaunchAgent `RunAtLoad + KeepAlive` 常驻自启并健康检查、`launchctl setenv` 指向代理 URL、再跑官方 TUI 从代理 URL 安装使 `origin=marketplace`/`catalogId` 对齐）、`serve`（前台运行，供 LaunchAgent 调用）、`status`（只读状态）、`uninstall`（卸载 LaunchAgent 并撤销 `launchctl` 环境变量）。全程不手改 `installed.json`、不杀桌面进程。
  - `local-marketplace.py` 保留为静态快照/离线备选工具，`install_via_tui` 扩展支持直接安装 `http(s)://` marketplace URL。

## 0.6.0 - 2026-12-24

- 新增 `scripts/local-marketplace.py`（附 `tests/test_local_marketplace.py` 与真实官方 TUI 隔离环境 E2E 测试）：解决本地开发插件在桌面「设置 → 插件」列表只显示默认图标的问题。工具按当前 `assets/icon.png` 自动重生成并同步源与合并目录中的 `iconUrl`（杜绝改图忘同步），拉取官方公开 marketplace 目录（17 个官方条目原样保留）与本插件条目合成完整本地 `marketplace.json`，并把包内文件按对称 denylist 生成干净暂存源目录（避免官方全量复制把 `.git`/`tests`/`build` 拷进 `managed`）。
- 安装走官方 TUI `/plugins marketplace <json>`（内置 VT100 屏幕网格解析器与状态机，处理工作区信任弹窗、插件 `Trust and install` 弹窗、光标行对齐与括号粘贴防补全竞态，绝不手写 `installed.json`、不杀桌面进程），使官方 `PluginService` 写入 `origin: "marketplace"`、`catalogId` 并保留原 `enabled`；支持 `--set-launch-env` / `--unset-launch-env` / `--launch-env-status` 通过 `launchctl` 设置或撤销 `KIMI_CODE_PLUGIN_MARKETPLACE_URL`（下次 GUI 启动生效，卸载/恢复路径清晰）。文档同步更新生效路径规则与重启后恢复方法。

## 0.5.2 - 2026-12-24

- `KPK-MANIFEST-ICON` 新增**图标内容一致性硬检查**：当 `marketplace.json` 条目 `iconUrl` 为 `data:image/...;base64,...` 时，严格做 base64 解码并核对解码字节与包内图标文件（`assets/icon.png` 或 `kpk.config.json.icon` 指定文件）完全一致；base64 损坏或改图后 `iconUrl` 仍是旧图字节一律报 `error` 拦截，杜绝包内换了新图标而设置页仍显示旧图标。
- 将「图标在设置列表真实生效的安装路径」固化为交付规则：`SKILL.md` 强制写明 `data:` 图标同步重生成方法，以及要让设置列表显示专属图标必须经包含本插件条目 `iconUrl` 的 marketplace 目录安装（纯本地目录直装 `origin: custom` 在 1.8.0 设置列表仍显示官方默认图标），交付汇报必须如实说明本次采用的安装方式与图标实际生效状态。

## 0.5.1 - 2026-12-24

- 图标规范收紧为**模型生图 PNG**：`KPK-MANIFEST-ICON` 要求包内默认 `assets/icon.png`（或 `kpk.config.json.icon` 指定的 `./` 根内 `.png`）必须是生图模型（`generate_image` / `code-image-generation`）生成的 PNG，并实测 PNG 文件签名 + IHDR 头、尺寸 128–4096 像素、文件 ≥1024 字节；禁止手写 SVG、SVG 改名 `.png` 或缩略占位小图冒充。左栏入口内联 SVG 图标仍按原单色线性规范绘制（包图标与入口小图标区分）。
- 本工具包自身与 `templates/plugin-package` 骨架的图标均改为通过 `generate_image` 生成的真实 PNG（`1024x1024` 原图等比缩放为 256×256 随包分发，保留服务「AI生成」标识不裁切），`marketplace.json` 的 `iconUrl` 同步改为 `data:image/png;base64,...`。

## 0.5.0 - 2026-12-24

- 插件专属图标契约（`KPK-MANIFEST-ICON`，`error` 级）：禁止在 manifest 顶层或 `interface` 写官方不消费的 `icon`/`iconUrl`；要求包内提供专属图标文件（默认 `assets/icon.svg`/`assets/icon.png`，可用 `kpk.config.json.icon` 指定根内 `./` 路径）、源根 `marketplace.json` 含 `id == manifest.name` 的条目并配可直接加载的 `iconUrl`（`https://`、`http://127.0.0.1`/`localhost` 或 `data:image/` URI，禁相对路径；条目 `version` 省略由官方自动读源 manifest，避免镜像漂移）；有 `mcpServers` 时要求 `interface.mcpOverrides.<server>.iconUrl` 同步配置。如实写明 1.8.0 纯本地目录直装（无 marketplace catalog 条目）设置列表仍显示官方默认图标的边界。
- `full-page` 整页契约改为无顶部栏：overlay 占满左栏右缘到屏幕右/底全部空间（`position:fixed; top/right/bottom:0`、`getSidebarRight()` 同步 `style.left`、body `flex:1; min-height:0`），删除模板 44px 顶栏（标题、状态、「在独立窗口打开」「返回对话 (Esc)」按钮），保留 Esc 退出与单例 iframe 隐藏不销毁；`KPK-PAGE-OVERLAY` 同步改查无顶栏与占满几何，`KPK-CLICK` 对 `full-page` 接受 `kpi-left-entry:toggle` 监听。
- 左栏入口与整页双向联动：`left-entry` 点击切换并派发 `kpi-left-entry:toggle`（`{open, plugin}`），监听 `kpi-fullpage:state` 幂等同步 `.is-open` 与 `aria-pressed`（teardown 重挂后仍作用于新按钮）；`full-page` 监听本插件 `kpi-left-entry:toggle` 开关 overlay（受 `enabledNow` 门禁保护，禁用态拒绝打开并回传 `open:false`），在开关变化时回传 `kpi-fullpage:state`。配套扩充 `lifecycle-harness.mjs`（支持 `classList.toggle(c, force)`）与全量 unittest。
- 本工具包与 `templates/plugin-package` 骨架补齐 `assets/icon.svg` 与 `marketplace.json`，随包分发。

## 0.4.0 - 2026-12-24

- 合并 v0.3.1 与 v0.4.0 规划一次性交付（同一迭代只升一次版本）：明确官方原生能力路线（A）与官方托管 + DOM 增强路线（B），新增「存量适配默认保留用户产品入口与交互设计」硬纪律与 Hook 非安全沙箱的诚实边界。
- 打包与注册核验：废除自造正向目录白名单改为与官方全量复制语义兼容的对称 denylist（支持 `.kpkignore`，保留 `host`/`web`/`package.json`/`LICENSE*` 等），打包前私钥/秘密卫生扫描；`VERSION`/`CHANGELOG.md` 改为存在即校验一致；`commands` 兜底仅在含 DOM loader 时强制；新增 `kpk.config.json` `entryPayload` 三方载荷核验（`KPK-ENTRY-PAYLOAD`）；`--source-dir` 默认当前目录、路径统一 `KIMI_CODE_HOME`、消除未注册 `--check` 假绿与 `.prev-*` 残留；新增 `install-plugin.py --install` 官方 TUI pty 自动安装与安装后只读核验（绝不直接写 `installed.json`）。
- 检查器：支持插件目录一键检查与文件角色分类（`manifest`/`loader`/`page`/`script`/`css`），`.mjs` 纳入语法检查、后端脚本不再被误报 loader 规则；JS 语法改用 stdin 检查并支持 Electron 内置运行时回退，找不到运行时不再静默放行（`KPK-JS-RUNTIME`）；`KPK-LIFECYCLE` 支持箭头函数与 `setTimeout`/`clearTimeout`；动态拼接 SVG 尺寸不误报；规则区分 `error`/`style` 并支持精确规则号 `@kpk-style-exempt` 业务豁免；统一退出码 0/1/2；新增 `--session-id` 闸门 1 自证。
- 双闸门 Hook：闸门 1 提示改为命名空间全名并支持 `check.py --session-id` 自证（兼容 slash 激活无官方 Hook 事件的事实）、不再与 kit 补丁版本死绑、兼容旧状态文件，新增 `SessionEnd` `cleanup-session` 与 7 天过期清理、审计日志 5MB 有界轮转；闸门 2 与 `classify_file` 共用角色、覆盖漏写标记的 loader 文件、支持 `.mjs`；移除个人路径与特定项目硬编码，kit 模板不再自豁免；`desktop-dist/index.html` 防呆限定真实宿主路径并放行修改已有标签 `?v=` 参数、仅拦新增脚本 URL。
- 模板与测试基线：按真实 1.8.0 DOM `aside.side > div.col > .sidebar-actions`（`grid-column: 1 / -1`）修复 `left-entry` 模板位置与 teardown 父容器安全；五套 loader 统一 1.5s 查询超时、`plugin` 身份防串台与 20 次有界挂载重试、清理死代码 `timers`；骨架模板补齐 `VERSION`/`CHANGELOG.md` 并让 `session_start.py` 真正幂等拉起带 `plugin` 字段的 `/plugin-state`；生命周期测试 harness 升级并随包分发到 `testing/lifecycle-harness.mjs`。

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
