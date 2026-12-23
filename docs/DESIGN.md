# kimi-plugin-kit 设计文档

本文档是 `kimi-plugin-kit` 唯一权威设计文档，描述当前目标、约束、架构、接口、数据流、状态机与挂起项；逐版变更记录见 `CHANGELOG.md`。


## 0. 最高硬原则（第 0 条红线）：所有插件建设必须注册为官方插件统一管理（用户拍板）

- **适用一切插件**：凡在 Kimi Code 中新建、修改、适配或重构的插件——无论带左/右栏入口、会话详情入口、侧栏面板、整页 UI、MCP 服务、斜杠命令、Hook 或本地后台——都**必须**以官方 `kimi.plugin.json` 插件包交付，并**通过官方安装通道注册**到 `$KIMI_CODE_HOME/plugins/installed.json`、运行文件落在 `$KIMI_CODE_HOME/plugins/managed/<id>/`，在官方「设置 → 插件」中**可见且受官方开关控制启停**。该要求不是可选增强，而是交付的**前置硬门禁**。
- **明确禁止作为最终交付的形态**：
  1. 只把脚本放进 `~/.kimi-code/skills/<name>` 裸 Skill 目录就自称「插件已完成」；
  2. 只靠手改 `desktop-dist/index.html` 塞 `<script>` 标签运行、却没有官方 `kimi.plugin.json` 与 `installed.json` 托管登记的「野路子插件」（存量老插件的此类历史注入点只能在其既有维护/迁移语境处理，新建插件一律禁止）；
  3. 安装脚本直接手写/合并 `installed.json` 冒充官方安装（运行中桌面内存快照不会同步），或用 `kimi -p "/plugins install ..."` 让大模型自由代写脚本冒充安装；
  4. 插件 Hook 写进全局 `config.toml` 而不放进 manifest `hooks`（导致官方开关管不住插件 Hook）。
- **官方安装通道**：桌面「设置 → 插件 → 自定义（Custom）」本地路径安装（调用运行中桌面官方 `installPlugin`）或交互式 TUI `/plugins install <本地目录>`（官方 `Trust and install` 确认）。安装后用 `check.py <kimi.plugin.json> --require-registered`（或 `install-plugin.py --check-registered`）做**官方注册托管核验**，exit 0 才允许交付。
- **官方注册托管核验规则（`KPK-REGISTERED-*`）**：
  - `KPK-REGISTERED-ENTRY`：`installed.json` 中必须存在本插件 `id`（即 manifest `name`）的记录；
  - `KPK-REGISTERED-ROOT`：记录中的 `root` 解析后必须等于 `$KIMI_CODE_HOME/plugins/managed/<id>`（确保运行的是官方托管副本而非源码目录）；
  - `KPK-REGISTERED-ENABLED`：记录中 `enabled` 字段必须存在且为布尔值（官方开关语义）；
  - `KPK-REGISTERED-COMMANDS`：manifest 必须声明非空 `commands`（保证有受官方开关管理的官方斜杠命令入口）；
  - `KPK-REGISTERED-SYNC`：官方 `managed/<id>` 副本内的受管运行文件必须与交付源打包集完全一致（manifest 版本一致、哈希一致、无多余文件）。

## 1. 目标与范围

`kimi-plugin-kit` 是一个 **Kimi Code 官方原生插件**（id `kimi-plugin-kit`，中文显示名「Kimi 插件工程规范」），同时也是一个源码仓库（仓库根即插件包根）。它把原先只做「插件 UI 视觉统一」的规范扩展为覆盖 Kimi Code 插件全生命周期与工程质量的统一标准与工具链：

1. **九大工程规范维度**（见 §4）：
   - 官方注册与 Manifest / Interface 规范（让插件在官方「设置 → 插件」和 `/plugins` 可见、信息完整）。
   - 官方安装与「设置 → 插件」启停联动（Hook 走 manifest `hooks` 由官方开关原生启停；DOM 注入 loader 实现 `enabled` 感知与 `mount/teardown` 生命周期）。
   - 目录骨架与打包规范。
   - 配置卫生与用户数据隔离。
   - 版本与发布规范。
   - 安全与秘密保护。
   - 幂等、优雅降级与性能。
   - 质量门、自检命令与真机验收矩阵。
   - 客户端升级兼容巡检。
2. **五类 UI 视觉契约**（沿用并升级原五类）：`left-entry`、`right-entry`、`session-info-entry`、`side-widget`、`full-page`，全部对齐宿主官方组件与灰阶单色图标，并叠加 `KPK-LIFECYCLE` 启停生命周期规则。
3. **工具链**：
   - 官方插件包内 Skill：`skills/kimi-plugin-kit/SKILL.md`（在官方插件启用时对模型可用；插件被禁用时官方不发现该 Skill）。
   - 官方斜杠命令：`/kimi-plugin-kit:doctor`（安装与规范自检）、`/kimi-plugin-kit:check-ui <文件>`（先加载规范再跑检查器）。
   - 检查器：`scripts/check.py` + `scripts/ui_contract.py`（支持直接检查 `kimi.plugin.json`、loader `.js`、页面 `.html`、`.css`）。
   - 双闸门 Hook：`hooks/ui_guard.py`，通过本插件 `kimi.plugin.json` 的 `hooks` 字段声明——**不再写入全局 `~/.kimi-code/config.toml`**。用户在官方设置中关闭本插件开关时，官方 Hook 运行器自动移除本插件全部 Hook；打开开关时自动恢复。
   - 打包与一致性核验脚本：`scripts/install-plugin.py`（打包干净官方安装源目录 + `--check` 比对源与官方 `managed/<id>` 安装副本，不手改 `installed.json`）。

### 非目标与硬边界
- 本轮不改 `activation-mint` 与 KCM 的源码、版本与安装包，也不改 `desktop-dist/` 下插件注入文件；它们未满足的「官方开关启停 UI」问题写入规范供后续迁移执行。
- 不新建、不修改全局 `~/.kimi-code/AGENTS.md`。
- 不从页面或配置偷取 kap-server Bearer token、不劫持 `fetch`，不通过 `kimi -p "/plugins ..."` 让大模型代写安装脚本冒充官方安装器。
- 不在任何 Hook 或 UI loader 中手写伪造状态文件通过验收；所有端到端验收使用真实 Skill 调用与真实工具调用。
- 不自动执行 `git commit` / `git push`。

## 2. 命名、版本与运行环境

### 统一标识
- 插件 id / 包名：`kimi-plugin-kit`（`kimi.plugin.json` 的 `name`）。
- Skill frontmatter `name` 与目录：`kimi-plugin-kit`（`skills/kimi-plugin-kit/SKILL.md`）；插件内 Skill 由官方以限定名 `<plugin-id>:<skill-name>` 暴露（本机客户端 `0.42.0` 实测 Skill 列表显示与调用名为裸名 `kimi-plugin-kit`，已通过真实 `Skill(skill="kimi-plugin-kit")` 加载验证；`record-skill` 同时兼容 `<plugin>:<skill>` 形式）。
- 契约标记：新 JS 标记 `/* @kpk-ui kind=<kind> */`，HTML `<meta name="kpk-ui:kind" content="full-page">`。校验器**兼容识别旧 `@kpi-ui` / `kpi-ui:kind`** 以降低历史破坏，但所有模板与文档只写新标记。
- 校验规则 id 前缀统一 `KPK-`（取代旧 `KPI-`）。
- 环境变量前缀统一 `KPK_*`（取代 `KPI_UI_*`）：
  - `KPK_STATE_DIR`：Hook 状态与审计目录，默认 `~/.kimi-code/kpk-guard-state`。
  - `KPK_PLUGIN_ROOT`：覆盖 Hook 所属插件根（测试隔离用）。生产解析顺序：`KPK_PLUGIN_ROOT` → 官方注入的 `KIMI_PLUGIN_ROOT` → `Path(__file__).resolve().parents[1]`（`hooks/` 的上一级即插件根）。
  - `KPK_SOURCE_REPO_DIR`：源仓根，默认 `~/codeing/kimi-plugin-kit`，用于受控排除与闸门 1 源/安装版本漂移提示。
  - `KPK_NODE_BIN`：指定 node 可执行文件路径（可选）。
  - `install-plugin.py` 测试用 `KPK_MANAGED_DIR`（默认 `~/.kimi-code/plugins/managed/<manifest name>`）与 `KPK_BUILD_DIR`（默认 `<repo>/build/install-src`）。

### 版本规则
- **唯一权威版本源**：`kimi.plugin.json` 的 `version` 字段（SemVer，当前 `0.3.0`）。
- 镜像同步项：根 `VERSION` 文本文件（`0.3.0\n`）、`CHANGELOG.md` 首个版本标题 `## 0.3.0`。测试守护三者一致，且 `scripts/`、`hooks/` 源码不含硬编码版本字符串字面量；脚本运行时从 `kimi.plugin.json`（回退 `VERSION`）读取版本。
- 版本演进：`0.1.0` → `0.2.0`（官方插件化）→ `0.2.1`（强制全量官方注册红线与注册核验门禁）→ `0.2.2`（手动塞 `<script>` Hook 硬拦截与小尾巴清理）→ `0.3.0`（对齐官方桌面端 `1.8.0` 插件子系统新字段、静默失效检查器规则与 Hook/MCP 运行规范）。

### 运行环境约束
- Hook 与脚本运行时兼容系统默认 `/usr/bin/python3`（**Python 3.9.6**）：只用标准库，不用 `tomllib` 或 3.10+ 类型联合语法。
- 配置 `tomllib` 校验仅在运维脚本/一次性步骤中显式调用 `/Users/guochao/.local/bin/python3.12`。
- Node 查找顺序：`KPK_NODE_BIN` → `shutil.which("node")` → `~/codeing/node/bin/node` → `~/.local/bin/node`；全部缺失时跳过 `node --check` 并在 DESIGN 记录降级（不阻断其余静态检查）。

## 3. 官方注册、安装与启停架构（已从官方文档与客户端源码核实）

### 3.1 关键机制事实
- **官方插件管理**：`PluginService` 维护内存快照 `records`（`manager.records`），落盘在 `$KIMI_CODE_HOME/plugins/installed.json`（字段 `version: 1`、`plugins[]`；每项含 `id`、`root`、`source`、`origin`、`enabled`、`installedAt`、`updatedAt`、`originalSource` 等）。
  - **官方运行只认 `plugins/managed/<id>/` 副本**，改原始源码目录不重装不生效。
  - **`PluginService` 不通过文件监听热读外部改写的 `installed.json`**：直接外部写盘只改文件，运行中桌面内存快照不刷新，须官方 `reloadPlugins` 或重启进程。因此工具脚本**不直接改写 `installed.json`**，安装与更新走桌面官方「设置 → 插件 → 自定义（Custom）」本地路径安装弹窗 `AddPluginDialog`（源码确认占位提示支持 local directory path，提交调官方 `installPlugin`）。
  - 官方 `PluginService.installPlugin` 内部行为：解析 manifest → `copyPluginToManagedRoot`（失败回滚旧副本 `rollbackManagedPluginCopy`）→ `existing?.enabled ?? true` 保留既有启停状态 → 原子 `persist` `installed.json` → `reloadAndNotify`（更新内存快照并 `fireAsyncConcurrent` `onDidReload`）。
- **官方 `hooks` 随启停生效**：`enabledHooks()` 跳过 `!record.enabled` 或 `state !== "ok"` 的记录，输出 hook 时强制附加 `cwd: record.root` 与 `env: { KIMI_CODE_HOME, KIMI_PLUGIN_ROOT }`。`ExternalHooksRunnerService` 订阅 `plugins.onDidReload` 自动 `reloadSafe()` 重建 Hook 表。因此官方设置开关切换本插件后，**运行中的桌面进程内 Hook 立即按新集合执行，无需重启**（Skill/MCP/systemPrompt 目录缓存按官方文档在 `/plugins reload` 或新会话后完全收敛）。
- **官方 `interface` 展示**：基础字段 `displayName`、`shortDescription`、`longDescription`、`developerName`、`websiteURL`；多语言 `defaultLocale` + `locales: "./locales/"`（`<locale>.json` 提供平铺的 display 字段与 `skillOverrides`/`mcpOverrides`，`skillOverrides`/`mcpOverrides` 支持 `displayName`/`description`/`iconUrl`）。`skillOverrides` 的匹配 key 是**技能所在目录 basename**（如 `skills/foo/SKILL.md` 对应 `"foo"`），不是 `插件id:名`；locale 匹配顺序为：当前 locale 精确匹配 → 语言前缀（`zh`）匹配 → `defaultLocale` 同语言前缀匹配 → 同语言前缀字典序首个。官方不支持 UI 入口声明字段（`inject` 等报 info 诊断并忽略）。

### 3.1.1 客户端 `1.8.0` 源码复核（2026-12-23，包内版本 `kimi-code-app 1.8.0`）
- 本插件在 `1.8.0` 实跑验证：官方 Custom UI 安装、`enabled` 保留、Hook 随开关热启停、`cwd=插件根` 与 `KIMI_PLUGIN_ROOT`/`KIMI_CODE_HOME` 注入、`<script>` 手动注入硬拦截均正常；五类 UI 依赖的官方 19 个 CSS 变量与 `aside.side`/`.side-footer`/`.sit-link`/`.btn-new-chat`/`PanelLauncher` 锚点全部仍在。`name` 正则（`cBt`）、禁字段、Hook 四字段 strict 与 20 个事件枚举、`timeout` 1–600 与本检查器完全一致。
- **组织托管与用户插件区分**：`enabledHooks`/`enabledManagedHooks` 分开收集普通用户插件 Hook 与组织托管 Hook；组织策略 `policy.hooks` 支持 `disabled` 事件黑名单与 `allowManagedOnly: true`（为 true 时只运行组织托管 Hook，用户 manifest Hook 与全局 `config.toml` Hook 均被排除）。企业环境「插件开了但 Hook 不跑」需检查此策略。
- **单 MCP 服务开关与 `capabilities`**：`installed.json` 记录新增可选 `capabilities.mcpServers.<server>.enabled`（对应设置页单 MCP 开关，官方 `setPluginMcpServerEnabled` 持久化）。排查「插件启用但某个 MCP 工具未加载」时须同时检查插件 `enabled` 与该 server 子开关。更新安装期间官方有 `withMcpServersSuspended` 挂起机制保护 stdio MCP。
- **会话启动注入 `<plugin_session_start>`**：manifest 新字段 `sessionStart: { "skill": "<技能裸名>" }`（不得带 `<插件id>:` 前缀）。官方要求 `enabled && state === "ok"`，在会话中通过 reminder 服务注入 `<plugin_session_start plugin="..." skill="...">...</plugin_session_start>` 块，并在插件变更（install/update/enable/disable/remove/mcp-server）或技能目录变化时动态重算注入内容。找不到对应技能时官方只打 `warn` 日志（`plugin sessionStart skill not found`），**不报 error、不注入**。
- **Skill 发现与 `skillInstructions` / `rootSkillFallback`**：
  - `skillInstructions`（字符串）经 `pluginSkillRoots()` 传给技能目录，在本插件任意 Skill 渲染正文前以 `<plugin-instructions plugin="...">...</plugin-instructions>` 拼入，随官方开关启停、按需加载。
  - 未声明 `skills` 时官方**只回退根目录 `SKILL.md`**（`rootSkillFallback=true`，`scanMode="root-skill-only"` 只扫根 `SKILL.md`），**绝不自动扫描 `./skills/` 目录**。`rootSkillFallback` 是官方内部派生字段，手写在 manifest 里会被覆盖。`agents` 未声明时若存在 `./agents/` 目录则会自动采用。
  - Skill 的 `name` 取 frontmatter `name`（缺省取目录名），嵌套子技能按 `父名.子名` 组合。`skills`/`agents` 每个条目须以 `./` 开头、realpath 在插件根内且**必须是目录**（非目录仅报 warn 并跳过）。`commands` 条目可为目录或 `.md` 文件（目录递归扫描子目录，子目录命令名为相对路径如 `a/b`）；命令支持 `$ARGUMENTS` 替换（无占位但有参数时自动追加 `ARGUMENTS: ...`）。
- **Manifest 位置与符号链接**：官方同时识别根 `kimi.plugin.json`（优先）与 `.kimi-plugin/plugin.json`；两者同时存在时后者记入 `shadowedManifestPath`（被遮蔽）。git/压缩包子目录解析会拒绝一切指向源根之外的符号链接（`Plugin symlink ... escapes source root`）。`skills`/`agents` realpath 越界报 error；`commands`/`systemPromptPath`/`interface.locales`/`mcpServers.cwd` 越界报 warn 并忽略。`systemPrompt` 与 `systemPromptPath` 内容若同时存在会拼接生效（各 ≤32768 字节）。
- **MCP schema 与运行细节（`kV`）**：`transport` 可省略，有 `command` 自动推断 `stdio`、有 `url` 自动推断 `http`；`transport` 显式值限 `stdio`/`http`/`sse`。stdio 必须有非空 `command`（纯 PATH 名或 `./` 根内路径），`http`/`sse` 必须有合法 `url` 并支持 `auth:"oauth"`、`bearerTokenEnvVar`、`headers`（卸载插件时官方自动取消并清理 OAuth 授权凭据）。通用可选字段：`enabled`、`deferred`、`startupTimeoutMs`、`toolTimeoutMs`、`enabledTools`、`disabledTools`。stdio `command: "node"` 在 Electron 桌面端自动改写成内置运行时并设 `ELECTRON_RUN_AS_NODE=1`；默认 `cwd` 为插件根，`env` 自动附加 `KIMI_CODE_HOME`、`KIMI_PLUGIN_ROOT`（及受管 OAuth/身份环境变量）。MCP 解析失败官方只报 warn 并跳过该 server。
- **Hook 运行器退出码与输入输出（1.8.0 实测源码 `RSt`/`MSt`/`HSt`）**：
  - **只有两类动作触发 `action: block`**：进程 `exit 2`（取 stderr 为原因），或 `exit 0` 且 stdout 为合法 JSON 含 `hookSpecificOutput.permissionDecision === "deny"`（`permissionDecisionReason`/`reason`/`message` 为原因）。
  - **`exit 1` 等其他非零退出码与超时（默认 30s，`timeout` 默认 30、上限 600）均不拦截**，只记为 Hook 错误并 fail-open 放行（超时先 SIGTERM、100ms 后 SIGKILL）。
  - `exit 0` 非 deny 的 JSON 可提供 `additionalContext`（注入 `<hook_result>` 上下文）、`message`（UserPromptSubmit 上下文消息）、`updatedInput`（改写工具入参）、`updatedToolOutput`（替换工具输出）；`additionalContext` 仅在 `action != block`、未超时未出错且 `exitCode` 为 0/缺省时采纳。
  - Hook 去重 key 为 `cwd + "\0" + command`（同 cwd 同命令只执行一次）；`matcher` 用 `new RegExp(matcher).test(matcherValue)`，**非法正则 catch 后返回 false（静默永不匹配）**。stdin 字段经 camelCase→snake_case 转换（`tool_input`、`session_id` 等）并带 `hook_event_name`、`cwd`。
- **安装源与 Marketplace（1.8.0）**：
  - git 源支持 `#<ref>:<子目录>`、GitHub `/tree/<ref>/<子目录>`、GitLab `/-/tree/...` 及 SCP/ssh URL；本地目录安装（`local-path`）只认路径本身作为插件根，不支持子目录后缀，指到父目录会报错并列出检测到的子目录安装提示。压缩包扩展名识别 `.zip/.tar/.tgz/.gz/.bz2/.xz/.7z`。
  - `migrateFrom` 官方参数仅在市场安装路径透传（同次原子安装新 id 并删除旧 id 记录、继承 `enabled`/`installedAt`），非市场本地安装不透传，改名迁移仍按官方安装新 id + 卸载旧 id 处理。
  - Marketplace 目录 JSON 顶层读取可选字符串 `version`（`"2"` 兼容）与必需 `plugins` 数组；每项必需 `id`、`source`（兼容别名 `url`/`downloadUrl`），`type` 若写须为 `"plugin"`（兼容旧值 `"managed"`/`"guide"`）；`clients` 只取 `desktop`/`cli`（非法值静默过滤），`platforms` 接受 `macos`/`darwin`、`windows`/`win32`、`linux`、`cloud`（非空数组，非法值抛错，内部归一为 `darwin`/`win32` 等）。`zip-url` 条目若带 `sha256sum`（64 位 hex）则市场安装必须匹配校验；archive 缓存于 `plugins/cache/archives/`（总量上限 500MB）。

### 3.2 DOM 注入入口为什么必须做启停生命周期
桌面官方「设置 → 插件」开关只管官方注册的能力，无法直接删除被第三方安装脚本写进 `desktop-dist/index.html` 的静态 `<script src="/<ns>/loader.js">` 标签。因此规范要求：

1. 每个有左/右栏 DOM 注入入口的插件**必须同时声明至少一个官方 `commands` 斜杠命令**（受官方启停完全管理的兜底入口）。
2. 所有 loader JS 必须具备生命周期结构（静态 `KPK-LIFECYCLE` 检查 + 真机开关 E2E）：
   - **状态查询**：`isPluginEnabled`（或 `isEnabled`）函数通过配置的状态源查询官方启用态：
     - 首选：插件本地后端（只绑 `127.0.0.1`）的只读 `/plugin-state` 接口（后端读取 `$KIMI_CODE_HOME/plugins/installed.json` 中本插件 id 的 `enabled` 布尔值，只返回 `{"enabled": bool}`，不含任何 token 或私密数据）。示例见 `templates/plugin-package/host/plugin-state.mjs`。
     - 次选：若插件无本地后端，使用其打包/守护进程同步的本地状态文件或已授权的同源只读接口；在文档中如实写明检测延迟，**禁止通过 monkey-patch `fetch` 或翻 storage 偷取官方 Bearer token**。
     - 查询失败（接口超时/非 200）策略：不新挂载入口（避免禁用后还冒出来）；已挂载元素按「未知但保守不闪退」处理为保持现状但本轮不做新动作（模板把失败策略写为不新挂载、不触发报错循环），下一轮成功查询后再收敛。
   - **完整卸载 `teardown`**：移除已插入的侧栏按钮/小面板/分组节点（`.remove()` 或等效移除），隐藏 overlay（`style.display = 'none'`），停止全部定时器（`clearInterval`/`clearTimeout`）、移除 window/document 事件监听与 `MutationObserver` 断开。
   - **可重挂标记复位**：内部挂载状态（`window.__<ns>Mounted` 或闭包 `mounted`）在 `teardown` 中复位为 `false`，使再次启用时能干净重新挂载（区别于旧的「终身一次」守卫，模板采用 `window.__<ns>Boot` 防脚本重复执行 + `window.__<ns>Mounted` 表示当前挂载态的两级状态）。
   - **受控轮询**：每 4s 检查一次启用态，`document.hidden` 时不轮询（`visibilitychange` 回前台与 `window` `focus` 时立即补查）。

## 4. 九大工程规范（写入 Skill 正文与检查文档）

1. **官方注册与 Manifest / Interface**：`kimi.plugin.json` 放插件根（不混放 `.kimi-plugin/plugin.json`），必填 `name`（匹配官方正则、安装后等于 managed 目录名 `<id>`）、SemVer `version`；建议填齐 `description`、`license`、`author`、`homepage`、`interface.displayName`（中文友好名）、`shortDescription`、`defaultLocale`、`locales`、`skillOverrides`/`mcpOverrides`。严禁 `tools`/`apps`/`inject`/`configFile`/`config_file`/`bootstrap`，也不手写派生字段 `rootSkillFallback`。声明的 `./` 路径须在插件根内且存在（`skills`/`agents` 必须为目录，`commands` 必须为目录或 `.md` 文件）；有 `./skills/` 子目录却漏写 `skills` 声明视为违规；`sessionStart.skill` 须为裸技能名且能在声明的 `skills` 目录中找到；包内不得有越出插件根的符号链接。`mcpServers` 按推断/声明的 transport 校验 `command`/`cwd` 或 `url`；`hooks` 仅四字段、合法事件名、timeout 1–600；`systemPrompt` 与 `systemPromptPath` 各 ≤32KB。目标 `/plugins info <id>` 零 error 诊断。具体检查器规则对应：
   - `KPK-MANIFEST-PATH`（增补）：`skills`/`agents` 目标存在但不是目录；`commands` 目标存在但既不是目录也不是以 `.md` 结尾的文件。
   - `KPK-MANIFEST-SKILLS`（新增）：未声明 `skills` 字段，但插件根存在非空 `./skills/` 目录（官方不会自动扫描，会静默丢失全部子目录技能）。
   - `KPK-MANIFEST-SESSIONSTART`（新增）：`sessionStart` 非对象、`skill` 非非空字符串、`skill` 含 `:` 前缀，或在 `plugin_root` 已知且技能目录可扫描时 `skill` 不在本插件发现的技能裸名集合中（含 `父.子` 匹配容错）。
   - `KPK-MANIFEST-FIELD`（增补）：手写 `rootSkillFallback`（派生字段会被忽略）；同时存在 `kimi.plugin.json` 与 `.kimi-plugin/plugin.json`（后者被遮蔽）。
   - `KPK-MANIFEST-SYMLINK`（新增）：插件根内（跳过 `.git`）存在 realpath 指向插件根之外的符号链接。
   - `KPK-MANIFEST-MCP`（增补）：`transport` 非 `stdio/http/sse`；既无有效 `command` 也无有效 `url`；声明为 `stdio`（或无 `transport` 但有 `command`）时 `command` 为空/缺失；声明为 `http`/`sse` 时 `url` 非 `http(s)://` 合法 URL。
2. **官方安装与启停联动**：安装/更新走桌面「设置 → 插件 → 自定义」本地路径（或官方 TUI `/plugins install <本地路径或zip>`），运行只使用 `managed/<id>` 副本；插件 Hook 放 manifest `hooks` 不用全局 `config.toml`；DOM loader 满足 §3.2 生命周期 + 官方 `commands` 兜底入口。改 `config.toml`/`installed.json` 仅在无官方通道且用户知情同意时做备份+原子写，并说明需官方重载/重启。
3. **目录与打包**：标准骨架 `kimi.plugin.json`、`VERSION`、`CHANGELOG.md`、`skills/`、`commands/`、`agents/`（可选）、`hooks/`、`scripts/`、`host/` 或 `mcp/`（可选）、`web/`（可选）、`desktop/`（可选）、`locales/`、`references/`（可选）、`templates/`（可选）、`tests/`、`docs/`、`README.md`。打包安装源排除 `.git`、`.gitignore`、`build/`、`tests/`、`docs/`（文档可保留 README）、`__pycache__/`、`*.pyc`、`.DS_Store`、`*.log` 及一切本地数据/秘密文件；shell 脚本保留 `0755`。插件声明 `mcpServers` 本地可执行脚本须随包存在且有执行权限或经 `sh`/`node` 调用。
4. **配置卫生与数据隔离**：用户配置、台账、数据库放 `$KIMI_CODE_HOME/<plugin-data-dir>`（独立数据目录，严禁放进重装会被整体替换的 `plugins/managed/<id>/` 内），敏感目录 `0700`、敏感文件 `0600`。升级重装不得删除用户数据目录，不得覆盖用户在官方设置中的 `enabled:false` 选择。不另造与官方 `enabled` 冲突的「第二总开关」。密钥/token 不进聊天、日志、命令行参数、URL query、Git 或安装包。
5. **版本与发布**：`kimi.plugin.json.version` 权威，镜像文件同步，CHANGELOG 记录，SemVer 升版。支持官方安装源（本地目录、https zip URL、GitHub repo/tag/commit URL、marketplace JSON `version: "2"`，条目含 `id`/`source`/`displayName` 及可选 `clients`/`platforms`）。发布前核对源与安装产物版本一致。
6. **安全与权限最小化**：本地 HTTP 服务只绑 `127.0.0.1`（绝不绑 `0.0.0.0`），写操作校验 `Origin` 与防 CSRF token，限制请求体大小，文件路径防 `..` 穿越，响应设合理超时。MCP 工具最小声明、危险操作需确认；外部 HTTPS 请求设超时与证书校验。
7. **幂等、降级与性能**：脚本重复执行/重复注入不叠加 DOM 与定时器；重试有限次数+退避（默认 ≤20 次即停）；宿主 DOM 结构变化时查询为空即安全返回，不抛未捕获异常弄崩宿主；日志带 `[插件id]` 前缀且不输出秘密；loader 避免大体积同步阻塞；不可见页面降频轮询。
8. **质量门与可诊断性**：`check.py` 对 `kimi.plugin.json` 与全部 loader/web 文件全过；包内提供 doctor 自检（`/kimi-plugin-kit:doctor` 或自带 `doctor` 脚本）检查版本一致性、`installed.json` `enabled` 状态与 Hook/MCP 可用性。验收矩阵至少覆盖：官方设置可见与开关切换、卸载重装/升级保留数据与 `enabled:false`、浅深色与窄宽 UI 验收（按涉及表面类别逐项打勾）。
9. **客户端升级兼容复核**：客户端升级后重读 `desktop-dist` 官方 token 与 `.btn-new-chat`/`.pl`/`.sit-link` CSS、核对官方 `kimi.plugin.json` 支持字段与 `/plugins` 行为，更新桥接 CSS 与规范版本。

## 5. 插件包与仓库结构

仓库根即插件包根（`kimi.plugin.json` 在根目录）：

```
kimi-plugin-kit/                 # = ~/codeing/kimi-plugin-kit
├── kimi.plugin.json             # 唯一权威版本源 version=0.3.0；声明 skills/commands/hooks/interface/locales
├── VERSION                      # "0.3.0\n" 镜像
├── CHANGELOG.md                 # 顶条 ## 0.3.0
├── README.md
├── .gitignore                   # 忽略 build/、__pycache__/ 等
├── docs/
│   ├── DESIGN.md                # 本文档
│   └── PLAN.md                  # 母计划与 §11 本轮记录
├── locales/
│   ├── zh-CN.json
│   └── en-US.json
├── skills/
│   └── kimi-plugin-kit/
│       └── SKILL.md             # 插件内规范 Skill（name: kimi-plugin-kit）
├── commands/
│   ├── doctor.md                # /kimi-plugin-kit:doctor
│   └── check-ui.md              # /kimi-plugin-kit:check-ui <文件...>
├── references/
│   └── visual-spec.md           # UI 数值 + 官方注册启停参考
├── templates/
│   ├── left-entry/loader.js
│   ├── right-entry/loader.js
│   ├── session-info-entry/loader.js
│   ├── side-widget/loader.js
│   ├── full-page/{loader.js, web/index.html, web/tokens-bridge.css}
│   └── plugin-package/          # 标准插件包骨架模板（manifest/commands/locales/host 状态接口）
├── scripts/
│   ├── ui_contract.py           # UI + manifest 检查（KPK-* 规则）
│   ├── check.py                 # CLI（自动识别 kimi.plugin.json 与 JS/HTML/CSS）
│   └── install-plugin.py        # 打包 build/install-src + --check 比对源与 managed 安装副本
├── hooks/
│   └── ui_guard.py              # manifest hooks 调用的三角色 Hook
├── build/                       # 本地打包产物（gitignore，不随插件打包）
└── tests/                       # unittest（Python 3.9 标准库，KPK_* 环境隔离）
```

注意：`build/`、`tests/`、`docs/` 不进入 `install-plugin.py` 产出的干净安装源 `build/install-src`，也不被安装进 managed 副本；而 `skills/`、`references/`、`templates/`、`scripts/`、`hooks/`、`commands/`、`locales/`、`kimi.plugin.json`、`VERSION`、`CHANGELOG.md`、`README.md` 属于受管运行文件，源与 managed 必须哈希一致（`install-plugin.py --check` 比对）。

## 6. 双闸门 Hook 设计（manifest 驱动版）

### 6.1 manifest 中的声明（`kimi.plugin.json`）
三条 `hooks`（仅 `event`/`matcher`/`command`/`timeout` 四字段，`timeout=5`）：
- `PostToolUse` `matcher: "^Skill$"` → `python3 ./hooks/ui_guard.py record-skill`
- `PreToolUse` `matcher: "^(Edit|Write)$"` → `python3 ./hooks/ui_guard.py pretool-edit`
- `PreToolUse` `matcher: "^Bash$"` → `python3 ./hooks/ui_guard.py pretool-bash`

官方 Hook 运行器保证 `cwd` 为插件根并注入 `KIMI_PLUGIN_ROOT`。脚本内 `Path(__file__).resolve().parents[1]` 即为插件根，因此无论相对 `./hooks/ui_guard.py` 还是绝对路径调用都能准确定位同包的 `scripts/ui_contract.py` 与 `kimi.plugin.json`。

### 6.2 真实 stdin 与成功判定（沿用探针实测结论）
- `PostToolUse` 成功才有（Skill 失败走 `PostToolUseFailure` 带 `error`）；`tool_input` 为 `{"skill": "<调用名>", ...}`；成功 `tool_output` 字符串（含 `Skill "..." loaded inline` 等文本）。
- `record-skill` 期望 Skill 判定：读取插件根 `kimi.plugin.json` 的 `name`（`plugin_id`）与 `skills/*/SKILL.md` frontmatter 的 `name` 集合（`skill_names`），接受 `s` 满足 `s == plugin_id` 或 `s in skill_names` 或 `s` 以 `":" + name`（任一 `name ∈ skill_names ∪ {plugin_id}`）结尾。若安装后实测客户端传了其他精确字符串，按实测补充精确匹配并写入测试与 DESIGN。其余成功/失败判定同前（`error` 为空、`tool_response` 无错误、`tool_output` 非空且不含 `Tool execution failed`、非 `Error:` 开头）；仅成功时原子写状态 JSON（含 `session_id` 白字符安全文件名），恒 exit 0，失败不覆盖旧状态。

### 6.3 闸门 1 与闸门 2、预览算法
- **闸门 1**：读「当前 Hook 所属插件根」的 `kimi.plugin.json.version`（回退 `VERSION`）与 `<状态目录>/<safe_sid>.json`，要求 `skill == "kimi-plugin-kit"`（或记录里的 `plugin` 匹配当前插件 id）、`version` 与当前插件根版本一致。不一致 exit 2，stderr 指引先调用本插件 Skill（给出可复制的 `Skill(skill="<实测全名>")` 调用形式与插件 id）。若源仓 `kimi.plugin.json.version` 与当前插件根版本不一致，附加提示先重新打包并通过官方桌面「设置 → 插件」更新安装。
- **闸门 2**：对写入后完整预览文本跑 `check_text`（及 `.js` 的 `node --check`），违规一次列全（`KPK-*` rule_id + message + fix）。`Edit` 预览严格复刻客户端原生 `TextModel`（纯 CRLF 先转 LF 视图匹配/替换再物化回 CRLF；mixed/lf 原文；`old==new`、空 `old`、非字符串参数、严格 UTF-8 解码失败、count==0、count>1 且未 `replace_all` 时返回 None → Hook exit 0 不写审计，与原生必失败不写盘一一对应）。相对 `path` 按 `payload["cwd"]` 拼接后 `.resolve()`。
- **放行审计**：受控且双闸门全过才向 `<状态目录>/audit.jsonl` 追加一行 `{"session_id", "path", "action", "preview_sha256", "ts"}`。
- **受控判定**：显式新/旧标记（`@kpk-ui`、`@kpi-ui`、`kpk-ui:kind`、`kpi-ui:kind`）在 `.js`/`.html` 任意路径受控；插件上下文（向上 ≤8 层找到 `kimi.plugin.json` 或位于点名老插件目录内）下的 `desktop/` 子树 `.js` 与 `web/` 下 `index.html` 受控；有插件上下文且含 `aside.side` 或（`session-info`+`sit-link`）受控；KCM 指定 `src/` 文件受控；带标记的 `.css` 受控。`.md` 一律不受控；本插件源仓（`KPK_SOURCE_REPO_DIR` 默认 `~/codeing/kimi-plugin-kit`）与本插件所在插件根一律排除不受控。
- **`pretool-bash`**：窄拦重定向、`tee`、以及 `sed -i`（正确解析 `-e`/`--expression`/`-f` 独立与附着式参数、`-i` 空后缀）**全部文件操作数**中的受控 `desktop/loader*.js` 或含 `@kpk-ui`/`@kpi-ui` 标记文件：先查闸门 1（未过提示加载 Skill），已过也提示改用 `Edit`/`Write` 走预览检查。
- **fail-open 边界**：超时/崩溃/未预期异常 exit 0（轻量硬拦截而非绝对安全屏障，文档如实声明）。


### 启动页 `<script>` 手动注入 Hook 硬拦截（v0.2.2 新增）
- 规范红线升级为 Hook 强制拦截：凡目标路径为 `desktop-dist/index.html`（父目录名为 `desktop-dist`、文件名 `index.html`），在 `pretool-edit` 中对修改后的完整预览全文与原磁盘内容做多重集比较（`Counter`），只要**新增了任何 `<script ...>` 标签**（外部 `src` 或内联 `<script>` 都算新增）→ 直接 `exit 2` 拦截并说明禁止理由与官方插件注册安装指引。该规则**不受 Skill 是否已加载影响**（加载了本 Skill 也不允许靠手动塞 script 绕开官方插件托管）。纯删除标签或非新增 `<script>` 的修改放行，避免误伤正常维护。
- `pretool-bash` 同步窄拦：命令中同时出现目标 `desktop-dist/index.html`、`<script` 以及覆写手段（`>`/`>>` 重定向、`tee`、`sed -i`）时 `exit 2` 拦截；官方客户端自身升级或既有安装脚本内部构建不因此受影响（Hook 只处理匹配的 Bash 命令字符串）。其余构建/测试命令照常放行。

## 7. 打包与安装一致性（`scripts/install-plugin.py`）

- 校验 `kimi.plugin.json` 过 manifest 检查器、所有模板过检查器与 `node --check`、`version` 三处一致。
- 将运行所需受管文件集合（见 §5）复制到 `KPK_BUILD_DIR`（默认 `<repo>/build/install-src`）——**先清空并重建**该构建目录以保证镜像干净（构建目录是脚本专属产物目录，只清理此目录）；生成同版本 zip `<repo>/build/kimi-plugin-kit-<version>.zip` 作为可选 zip 安装源（zip 内顶层直接是 `kimi.plugin.json` 等文件）。
- `--check`：只读比较源受管文件集合与 `KPK_MANAGED_DIR`（默认 `~/.kimi-code/plugins/managed/<id>`）内文件哈希完全一致（源有而目标缺、目标多出受管目录中的非白名单文件、哈希不同、版本不同均判失败 exit 1；目标不存在 exit 1）。
- 安装动作本身由用户在桌面官方「设置 → 插件 → 自定义」粘贴 `<repo>/build/install-src`（本次由主 agent 用 `kimi-cu` 操作官方 UI）完成。卸载只需在官方设置移除 `kimi-plugin-kit`（官方仅移除安装记录，managed 副本与源码保留——脚本不会自动执行卸载以免删用户记录）。
- 回滚方案：
  - 配置回滚：本轮迁移已从 `config.toml` 移除旧 3 条全局 Hook（备份 `config.toml.bak-kpk-migrate-*`，另有前次 `config.toml.bak-kpi-final-*`）。
  - 旧纯 Skill 恢复：旧 `~/.kimi-code/skills/kimi-plugin-ui` 删除前已打 tar 包存于 `~/.kimi-code/kpk-rollback/`，解压回 `~/.kimi-code/skills/` 即可恢复旧 Skill 文件（若需旧 Hook 另需从配置备份恢复对应 3 条 Hook，但新版本不建议混用）。
  - 新插件停用/卸载：在官方「设置 → 插件」关闭开关即停用全部 Hook 与 Skill；官方移除插件即移除安装记录（不自动删源码与回滚归档）。

## 8. 测试策略与验收矩阵

- 全部单测用 `unittest`（Python 3.9）并在 `tempfile` + `KPK_STATE_DIR`、`KPK_PLUGIN_ROOT`、`KPK_MANAGED_DIR`、`KPK_SOURCE_REPO_DIR` 隔离运行，绝不污染真实 `~/.kimi-code`。
- 覆盖：v0.3.0 新增 `ManifestV030RulesTests` 验证漏声明 `skills` 目录、路径非目录/非 `.md`、`sessionStart` 结构/前缀/嵌套 `父.子` 组合名与裸名/大小写/无 frontmatter 目录名回退/根 `SKILL.md` 回退与技能名存在性、手写 `rootSkillFallback`、双 manifest 遮蔽与 `.kimi-plugin/plugin.json` 在 `check.py` 下的根目录定位、包内越界与根内符号链接、MCP transport/url/command 组合（含 `transport` 非字符串与 null）正负例；`AltManifestRegistrationTests` 用隔离 `KIMI_CODE_HOME` 验证仅 `.kimi-plugin/plugin.json` 插件过 `--require-registered`（`find_manifest_path` 回退且 `collect_expected` 纳入 alt manifest）；五类模板与新 `plugin-package` 模板自测过 `check_text`/`check_manifest` 与 `node --check`；`tests/lifecycle-harness.mjs` + `test_lifecycle_runtime.py` 在 Node 模拟 DOM + 可控慢 Promise/定时器环境中对五套 loader 做真实启停运行时验证（覆盖陈旧迟到 Promise 竞态、禁用后重试不挂载、禁用后公开 Open 不生效、多轮启停 DOM/监听不泄漏）；`KPK-LIFECYCLE` 缺项负例；manifest 全部 `KPK-MANIFEST-*` 正负例（非法 name、非 SemVer、禁字段、逃逸 `./../`、绝对路径 mcp cwd、非法 hook event/多字段/超 600 timeout、超 32KB systemPrompt、非 SemVer 镜像不符）；`record-skill` 动态匹配插件全名与失败保护；CRLF Edit 预览/拦截/哈希一致；sed 多文件与附着式 `-e`；`color-mix` 与完整命名色；安装脚本打包排除与 `--check`；版本权威源一致性。
- 真机验收（主 agent 用 `kimi-cu` 操作官方 UI + 真实 `kimi -p` + 当前桌面会话）：
  - 官方设置「设置 → 插件」列表出现本插件中文显示名与开关截图。
  - E1 开启时新会话未加载 Skill 写受控文件被闸门 1 拦；E2 开启时真实加载 Skill 后违规写被闸门 2 拦、合规写放行 sha256 一致。
  - E3 官方设置关掉开关（核对 `installed.json.enabled == false`）→ 新 `kimi -p` 会话写受控文件不被本 Hook 拦、无状态写入；E4 重新打开开关 → 新会话再次被拦。
  - E5 **同一运行中桌面会话（本会话，不重启不换 session）**：开状态测违规 Edit 被拦 → 关开关后本会话 Write 直接落盘且无审计 → 再开开关后本会话违规写再次 exit 2 被拦，全程不写手工状态文件。
