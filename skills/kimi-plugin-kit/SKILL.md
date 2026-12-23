---
name: kimi-plugin-kit
description: Kimi Code 插件工程规范与官方对齐 UI 工具包。所有插件建设必须注册为官方插件统一管理。规范插件官方注册（kimi.plugin.json）、在「设置 → 插件」可见与启停联动、DOM 注入入口生命周期、五类官方对齐 UI（左栏/右栏/会话详情/侧栏小面板/整页）与单色图标、目录打包、配置与用户数据隔离、SemVer 版本发布、本地安全与质量门自检。
whenToUse: 当开发、新建、修改、打包、安装、审查或排查 Kimi Code 插件时使用，覆盖触发词：Kimi Code 插件开发、插件注册、kimi.plugin.json、manifest、官方设置插件列表、设置里插件开关、插件启停、/plugins、plugin lifecycle、卸载重装、插件打包、marketplace.json、插件 Hook、Hook 拦截退出码 exit 2、插件 MCP、MCP 独立开关、sessionStart、skillInstructions、插件斜杠命令 commands、左侧栏入口、右侧栏入口、PanelLauncher、会话详情入口、session-info、侧栏常驻小面板、side-widget、插件整页、full-page、loader.js、sidebar、aside.side、SVG 图标颜色统一、官方 CSS 变量对齐。
disableModelInvocation: false
---

# Kimi Code 插件工程规范与官方对齐 UI 工具包

凡新建、修改、打包、安装、审查或排查 Kimi Code 插件（包括插件界面入口、`kimi.plugin.json` 清单、官方设置里的插件启停、打包分发与安全配置），都必须遵循本 Skill。本 Skill 随官方插件 `kimi-plugin-kit` 一起安装（默认插件根目录为 `~/.kimi-code/plugins/managed/kimi-plugin-kit`，下文用 `<插件根>` 指代；本 Skill 的目录是其下的 `skills/kimi-plugin-kit`）。

工具与资料位置（相对 `<插件根>`）：
- 检查器：`<插件根>/scripts/check.py`（检查 `kimi.plugin.json`、`.js`、`.html`、`.css`）。
- 五类官方对齐 UI 模板：`<插件根>/templates/{left-entry,right-entry,session-info-entry,side-widget,full-page}/`。
- 官方插件包骨架模板（含 manifest、`commands`、多语言、本地只读启停状态接口）：`<插件根>/templates/plugin-package/`。
- UI 精确官方数值与选择器：`${KIMI_SKILL_DIR}/../../references/visual-spec.md`（或直接用绝对路径 `<插件根>/references/visual-spec.md`）。


## 0. 最高硬前提（第 0 条红线）：后续所有插件建设一律注册为官方插件统一管理

**这是不可选、不可绕过的交付硬门槛（用户拍板）**：凡在 Kimi Code 中新建、修改、适配、重构或修复的插件——无论它带左/右栏入口、会话详情入口、侧栏面板、整页界面、MCP 服务、斜杠命令、Hook 还是本地后台服务——都**必须**：

1. **是官方 `kimi.plugin.json` 插件包**：有合法 `name`、`version`、`description`、`license`、`interface.displayName` 等（规则见第 1.1 节）。
2. **通过官方安装通道注册为官方托管插件**：文件位于 `$KIMI_CODE_HOME/plugins/managed/<id>/`，记录写入 `$KIMI_CODE_HOME/plugins/installed.json`，在官方「设置 → 插件」列表中**可见**且由**官方开关**启停。
3. **交付前必须过官方注册托管核验（exit 0 才算完成）**：
   ```bash
   python3 <本规范插件根>/scripts/check.py <目标插件的 kimi.plugin.json> --require-registered
   ```
   核验项（`KPK-REGISTERED-*`）覆盖：已写入官方 `installed.json`、运行 `root` 在官方 `managed/<id>` 下、`enabled` 为布尔开关字段、manifest 声明了 `commands` 官方兜底入口、`managed` 副本文件与交付源完全一致。

**严禁作为最终交付形态**：
- 只放一个 `~/.kimi-code/skills/<名字>/` 裸 Skill 目录就当作「插件做完了」（裸 Skill 不是官方插件，官方设置里看不到也不能启停）；
- 手动往 `desktop-dist/index.html` 塞 `<script>` 标签建「野路子插件」（存量老插件的历史注入点只能在其既有维护语境处理，新建插件一律禁止；老插件迁移时也必须升级成官方注册形态）。**Hook 已硬拦截此行为**：用 `Edit`/`Write` 向 `desktop-dist/index.html` 新增任何 `<script>` 标签（即使已加载本 Skill 也不豁免）或用 Bash 重定向/`tee`/`sed -i` 塞 `<script>`，都会直接被 `exit 2` 拦下；
- 用脚本手写/合并 `installed.json` 冒充官方安装（运行中的桌面 `PluginService` 有内存快照不会热读），或用 `kimi -p "/plugins install ..."` 让模型自由写脚本代装；
- 把插件自己的 Hook 写进全局 `config.toml` 而不是 manifest `hooks`（官方开关管不到 `config.toml` 里的 Hook）。

**唯一推荐的官方安装方式**：打包出干净安装目录（`install-plugin.py` 产物）后，走桌面「设置 → 插件 → 自定义」输入本地路径点安装（运行中桌面立即生效），或在交互式终端 TUI 中执行 `/plugins install <打包目录>` 并在确认弹窗选 `Trust and install`。官方重装会保留用户原来的 `enabled` 开关选择。

## 1. 九大工程规范（做插件必须逐项过一遍）

### 1. 官方注册与 Manifest / Interface
- 插件根必须有 `kimi.plugin.json`（优先级高于 `.kimi-plugin/plugin.json`）。**不要同时放两份 manifest**：根文件生效、`.kimi-plugin/plugin.json` 会被遮蔽（`shadowedManifestPath`），容易改错文件。`name` 是官方插件 id，必须匹配 `[A-Za-z0-9_-]+(\.[A-Za-z0-9_-]+)*(@[A-Za-z0-9_-]+)?`，安装后在 `managed/<id>` 下的目录名应与 id 一致。
- `version` 用语义化版本 SemVer；`description`、`license`、`interface.displayName`（中文友好显示名）、`interface.shortDescription` 非空。给用户看的名字走 `interface.displayName`，不要把生硬的英文 id 直接摆在设置页。
- 多语言用 `interface.defaultLocale`（如 `zh-CN`）+ `interface.locales: "./locales/"`（每个 `<locale>.json` 提供平铺的 `displayName`/`shortDescription`/`longDescription`/`mcpOverrides`/`skillOverrides` 等）。展示名覆盖 `interface.skillOverrides` / `interface.mcpOverrides` 不改变调用名：
  - `skillOverrides` 的 key 是**技能所在目录名（basename）**（例如 `skills/foo/SKILL.md` 对应 key `"foo"`），不是 `插件id:foo`；`mcpOverrides` 的 key 是 `mcpServers` 里的服务名。两者条目都支持 `displayName`、`description`、`iconUrl`。
  - locale 文件匹配顺序：当前界面 locale 精确匹配 → 语言前缀（如 `zh`）→ `defaultLocale` 同语言前缀 → 同语言前缀字典序第一个。
- **严禁写官方忽略并报诊断的字段**：`tools`、`apps`、`inject`、`configFile`、`config_file`、`bootstrap`。也不要手写 `rootSkillFallback`（它是官方根据根 `SKILL.md` 自动派生的内部字段，手写会被覆盖）。自造额外字段官方不会消费。
- **路径声明硬规则（`./` 开头、realpath 不越出插件根、目标存在）**：
  - `skills`（目录）与 `agents`（目录）：目标**必须是目录**。官方对非目录只报 warn 并跳过。
  - **有 `./skills/` 子目录就必须显式声明 `"skills": "./skills/"`**（缺失时检查器报 `KPK-MANIFEST-SKILLS`）：官方在 `skills` 未声明时**只回退根目录 `SKILL.md`**（此时自动置 `root-skill-only` 模式只扫根那一个），**绝不自动扫描 `./skills/` 目录**！而 `agents` 未声明时若存在 `./agents/` 目录会自动采用。
  - `commands`：可指向目录（支持多级子目录，如 `a/b.md` 的命令名为 `a/b`）或单个以 `.md` 结尾的文件；其他文件类型官方只报 warn 并忽略。命令 `.md` frontmatter 支持 `name`（覆盖默认命令名）、`description`；正文支持 `$ARGUMENTS` 占位符（未写占位但传了参数会自动在末尾追加 `ARGUMENTS: ...`）。
  - `systemPromptPath` 必须是根内 `./` 文件；`interface.locales` 必须是根内 `./` 目录，且每个 `<locale>.json` 至少含一个官方支持的展示字段。包内**严禁指向插件根之外的符号链接**（`KPK-MANIFEST-SYMLINK`）。
- **新增官方字段（1.8.0 已源码核实）**：
  - `skillInstructions`（字符串）：本插件**任意一个 Skill 被调用时**，官方自动把这段文字包成 `<plugin-instructions>` 拼在该技能正文前面。它随官方开关启停、按需加载不占常驻提示词，适合放本插件所有技能共享的使用约束（如检查器命令、红线提醒）。推荐优先于常驻 `systemPrompt` 使用。
  - `sessionStart`（对象 `{"skill": "<技能裸名>"}`）：让官方通过 reminder 机制把指定 Skill 正文以 `<plugin_session_start>` 块自动注入会话；插件安装/更新/启停变化时会触发内容重算刷新（工具与主提示词快照仍按官方提示在 `/new` 或 `/reload` 后完全收敛）。**硬坑**：`skill` 必须写**技能裸名**（不带 `插件id:` 前缀），且该技能必须真实存在于本插件声明的 `skills` 目录里——写错名字官方只在后台日志写一条 warn，**不报错也不注入**（检查器 `KPK-MANIFEST-SESSIONSTART` 会拦）。注意它会把技能全文注入会话，**只给真正需要常驻注入的规范/强约束插件使用，普通插件不要乱开**。
  - `systemPrompt`（字符串）与 `systemPromptPath`（文件）：**各自** ≤32768 字节；两者同时存在时官方会拼接后注入，控制总量精简。`systemPrompt` 常驻每个会话，谨慎使用。
- **MCP `mcpServers` 规范（1.8.0 源码核实）**：
  - `transport` 可省略（有 `command` 自动判为 `stdio`，有 `url` 自动判为 `http`）；显式写 `transport` 只能是 `stdio`、`http`、`sse` 三者之一。
  - `stdio`：必须有非空 `command`（只能是 PATH 纯命令名或 `./` 根内脚本，禁止 `bin/x` 或绝对路径），`cwd` 若写须为根内 `./` 路径。实用细节：桌面端 `command: "node"` 官方会自动改用客户端自带运行时（加 `ELECTRON_RUN_AS_NODE=1`，不依赖用户 PATH 有 node）；默认 `cwd` 为插件根，`env` 自动带 `KIMI_CODE_HOME`、`KIMI_PLUGIN_ROOT`。
  - `http`/`sse`：必须有合法 `http://` 或 `https://` 的 `url`；支持 `headers`、`auth: "oauth"`、`bearerTokenEnvVar`（声明 `oauth` 的服务在卸载插件时官方会自动取消授权并清理 OAuth 凭据，不要自己把 token 硬编码进 manifest）。本机回环服务用 `http://127.0.0.1:端口/...`。
  - 通用可选字段：`enabled`、`deferred`、`startupTimeoutMs`、`toolTimeoutMs`、`enabledTools`、`disabledTools`。**MCP 解析或校验失败官方只报 warn 并跳过该 server**，不会报 error 阻断安装，所以必须跑本检查器兜住（`KPK-MANIFEST-MCP`）。
- `hooks` 每项只允许 `event`、`matcher`、`command`、`timeout` 四个键；`event` 必须是官方 20 个合法事件名之一，`timeout` 为 1–600 整数秒。验收标准之一：`/plugins info <id>`（或设置页详情）无 error 级诊断——但**注意大量配置错误（hooks 条目非法、MCP 配置非法、skills 非目录、sessionStart 技能不存在）官方只报 warn 甚至只写日志，不会显示为 error**，所以「`/plugins info` 没报错」不等于合规，必须跑本检查器 `python3 <插件根>/scripts/check.py <目标插件>/kimi.plugin.json` 并 exit 0。

### 2. 官方安装与「设置 → 插件」启停联动（重点硬规范）
- **官方可见可启停的前提**：插件经官方通道安装——桌面「设置 → 插件 → 自定义（Custom）」弹窗输入本地目录路径（该输入框明确支持 https zip URL、GitHub 仓库 URL 或本地目录路径）或官方 TUI 的 `/plugins install <本地路径或URL>`，由官方 `installPlugin` 复制到 `~/.kimi-code/plugins/managed/<id>/` 并登记 `~/.kimi-code/plugins/installed.json`。
- **铁律一：CLI 和桌面只运行 managed 副本**。只改源码目录不重装，线上不会变。安装/更新后用 `python3 <工具包>/scripts/install-plugin.py --check`（对打包源）或核对源与 `managed/<id>` 文件哈希确认已生效。
- **铁律二：不要手改 `installed.json` 当热安装**。运行中的桌面 `PluginService` 有内存快照且不监视 `installed.json`；脚本直写磁盘不会让运行中的桌面立即识别。优先走官方 UI 安装或 TUI 官方 `/plugins` 命令。也不建议用 `kimi -p "/plugins install ..."` 去装插件——`-p` 下该文本会被当成自然语言交给模型自由发挥，不是官方安装器。
- **铁律三：插件自带的 Hook 写进 manifest 的 `hooks`，不要往全局 `config.toml` 塞**。manifest 里的 `hooks` 只在插件启用且状态 `ok` 时运行（客户端自动带 `cwd` 为插件根、`KIMI_PLUGIN_ROOT`/`KIMI_CODE_HOME` 环境变量，stdin JSON 字段为 snake_case 如 `tool_input`、`session_id`、`hook_event_name`）。这样在「设置 → 插件」关掉本插件开关，Hook 就会被官方自动停用（运行中进程内也会自动刷新 Hook 集合）；打开开关即恢复。
  - **Hook 拦截退出码红线（极重要，写错等于没拦）**：
    - 只有 **`exit 2`**（stderr 文本作为拦截理由）或 **`exit 0` 且 stdout 输出合法 JSON `{"hookSpecificOutput":{"permissionDecision":"deny","permissionDecisionReason":"拦截原因"}}`** 才会真正触发官方拦截（`action: block`）。
    - **`exit 1` 或其他非零退出码（3、127 等）不会拦截！** 官方把它们当作 Hook 执行出错记录到日志，然后 fail-open 放行。超时同样 fail-open 放行（默认超时 **30 秒**，manifest `timeout` 可设 1–600；超时先 SIGTERM、100ms 后 SIGKILL）。写 Hook 脚本时放行就明确 `sys.exit(0)`/`exit 0`，拦截就明确 `exit 2`，绝不用 `exit 1` 或裸抛异常表达拦截。
    - `exit 0` 时 stdout 若输出 JSON，只识别 `{"message": "...", "hookSpecificOutput": {...}}` 结构：`hookSpecificOutput` 内可放 `additionalContext`（注入 `<hook_result>` 上下文给模型）、`updatedInput`（对象，改写工具入参）、`updatedToolOutput`（字符串或内容块数组，替换工具输出）、`message`。非拦截状态下想被采纳，必须 `exit 0` 且未超时未出错；stdout 不是合法 JSON 时按普通退出码 0 处理。
    - `matcher` 是 JS `new RegExp(matcher)` 字符串：**正则语法写错不会报错，而是永远匹配不到（静默失效）**，交付前用 node 实测一次自己的 matcher。官方按 `(cwd, command)` 去重——同 cwd 下完全相同 command 的 Hook 只执行一次，不要写两条一模一样的 Hook。
    - 企业/组织策略可能通过 `policy.hooks.allowManagedOnly: true` 或事件 `disabled` 黑名单屏蔽用户插件 Hook。在企业电脑上排查「插件开着但 Hook 不跑」时需知道这一点。
- **铁律四：DOM 注入的左/右栏入口必须有「官方启停生命周期」**。官方开关管得住 manifest 的 `hooks`/`mcpServers`/`skills`/`commands`/`agents`/`systemPrompt`，但**管不住硬编码写进 `desktop-dist/index.html` 的 `<script src="...">` 标签**。因此任何 loader 注入都必须：
  1. 有两级守卫：`window.__<ns>Boot` 防脚本重复执行 + 当前挂载状态 `mounted` / `window.__<ns>Mounted` 表示「现在是否挂着」。
  2. 有 `isPluginEnabled()` 查询官方启用态，有 `teardown()` 完整清理：移除已挂载 DOM（按钮/面板/分组）、隐藏并关闭 overlay（`style.display='none'`）、`clearInterval`/`clearTimeout` 清掉全部定时器、移除 window/document 监听、断开 `MutationObserver`，并把挂载状态复位为 `false`（保证下次开启能重新干净挂载）。
  3. 有受控轮询与前台触发：每 4s 查一次启用态，`document.hidden` 时不轮询，`visibilitychange` 回前台与 `focus` 时立即补查；启用态为 true 且未挂载时才 `mount`，为 false 且已挂载时执行 `teardown`。定时器句柄统一收进数组统一管理。
  4. **查询启用态的安全方式（禁止偷 token）**：官方页面 API 的 Bearer token 保存在闭包内存里，**严禁** monkey-patch `fetch`/`XMLHttpRequest` 或翻 storage 去偷 token。首选做法：插件本地后端只绑 `127.0.0.1` 起一个只读接口（如 `/plugin-state`）读 `$KIMI_CODE_HOME/plugins/installed.json` 里本插件的 `enabled` 并只返回 `{"enabled": true|false}`（非敏感布尔值可设 `Access-Control-Allow-Origin: *` 供页面读取；参考模板 `templates/plugin-package/host/plugin-state.mjs`）。接口不可达时默认不新挂载（避免禁用后残留新按钮），不弹错刷屏。
- **铁律五：必须提供官方 `commands` 斜杠命令兜底入口**。每个有左/右栏 DOM 注入入口的插件，在 `kimi.plugin.json` 声明 `commands: "./commands/"` 并提供至少一个 `.md` 命令文件（调用名为 `/<插件id>:<命令名>`）。官方斜杠命令随官方开关自动启停，即使侧栏注入异常或被用户禁用，用户仍有官方受控入口。

### 3. 目录骨架与打包规范
- 推荐骨架：`kimi.plugin.json`、`VERSION`/`CHANGELOG.md`/`README.md`（或版本集中在 manifest）、`skills/<skill>/SKILL.md`（配显式 `"skills": "./skills/"`）、`commands/*.md`、`agents/*.md`（可选）、`hooks/`、`scripts/`、`host/`（本地后端可选）、`web/`（页面可选）、`desktop/`（loader 可选）、`locales/`、`tests/`。
- 打包安装源/发布 zip 排除：`.git`、`.gitignore`、`build/`、`tests/`、`__pycache__/`、`*.pyc`、`.DS_Store`、`*.log`、临时文件与一切密钥/本地数据文件。官方 `copyPluginToManagedRoot` 有自己的复制规则，自带干净打包目录安装最可控。
- **符号链接红线**：包内不得有解析后指向插件根之外的符号链接（官方安装 git/子目录源会直接拒绝 `escapes source root`；用本检查器 `KPK-MANIFEST-SYMLINK` 检查）。包内普通内部软链也尽量少用，优先放真实文件，避免打包或跨机拷贝时语义漂移。
- shell 脚本保留 `0755` 权限；MCP `command` 若直接指向 `./` 脚本文件须存在且可执行（或经 `sh`/`python3`/`node` 解释器调用）。

### 4. 配置卫生与用户数据隔离
- 用户配置、台账、数据库、缓存写到 `$KIMI_CODE_HOME` 下**独立的插件数据目录**（如 `~/.kimi-code/<插件id>/` 或 `~/.kimi-code/<用途>/`），**绝不放在会被重装整体替换的 `plugins/managed/<id>/` 安装目录里**。
- 含秘密或私有数据的目录权限 `0700`、文件 `0600`。重装/升级不删用户数据目录，且**必须保留用户在官方设置里的 `enabled: false` 选择**（不要重装一次就偷偷改回 `true`）。
- 不另造与官方 `enabled` 平级打架的「私有总开关」（产品内细粒度功能开关可以有，但总启停以官方开关为准）。
- 改动 `config.toml` 等全局配置必须先备份、原子写、保留无关配置项与文件权限，并核对 `tomllib`（Python 3.12）。

### 5. 版本与发布规范
- 版本号 SemVer（如 `1.2.0`），指定唯一权威源（推荐 `kimi.plugin.json.version`），所有镜像（`package.json`、锁文件、界面/代码 fallback 常量、`VERSION`、`CHANGELOG.md` 顶部条目）同步一致，交付前读实际 `managed` 安装产物版本核对。
- 支持官方安装源（1.8.0 核实）：
  - 本地目录：**必须直接指向含 `kimi.plugin.json` 的插件根目录的绝对路径**（本地路径不支持子目录后缀；指到父仓库根会报错并提示你检测到的子目录位置）。
  - zip/归档 URL：支持 `.zip`、`.tar`、`.tgz`、`.gz`、`.bz2`、`.xz`、`.7z` 扩展名识别。
  - Git / GitHub / GitLab 仓库（支持单仓库多插件的子目录安装）：`https://github.com/<owner>/<repo>`（根目录安装）、GitHub `/tree/<ref>/<子目录>`、`/releases/tag/<tag>`、`/commit/<sha>`、`.git` 结尾 git URL 带 `#<ref>:<子目录>`（如 `https://github.com/o/r.git#v1.0.0:plugins/foo`）、GitLab `/-/tree/<ref>/<子目录>`、ssh/`git@` SCP 地址带 `#ref:子目录`。子目录必须是不含 `..`、非绝对路径且不越出仓库根的相对路径。多插件 monorepo 若根目录没有 manifest，官方报错信息会列出仓库里发现的子插件并提示用子目录地址安装。
  - 自定义 marketplace JSON：顶层是含 `plugins` 数组的对象（`"version": "2"` 兼容可用，但官方只把顶层 `version` 当可选字符串记录，不强制校验值）。`plugins` 每项必需 `id`（非空字符串）和 `source`（非空字符串，兼容旧别名 `url`/`downloadUrl`）；`type` 若写只能写 `"plugin"`（兼容旧值 `"managed"`/`"guide"`）。可选字段：
    - `displayName`（兼容 `name`）、`description`（或 `shortDescription`/`longDescription`）、`version`（市场安装时可做版本一致性检查）、`homepage`（兼容 `websiteURL`）、`keywords`、`iconUrl`。
    - `clients`：数组，**只认 `desktop`、`cli`**（写其他值会被静默过滤掉）。
    - `platforms`：非空数组，认 `macos`/`darwin`、`windows`/`win32`、`linux`、`cloud`（内部归一为 `darwin`/`win32`/`linux`/`cloud`；写其他值会直接报错）。
    - `sha256sum`：64 位十六进制 zip 包 SHA-256；市场安装校验与本地缓存（`plugins/cache/archives/`）都使用它，配了 `sha256sum` 的 zip 条目会强制核对哈希。注意 zip URL 带 `sha256sum` 时不能混用 `#` git fragment。

### 6. 安全与秘密保护
- 本地 HTTP 服务只绑 `127.0.0.1`（绝不绑 `0.0.0.0`）；非公开写接口校验 `Origin` 与防 CSRF 凭据；限制请求体大小；文件路径参数防 `..` 路径穿越；上游请求设置超时与 TLS 校验。
- API token、激活码明文等秘密绝不写进聊天回复、日志、命令行参数、URL query、Git 仓库或插件安装包（用环境变量、系统钥匙串或 `0600` 权限的本地受限文件）。MCP 只声明必要工具，危险工具默认需用户确认。

### 7. 幂等、优雅降级与性能
- 重复执行脚本、重复注入 loader、反复开关插件都不得叠加按钮、DOM 节点或定时器。
- 等待宿主 DOM 的就绪重试必须有上限与间隔（例如每 500ms、最多 20 次后停止），失败优雅退出不无限空转。
- 宿主 DOM 锚点不存在时安全 `return`，不让未捕获异常影响官方桌面 SPA 运行。日志带 `[插件id]` 前缀，默认不刷屏，绝不打印秘密。
- 页面不可见（`document.hidden`）时暂停或降频轮询。

### 8. 质量门与自检 / 真机验收
- 交付前跑通 `python3 <插件根>/scripts/check.py <kimi.plugin.json 与改动的 loader/web 文件>`（全过 exit 0），插件自带模板/代码的单元测试全绿。
- 自检入口：建议在 `commands/` 提供 `/插件id:doctor` 斜杠命令检查版本一致性、`enabled` 状态与核心依赖可用性。
- **真机验收必做「官方设置开关实测」**（在桌面「设置 → 插件」真实点击开关，不能只跑模拟 stdin 测试）：
  - 开启时：插件 Hook/命令/MCP 正常，DOM 入口出现。
  - 关闭后：manifest Hook 停止触发、MCP/Skill/`sessionStart` 注入/官方命令等停用、DOM loader 按 `teardown` 清掉侧栏入口（无残留按钮/定时器）。
  - 重新开启后：功能与入口干净恢复、无重复挂载。
  - 覆盖安装/升级后：用户数据还在，`enabled:false` 不被悄悄改回 `true`（若测试时用户原本开着则恢复用户原开关状态）。

### 9. 客户端升级兼容复核
- 客户端升级后：核对官方 `kimi.plugin.json` 支持字段与 `/plugins` 安装/启停行为是否有变；核对 `desktop-dist` CSS 中 `--text-*`/`--color-*`/`--p-*` 变量值与 `.btn-new-chat`、`.ui-button--md`、`.sit-link`、`aside.side`、`.side-footer`、`aside.session-info`、`.global-preview .pt-body` 锚点是否仍在；如有变化先更新 `visual-spec.md`、桥接 `tokens-bridge.css` 与检查器规则再改插件。
- **1.8.0 复核基线（2026-12-23 已核对）**：上述 19 个核心 CSS 变量与全部五类锚点均仍在；manifest `name` 正则、禁字段、20 个 Hook 事件与 4 键 strict 未变；新增 `sessionStart`、`skillInstructions`、单 MCP 子开关（`installed.json` 的 `capabilities.mcpServers.<server>.enabled`）、MCP `transport` 推断与 OAuth、git 子目录安装等（细节见 `references/visual-spec.md` §7）。排查「插件开着但某个 MCP 工具没加载」时，除了顶层 `enabled` 还要查用户是否在设置里单独关掉了该 MCP server（`capabilities.mcpServers`）。

## 2. 五类官方对齐 UI 契约（`@kpk-ui kind=...`）

| kind | 适用位置 | 官方参照 | 模板（相对 `<插件根>/templates/`） |
|---|---|---|---|
| `left-entry` | 左侧栏一级按钮入口 | `.btn-new-chat` / `.search`（`aside.side` 内） | `left-entry/loader.js` |
| `right-entry` | 右侧栏/面板启动入口列表 | `PanelLauncher` 的 `.pl` + `.ui-button--md` | `right-entry/loader.js` |
| `session-info-entry` | 会话详情面板分组入口列表 | `.sit-section` / `.sit-label` / `button.sit-link` | `session-info-entry/loader.js` |
| `side-widget` | 侧栏常驻小面板（含内部徽标/标题/按钮子项） | `aside.side` 内官方字体字号体系 | `side-widget/loader.js` |
| `full-page` | 整页插件：宿主 overlay 骨架 + `web/` 页面本体 | 官方面板头度量 + 官方 token 桥接 | `full-page/loader.js` 与 `full-page/web/` |

UI 详细数值表见 `<插件根>/references/visual-spec.md`。标记写 `/* @kpk-ui kind=<kind> */`（HTML 用 `<meta name="kpk-ui:kind" content="full-page">`；旧 `@kpi-ui` 标记仅做兼容识别）。

### UI 硬红线摘要
- **单色线性 SVG**：默认 `width="16" height="16"`（紧凑 14px），根 `<svg>` 必须 `fill="none"`、`stroke="currentColor"`、`stroke-width="1.5"`（全文件统一）、`stroke-linecap="round" stroke-linejoin="round"`。禁彩色 `stroke`/`fill`（hex/rgb/颜色名），颜色只由 CSS 灰阶变量控制：左栏图标 `var(--color-text)`，会话详情入口图标 `var(--color-text-faint)`。不用常驻彩色状态点。
- **官方变量白名单**：字号只用 `var(--text-xs)`（12px）、`var(--text-sm)`（13px）、`var(--text-base)`（14px）（或对应 px 回退写法如 `var(--text-xs, 12px)`），禁 `10/11/15/18px` 等脱轨值；字重只用 `400`/`500`（`var(--weight-regular)`/`var(--weight-medium)`）；`font-family` 用 `var(--font-ui)`；文字色只用 `var(--color-text)`/`--color-text-muted`/`--color-text-faint`/`currentColor`/`inherit`；背景只用 `transparent` 或灰阶背景变量白名单（禁彩色背景、`var(--brand-*)` 和 `var(--color-accent*)` 底），边框色用 `var(--color-line)` 等官方线色（禁命名颜色与 hex/rgb）。
- **各类结构与状态**：按第 2 节表格选模板原样起步——左栏 `gap:var(--sb-gap)`、`padding:8px calc(var(--sb-pad-x) - var(--sb-inset))`、`border-radius:var(--radius-sm)`、label 2–6 汉字且省略号截断、hover `var(--sb-hover)`、focus-visible `box-shadow:var(--p-focus-ring)`、可选 `.is-open` 灰阶选中；右栏行 `height:32px`、`gap:var(--space-1)`、`font-size:var(--text-base)`、文字 `var(--color-text-muted)`、有 `:disabled`（`var(--color-text-faint)`）；会话详情分组 `padding:var(--space-3) var(--space-4) var(--space-4)`、行 `min-height:28px` 与负 margin 对齐 16px 网格；`side-widget` 挂 `.side-footer` 前且内部子按钮也必须 `<button type="button">` 走白名单（业务图表/进度条数据色不动）；`full-page` 有 `role="region"` + 非空 `aria-label`、`getSidebarRight()`、背景 `var(--color-bg)`、「在独立窗口打开」「返回对话 (Esc)」按钮、Esc 返回、单例 iframe 隐藏切换保留状态，其 `web/` 有 viewport/`color-scheme`/`kpk-ui:kind` meta、非空 `<title>`、引入 `tokens-bridge.css`、`max-width<=560px` 窄宽单列且 `min-width:0`。
- **所有 JS loader 同时具备**：契约标记、幂等启动守卫、click 事件绑定（`addEventListener('click', ...)`）以及第 1.2 条要求的启停生命周期结构（`isPluginEnabled`/`teardown`/定时器清理/`mounted = false` 复位/轮询触发）——`check.py` 会逐项硬检查 `KPK-LIFECYCLE`。

## 3. 标准工作流

1. **先加载本 Skill 再改代码**：本插件自带的 Hook 已按官方插件规则挂载，修改受控插件 UI 文件前若提示「闸门 1 未加载」，调用当前 Skill 列表中本插件的规范 Skill（`<插件id>:<skill名>`，本机实测调用名为 `kimi-plugin-kit`（以当前 Skill 列表显示的名为准））后重试。
2. **选模板与清单模板起步**：UI 从 `templates/` 对应类别复制，插件工程骨架从 `templates/plugin-package/` 参考；把模板里的 `PLUGIN_ID` 和状态接口地址换成目标插件真实值，并配套实现后端只读 `/plugin-state` 接口。
3. **写完立即自检**：`python3 <插件根>/scripts/check.py <插件的 kimi.plugin.json 与全部改动 .js/.html/.css 文件>`，全部 exit 0。
4. **官方安装注册并真机验收（不过不算交付）**：改动任何受管文件（清单、Skill、脚本、Hook、模板、规范参考）后都必须先把 `kimi.plugin.json` 的 `version` 升一版（同步 `VERSION`、`CHANGELOG.md` 顶条），重新打包，再通过官方通道（桌面「设置 → 插件 → 自定义」或交互式 TUI `/plugins install`）安装更新 `managed` 副本。随后运行 `python3 <本规范插件根>/scripts/install-plugin.py --check`、`--check-registered` 以及 `python3 <本规范插件根>/scripts/check.py <目标插件 kimi.plugin.json 路径> --require-registered`，全部 exit 0；并**重跑受影响的测试与真实会话验证**（在官方「设置 → 插件」实测开关启停、确认桌面内可见与按第 1.8 节保留用户数据）。不要为了让检查通过而删测试断言或伪造状态文件。
