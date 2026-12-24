---
name: kimi-plugin-kit
description: Kimi Code 插件工程规范与官方对齐 UI 工具包。所有插件建设必须注册为官方插件统一管理。规范插件官方注册（kimi.plugin.json）、在「设置 → 插件」可见与启停联动、入口路线选择（纯官方能力 vs 官方托管+DOM 增强）与产品设计保护、DOM 注入入口生命周期、五类官方对齐 UI（左栏/右栏/会话详情/侧栏小面板/无顶栏整页占满右侧并由左栏点击进出）与单色图标、denylist 打包与秘密扫描、配置与用户数据隔离、SemVer 版本发布、本地安全与质量门自检、官方 TUI 一键安装工具。
whenToUse: 当开发、新建、修改、打包、安装、审查或排查 Kimi Code 插件时使用，覆盖触发词：Kimi Code 插件开发、插件注册、kimi.plugin.json、manifest、官方设置插件列表、设置里插件开关、插件启停、/plugins、plugin lifecycle、卸载重装、插件打包、marketplace.json、插件 Hook、Hook 拦截退出码 exit 2、插件 MCP、MCP 独立开关、sessionStart、skillInstructions、插件斜杠命令 commands、左侧栏入口、右侧栏入口、PanelLauncher、会话详情入口、session-info、侧栏常驻小面板、side-widget、插件整页、full-page、整页无顶栏、整页不留顶部栏、点击入口进出、left-entry toggle、loader.js、sidebar、aside.side、sidebar-actions、SVG 图标颜色统一、官方 CSS 变量对齐。
disableModelInvocation: false
---

# Kimi Code 插件工程规范与官方对齐 UI 工具包

凡新建、修改、打包、安装、审查或排查 Kimi Code 插件（包括插件界面入口、`kimi.plugin.json` 清单、官方设置里的插件启停、打包分发与安全配置），都必须遵循本 Skill。本 Skill 随官方插件 `kimi-plugin-kit` 一起安装（默认插件根目录为 `$KIMI_CODE_HOME/plugins/managed/kimi-plugin-kit`，下文用 `<工具包根>` 指代；若本 Skill 已通过插件加载，优先使用环境变量 `KIMI_PLUGIN_ROOT` 或本文件所在目录向上两级定位实际根目录）。

工具与资料位置（相对 `<工具包根>`）：
- 检查器：`<工具包根>/scripts/check.py`（支持直接传**插件目录**自动检查 manifest、loader、页面与后端脚本，也兼容单文件/manifest 路径）。
- 打包、一致性核验与官方 TUI 安装器：`<工具包根>/scripts/install-plugin.py`（打包、`--check`、`--check-registered`、`--install`）。
- 五类官方对齐 UI 模板：`<工具包根>/templates/{left-entry,right-entry,session-info-entry,side-widget,full-page}/`。
- 官方插件包骨架模板：`<工具包根>/templates/plugin-package/`（含 manifest、`VERSION`/`CHANGELOG.md`、`commands`、多语言、Hook 幂等拉起的 `/plugin-state` 状态接口）。
- 随包生命周期运行时测试 harness：`<工具包根>/testing/lifecycle-harness.mjs`（真实 1.8.0 左栏层级模拟 DOM，可直接用 Node 跑自己的 loader）。
- UI 精确数值与选择器：`<工具包根>/references/visual-spec.md`。

## 0. 最高硬前提（第 0 条红线）

### 0.1 所有插件必须官方注册托管

凡在 Kimi Code 中新建、修改、适配、重构或修复的插件——无论带 DOM 入口、`MCP`、Skill、`Hook` 还是本地后台服务——都必须：

1. **是官方 `kimi.plugin.json` 插件包**：有合法 `name`、`version`、`description`、`license`、`interface.displayName`、`interface.shortDescription`（见 §1.1）。
2. **通过官方安装通道安装到官方托管目录**：位于 `$KIMI_CODE_HOME/plugins/managed/<id>/`，记录写入 `$KIMI_CODE_HOME/plugins/installed.json`（由官方 `installPlugin` 写入，脚本绝不代写），在「设置 → 插件」可见且由官方开关控制。
3. **交付前通过官方注册托管核验（exit 0 才算完成）**：
   ```bash
   python3 <工具包根>/scripts/check.py <目标插件目录> --require-registered
   # 或只针对清单：
   python3 <工具包根>/scripts/check.py <目标插件目录>/kimi.plugin.json --require-registered
   ```
   核验项（`KPK-REGISTERED-*` 与 `KPK-ENTRY-PAYLOAD`）覆盖：已写入 `installed.json`、`root` 在 `managed/<id>` 下、`enabled` 为布尔值、`managed` 副本与源文件集一致（对称 denylist）；**当包含 DOM loader 时**额外要求声明了非空 `commands` 兜底；**当插件根存在 `kpk.config.json` 且配置 `entryPayload` 时**额外核验源 loader 与 `desktop-dist` 实际载荷字节一致且引导标签在位。

**严禁作为最终交付形态**：
- 只放一个 `~/.kimi-code/skills/<名字>/` 裸 Skill 目录充当「插件」（官方设置不可见也不能启停）；
- 只改 `desktop-dist/index.html` 塞 `<script>`、却没有官方 `kimi.plugin.json` 和 `installed.json` 托管登记的「野路子插件」；
- 用脚本手写/合并 `installed.json` 冒充官方安装（运行中桌面有内存快照不会热读外部直写），或用 `kimi -p "/plugins install ..."` 让模型自由写脚本代装；
- 把插件自己的 Hook 写进全局 `config.toml` 而不是 manifest `hooks`（官方开关管不到 `config.toml`）。

### 0.2 适配不改产品设计（与官方托管同级红线）

- **存量适配默认保留用户原有入口与交互设计**。用户说「按规范优化/适配」时，只修合规与工程质量问题，**不得自行删除原有左/右栏入口、改掉双通道设计或替换用户视觉风格**。
- 删除 DOM 入口改为纯命令/MCP、或新增 DOM 入口/宿主引导标签，属于**产品设计/宿主文件变更**，必须先向用户说明影响并取得明确同意。严禁以「过检查」为由替用户改产品设计。

### 0.3 入口的两条真实路线（先分清官方事实）

**已核实的官方 1.8.0 事实**：`kimi.plugin.json` 没有任何让客户端自动把 loader `.js` 加载进主界面渲染进程的字段（`inject` 等字段官方不消费，只报 `info` 级提示）。因此：

- **路线 A：纯官方能力路线（新建插件、且用户不需要左栏固定按钮时优先）**
  - 只用官方 `commands`、`mcpServers`、`skills`、`hooks`、`agents` 等原生能力；页面通过内置浏览器（如 MCP 工具返回 `http://127.0.0.1:端口` 后用 `mcp__desktop_browser__run` 打开）或外部浏览器展示。
  - 不需要 DOM loader、不需要 `/plugin-state`、不改 `desktop-dist`，官方开关天然 100% 管理。
- **路线 B：官方托管 + DOM 增强路线（需要左/右栏/会话详情固定入口或保留存量 DOM 入口）**
  - 插件包本体通过官方安装进 `managed`（Hook/MCP/Skill/commands 由官方开关原生启停）；DOM loader 依靠宿主 `<script>` 引导标签加载。
  - **引导标签本身不受官方开关直接控制**：所以 loader 必须实现 `/plugin-state` 生命周期（§1.2 铁律四）去查官方 `enabled` 并自动 `teardown`/`mount`，且必须配 `commands` 兜底（铁律五）。
  - 引导标签属于非官方渲染层扩展点：**客户端升级或 KCM 等工具重部署可能抹掉标签**。恢复时需要用户同意后运行插件自带维护脚本，再请用户在方便时按一次 `Cmd+R` 刷新宿主页面（agent 不擅自按用户窗口 `Cmd+R`）。
  - 维护脚本收敛要求：**默认只读**（无参或 `--status` 只输出状态，不改 `index.html`），写入必须显式参数（如 `--apply` / `--remove`）；loader 源、`managed` 与 `desktop-dist` 实际载荷建议保持字节一致（可用 `kpk.config.json` 交给 `check.py --require-registered` 自动核验三方一致）。

**Hook 防呆边界（如实理解，不夸大）**：本工具包 Hook 会拦截用 `Edit`/`Write`（或简单 Bash 重定向）往真实宿主 `.app/.../desktop-dist/index.html` **新增脚本 URL**（修改已有标签的 `?v=` 哈希参数或删除标签**不拦**）。但 Hook **不是阻止任意子进程写盘的沙箱**：`node xxx.mjs`、Python 脚本内部写文件不经过 Edit/Write Hook——正因如此才要求路线 B 维护脚本默认只读、显式写入参数，并用 `entryPayload` 做客观结果核验。

**推荐官方安装方式**（都不手改 `installed.json`，官方安装均保留原 `enabled` 选择）：
```bash
# 首选：本工具包封装的一键官方 TUI 安装（干净临时打包源 + pty 驱动 /plugins install + 信任弹窗处理 + 安装后只读核验）
python3 <工具包根>/scripts/install-plugin.py --source-dir <目标插件源根绝对路径> --install
```
也可手动走：桌面「设置 → 插件 → 自定义（Custom）」输入本地目录路径点安装，或在交互式终端 TUI 中运行 `/plugins install <本地路径>` 并选 `Trust and install`。

## 1. 九大工程规范（做插件逐项过一遍）

### 1. 官方注册与 Manifest / Interface
- 插件根用 `kimi.plugin.json`（优先于 `.kimi-plugin/plugin.json`）。**不要同时放两份 manifest**（后者被遮蔽 `shadowedManifestPath`，易改错文件）。`name` 匹配 `[A-Za-z0-9_-]+(\.[A-Za-z0-9_-]+)*(@[A-Za-z0-9_-]+)?`，安装后目录名为 `managed/<id>`。
- `version` 用 SemVer；`description`、`license`、`interface.displayName`（中文友好展示名）、`interface.shortDescription` 非空。
- 多语言：`interface.defaultLocale`（如 `zh-CN`）+ `interface.locales: "./locales/"`（每个 `<locale>.json` 提供平铺的 `displayName`/`shortDescription`/`longDescription`/`mcpOverrides`/`skillOverrides`）。
  - `skillOverrides` 的 key 是**技能所在目录名 basename**（`skills/foo/SKILL.md` → `"foo"`，不是 `插件id:foo`）；`mcpOverrides` 的 key 是 `mcpServers` 的服务名。两者条目支持 `displayName`、`description` 等展示覆盖字段。
  - locale 匹配顺序：当前界面 locale 精确匹配 → 语言前缀（如 `zh`）→ `defaultLocale` 同语言前缀 → 同语言前缀字典序第一个。
- **严禁写官方忽略字段**：`tools`、`apps`、`inject`、`configFile`、`config_file`、`bootstrap`（官方不消费并报 `info` 级提示；本检查器报 `KPK-MANIFEST-FORBIDDEN` 要求删除）。不要手写 `rootSkillFallback`（官方内部派生字段）。
- **路径声明硬规则（`./` 开头、realpath 不越出插件根、目标存在）**：
  - `skills`、`agents` 目标必须是**目录**（官方对非目录只 warn 并跳过）。
  - **有 `./skills/` 子目录就必须显式声明 `"skills": "./skills/"`**（`KPK-MANIFEST-SKILLS`）：官方 `skills` 未声明时**只回退根 `SKILL.md`**（`root-skill-only`），绝不自动扫描 `./skills/`。`agents` 未声明存在 `./agents/` 会自动采用。
  - `commands` 指向目录（多级子目录命令名为 `a/b`）或单个 `.md` 文件（也支持字符串数组）。命令 `.md` frontmatter 支持 `name`、`description`；正文支持参数占位符 `&#36;ARGUMENTS`（未写占位但传参会自动在末尾追加 `ARGUMENTS: ...`）。Skill/命令正文还支持 `${KIMI_SESSION_ID}` 占位符由官方替换为当前会话 id。
  - `systemPromptPath` 为根内 `./` 文件；`interface.locales` 为根内 `./` 目录且每个 `<locale>.json` 至少含一个官方支持的展示字段。包内**严禁指向插件根之外的符号链接**（`KPK-MANIFEST-SYMLINK`）。
- **官方字段（1.8.0 源码核实）**：
  - `skillInstructions`（字符串）：本插件**任意 Skill 被调用时**自动拼在该技能正文前（`<plugin-instructions>`），随官方开关启停、按需加载，推荐优先于常驻 `systemPrompt`。
  - `sessionStart`（`{"skill": "<技能裸名>"}`）：通过 reminder 注入技能正文 `<plugin_session_start>`，插件启停/安装/更新变化时重算刷新。`skill` **必须写裸技能名（不带 `插件id:` 前缀）且存在于本插件 `skills` 中**——写错官方只记后台 warn 日志、不报错也不注入（检查器 `KPK-MANIFEST-SESSIONSTART` 拦截）。它会把全文常驻注入会话，普通插件不要乱开。
  - `systemPrompt` 与 `systemPromptPath`：各自 ≤32768 字节，同时存在会拼接，控制总量精简。
- **MCP `mcpServers`**：
  - `transport` 可省略（`command` → `stdio`，`url` → `http`），显式只能 `stdio`/`http`/`sse`。
  - `stdio`：非空 `command`（PATH 纯命令名或根内 `./` 脚本，禁 `bin/x` 或绝对路径），`cwd` 若写须根内 `./`。`command: "node"` 在桌面端自动改用客户端自带 Electron 运行时（`ELECTRON_RUN_AS_NODE=1`），默认 `cwd` 为插件根，`env` 自动带 `KIMI_CODE_HOME`/`KIMI_PLUGIN_ROOT`。
  - `http`/`sse`：合法 `http(s)://` `url`，支持 `headers`、`auth: "oauth"`、`bearerTokenEnvVar`（`oauth` 卸载时官方自动取消并清理凭据，禁止把 token 硬编码进 manifest）。
  - 通用字段：`enabled`、`deferred`、`startupTimeoutMs`、`toolTimeoutMs`、`enabledTools`、`disabledTools`。MCP 配置错误官方只 warn 跳过不阻断安装，必须跑 `check.py` 兜住（`KPK-MANIFEST-MCP`）。排查「插件开着但某 MCP 工具没加载」还要查单服务子开关 `capabilities.mcpServers.<server>.enabled`。
- `hooks` 每项只允许 `event`、`matcher`、`command`、`timeout` 四键，`event` 限官方 20 个合法事件，`timeout` 为 1–600 整数秒（默认 30）。`/plugins info` 无 error **不等于合规**（大量配置错误官方只 warn 或只写日志），必须跑 `check.py` exit 0。

### 2. 官方安装与「设置 → 插件」启停联动
- **铁律一：CLI 和桌面只运行 `managed` 副本**。只改源码不重装线上不变。安装/更新后用 `python3 <工具包根>/scripts/install-plugin.py --source-dir <源根> --check` 或 `--check-registered` 核验。
- **铁律二：不要手改 `installed.json` 当热安装**。优先用 `install-plugin.py --install` 或桌面官方 UI / 交互式 TUI `/plugins` 命令；禁止 `kimi -p "/plugins ..."` 代装。
- **官方 TUI `/plugins` 真实子命令速查（源码已核实，交互式 TUI 内输入，shell 没有 `kimi plugins` 子命令）**：
  - `/plugins install <本地路径或URL>`：`local-path` 必弹第三方确认框（默认光标在 **`Exit`**，须按一次 **下方向键** 到 `Trust and install` 再回车）。参数解析按空白分词后拼接：**路径含空格直接写不加引号即可，加引号会把引号带进路径导致失败**。工作区首次进入若弹 `Trust this folder?` 默认光标已在 `Trust this folder`，直接回车即可（**不要按 Esc**，Esc 等于不信任并退出 TUI）。
  - `/plugins enable <id>`、`/plugins disable <id>`：启停插件；`/plugins info <id>`：查看详情与诊断；`/plugins list`：列表；`/plugins reload`：重载插件状态。
  - `/plugins marketplace [<marketplace来源路径或URL>]`：打开插件面板浏览/安装目录条目（不带参数默认进官方页签；带自定义来源默认进第三方目录页签，源码参数名 `marketplaceSource`）。
  - `/plugins mcp enable|disable <id> <server>`：单 MCP 开关（官方提示需 `/reload` 或 `/new` 应用）。
  - `/plugins remove <id>`：卸载（**子命令是 `remove` 不是 `uninstall`**，有确认弹窗）。
- **铁律三：插件自带 Hook 写 manifest `hooks`**：官方只在插件启用且状态 `ok` 时运行（`cwd` 为插件根，注入 `KIMI_PLUGIN_ROOT`/`KIMI_CODE_HOME`，stdin JSON 为 snake_case 如 `tool_input`、`session_id`、`hook_event_name`），官方开关关闭即停用 Hook。
  - **Hook 退出码红线**：
    - 只有 **`exit 2`**（stderr 为拦截理由）或 **`exit 0` 且 stdout 输出合法 JSON `{"hookSpecificOutput":{"permissionDecision":"deny","permissionDecisionReason":"原因"}}`** 真正触发拦截。
    - **`exit 1` 或其他非 0 非 2 退出码（含崩溃抛异常）以及超时均不拦截（fail-open）**，只记 Hook 错误。超时默认 30s（`timeout` 1–600），先 SIGTERM 100ms 后 SIGKILL。放行就 `exit 0`，拦截就 `exit 2`。
    - `exit 0` JSON 非 deny 时支持 `hookSpecificOutput` 内 `additionalContext`、`updatedInput`（对象）、`updatedToolOutput`（字符串或内容块数组）及 `message`。
    - 工具执行失败官方发 `PostToolUseFailure`（带 `error`）而不是 `PostToolUse`。
    - `matcher` 是 JS `new RegExp(matcher)`：正则写错静默永不匹配。官方按 `(cwd, command)` 去重。
    - 企业策略 `policy.hooks.allowManagedOnly: true` 或 `policy.hooks.disabled` 可屏蔽用户插件 Hook。
- **铁律四：路线 B 的 DOM loader 必须实现官方开关生命周期**：
  1. 两级守卫：`window.__<ns>Boot` 防脚本重复执行 + `mounted` / `window.__<ns>Mounted` 当前挂载态。
  2. `isPluginEnabled()`：请求本地只绑 `127.0.0.1` 只读 `/plugin-state`（推荐返回 `{"plugin": "<插件id>", "enabled": true|false}` 以防端口串台，同时兼容只返回 `enabled` 的接口；接口返回其他 `plugin` 时不得当成本插件启用）。**带 1.5s 超时**（`AbortController` 中止 + Promise 超时兜底），失败不新挂载。严禁 monkey-patch `fetch`/`XMLHttpRequest` 或翻 storage 偷官方 Bearer token。
  3. `teardown()` 完整清理：移除自身挂载的 DOM（只删自己的节点，**严禁 `btn.parentNode.remove()` 误删原生容器**）、隐藏并关闭 overlay、`clearInterval`/`clearTimeout` 清理全部定时器、移除按钮/overlay 自身注册的 window/document 监听（§2 左栏↔整页常驻总线状态桥接监听按协议在脚本初始化单次注册、不在 `teardown` 重复移除）、断开 observer、`mounted = false` 与 `__<ns>Mounted = false` 复位。
  4. 受控轮询与前台触发：每 4s 轮询（查询超时 1.5s < 4s 故不叠加请求），`document.hidden` 时跳过，`visibilitychange`/`focus` 立即补查；挂载失败的有界重试 **每 500ms 最多 20 次** 后停止快速重试（常规 4s 轮询继续），不无限 500ms 空转。
  5. 模板从 `templates/` 对应类别复制，把 `PLUGIN_ID` 和 `STATE_URL` 换成目标插件真实值，并配套提供本地 `/plugin-state` 服务（骨架 `templates/plugin-package/` 已含状态接口与由 `SessionStart` Hook 幂等拉起服务的 `hooks/session_start.py` 示例）。注意：官方开关切到开启本身不保证本地后台服务已在跑，状态服务应随会话启动（或 MCP 调用时）幂等拉起，未就绪期间 loader 不挂载、就绪后随轮询自动恢复。
- **铁律五：有 DOM loader 的插件必须提供官方 `commands` 兜底入口**（声明 `"commands": "./commands/"` 且至少一个 `.md` 命令，调用名 `/<插件id>:<命令名>`）。纯 MCP/Hook/Skill 后台插件不强制 `commands`。

### 3. 目录骨架与打包规范（对称 denylist，无自造目录白名单）
- 官方 `copyPluginToManagedRoot` 直接递归复制源目录（不做目录白名单过滤）。本工具包打包器与核验器使用**对称 denylist**：默认排除 `.git`、`.gitignore`、`.kpkignore`、`__pycache__`、`*.pyc`、`.DS_Store`、`*.log`、顶层 `build/`、`tests/`、`docs/`、`.env` 与 `.env.*`（保留 `.env.example`）、私钥文件模式（`*.pem`、`*.key`、`*.p12`、`id_rsa*` 等）。
- **保留一切合法运行目录与文件**：`host/`、`web/`、`desktop/`、`mcp/`、`assets/`、`bin/`、`scripts/`、`skills/`、`hooks/`、`commands/`、`locales/`、`references/`、`templates/`、`testing/`、`node_modules`（运行依赖）、`package.json`、`LICENSE*`、`NOTICE*` 等都不会被误排。自定义私有数据排除写在源根 `.kpkignore`（每行相对路径前缀或 glob，`#` 注释），源与 `managed` 核验对称生效。
- **秘密扫描（`KPK-PACK-SECRET`）**：打包前对纳入包的非二进制文件检测 PEM 私钥头与 AWS 密钥 ID 模式，命中拒绝打包且不打印秘密内容。用户配置、台账、数据库仍应放到 `$KIMI_CODE_HOME/<插件数据目录>/` 而非包目录。
- shell 脚本保留 `0755` 权限；MCP `./` 脚本须存在且可执行（或经 `sh`/`python3`/`node` 调用）。包内打包器对 `.js`/`.mjs` 自动做语法检查（`node --check` 或 Electron 运行时）。**符号链接打包限制**：为避免软链在字节哈希集合比对中被静默漏掉，本打包器及官方注册核验对包内所有符号链接（含指向包内的软链）报 `KPK-PACK-SYMLINK` 拒绝，请放真实文件（越界软链另由 `KPK-MANIFEST-SYMLINK` 拦截）。

### 4. 配置卫生与用户数据隔离
- 用户配置、台账、数据库、缓存写到 `$KIMI_CODE_HOME` 下**独立插件数据目录**（如 `~/.kimi-code/<插件id>/`），**绝不放在重装会被替换的 `plugins/managed/<id>/` 里**。
- 私有目录权限 `0700`、文件 `0600`。重装/升级不删用户数据目录，必须保留官方 `enabled:false`（官方安装器原生保留，核验工具也会核对 `enabled` 未被改变）。
- 不另造与官方 `enabled` 平级打架的私有「总开关」。改动全局 `config.toml` 须先备份、原子写、保留无关项与权限。

### 5. 版本与发布规范
- **同一交付迭代只升一次 SemVer**（与工程纪律一致）：本地调试可多次打包/检查，准备交付安装时统一 bump 一次并走官方安装，不要每改一句文案就升一版。
- 唯一权威源为 `kimi.plugin.json.version`；选用镜像的同步 `package.json`（若有）、`VERSION`（若有）、`CHANGELOG.md` 顶条（若有）、界面/README 版本提及。本工具包打包器对 `VERSION`/`CHANGELOG.md` **存在即校验与 manifest 一致，缺失不强制第三方插件补建**。
- 官方安装源（1.8.0 核实）：
  - 本地目录：直接指向含 `kimi.plugin.json` 的插件根**绝对路径**（不支持子目录后缀；指到父目录官方报错会列出发现的子插件目录）。
  - zip/归档 URL：`.zip`、`.tar`、`.tgz`、`.gz`、`.bz2`、`.xz`、`.7z`。
  - Git / GitHub / GitLab：`https://github.com/<o>/<r>`、GitHub `/tree/<ref>/<子目录>`、`/releases/tag/<tag>`、`/commit/<sha>`、`.git` URL 带 `#<ref>:<子目录>`、GitLab `/-/tree/<ref>/<子目录>`、scp 地址带 `#ref:子目录`。子目录须不含 `..`、非绝对且不越界。
  - Marketplace JSON：顶层对象含 `plugins` 数组（`"version": "2"` 兼容）。每项必需 `id` 与 `source`（兼容 `url`/`downloadUrl`）；`type` 若写限 `"plugin"`（兼容 `"managed"`/`"guide"`）。可选 `displayName`（或 `name`）、`description`、`version`、`homepage`、`keywords`、`iconUrl`、`clients`（只认 `desktop`/`cli`）、`platforms`（只认 `macos`/`darwin`、`windows`/`win32`、`linux`、`cloud`）、`sha256sum`（64 位 hex zip 校验；带 `sha256sum` 不能与 `#` git fragment 混用）。

### 6. 安全与秘密保护
- 本地 HTTP 只绑 `127.0.0.1`（绝不 `0.0.0.0`）；写接口校验 `Origin` 与防 CSRF 凭据；限制请求体大小；路径参数防 `..`；上游请求设超时与 TLS 校验。
- token、激活码明文等秘密绝不写进聊天、日志、命令行参数、URL query、Git 或安装包（走环境变量、钥匙串或 `0600` 本地受限文件）。MCP 最小声明工具，危险操作需确认。测试与打包秘密扫描只输出文件路径、绝不回显秘密内容。

### 7. 幂等、优雅降级与性能
- 重复执行脚本、重复注入 loader、反复开关插件不得叠加按钮、DOM、定时器或事件监听。
- 等待宿主 DOM 重试必须有上限与间隔（默认每 500ms 最多 20 次后停止快速重试）；失败安全 `return`，不抛未捕获异常影响桌面 SPA。日志带 `[插件id]` 前缀不刷屏、不打印秘密。`document.hidden` 时暂停轮询。

### 8. 质量门与自检 / 规则分级
- **文件角色检查（`check.py` 自动按 `classify_file` 分类）**：
  - `manifest`：`kimi.plugin.json` 或 `.kimi-plugin/plugin.json`；
  - `loader`：带 `@kpk-ui kind=...`（或旧 `@kpi-ui`）标记的 `.js`/`.mjs`/`.cjs`；或无标记但位于插件内首段 `desktop/` 目录、文件 stem 或上级目录名含 `loader`、或 stem 为五类 kind 之一的 `.js`/`.mjs`（排除 `node_modules`/`.git`，**漏写标记也会被抓 `KPK-MARKER`**）。显式单传 `.js` 默认按 loader 检查（`.mjs` 无标记默认按 script）；
  - `page`：`.html`（有 `full-page` kind meta 按 overlay 页规则；无 kind meta 的普通 Web 页只查 `viewport`、非空 `<title>` 与通用 CSS 白名单，不强制 `full-page` 专属 meta）；
  - `script`：其余后端/工具 `.js`/`.mjs`/`.cjs`（**只做 JS 语法检查，不报 `KPK-MARKER`/`KPK-LIFECYCLE`/`KPK-CLICK`**；显式给 `check.py` 传 `.js` 单文件仍按 loader 检查以兼容旧用法，传 `.mjs` 默认按脚本语法检查）；
  - `css` / `plain-css`：只有带 `@kpk-ui kind=` 标记的 CSS（或你**显式单传**某个 `.css` 文件给 `check.py`）才套 token 白名单；目录自动发现时未标记 `.css` 视为业务样式表不套 token 白名单（业务液态玻璃/图表样式不被误伤）。
- **规则 `level` 分级**：
  - `error`（Hook 闸门 2 硬拦，`exit 2`）：manifest/注册/载荷规则、marker、JS 语法与运行时（`KPK-JS-SYNTAX`/`KPK-JS-RUNTIME`）、幂等与生命周期、click 绑定（`KPK-CLICK`）、结构规则（`KPK-LEFT-STRUCT` 等，label 非空）、**单色 SVG 与官方颜色/字号/字重 token 规则**、无顶栏 overlay 骨架与单例 iframe（`KPK-PAGE-OVERLAY`/`KPK-PAGE-IFRAME`）。
  - `style`（建议级，`check.py` 默认仍报告，可用 `--no-style` 过滤；Hook 闸门 2 不硬拦，写入审计记 `style_only`）：目前只有 `KPK-STYLE-LABEL`（中文 label 建议 2–6 字）与 `KPK-PAGE-STYLE`（页面 `color-scheme`/`tokens-bridge.css`/窄宽断点建议）。**kit 自身模板要求连 style 在内 0 违规。**
- **业务功能色显式豁免**：若确有业务语义需要局部偏离 `error` 视觉规则（如未清除明文的业务提醒色），**不要删掉功能提示**，在文件内加精确规则号豁免注释（JS/CSS `/* @kpk-style-exempt: KPK-SVG-COLOR 具体业务理由 */`，不支持 `*` 通配）。Hook 对该规则放行并在审计记录 `exempted`；`check.py` 默认仍严格报告，需核对豁免视图时用 `check.py --respect-exemptions`。
- 自检建议：在 `commands/` 提供 `/插件id:doctor` 命令检查版本、官方 `enabled`、核心依赖与载荷状态（`entryPayload` 或插件自检字段）。
- **真机验收（不打扰用户）**：
  - 生命周期启停测试优先用随包 `testing/lifecycle-harness.mjs` 自动跑（模拟真实 DOM 层级与可控定时器/慢请求）。
  - 交付前在桌面「设置 → 插件」确认插件可见、官方开关状态正确；**用户正在使用窗口时，不用 GUI 自动化去点设置弹窗抢焦点、不擅自按 `Cmd+R` 刷新用户窗口**。确实需要用户刷新或点击开关时，说明原因请用户自己操作。
  - 覆盖安装/升级后：核对用户数据还在、`enabled:false` 没被改成 `true`。

### 9. 客户端升级兼容复核
- 客户端升级后：核对 `kimi.plugin.json` 支持字段与 `/plugins` 行为；核对 `desktop-dist` CSS 变量与 `.btn-new-chat`、`.search`、`.ui-button--md`、`.sit-link`、`aside.side`、`.sidebar-actions`、`.side-footer`、`aside.session-info`、`.global-preview .pt-body` **层级关系**（不能只看类名还在——1.8.0 `button.search` 的父节点是 `.col` 内的 `.sidebar-actions` 网格容器，不是 `.col` 本身）。如有变化先更新 `visual-spec.md`、模板、`testing/lifecycle-harness.mjs` 与检查器规则。
- **1.8.0 复核基线（2026-12-24 源码与运行复核）**：19 个核心 CSS 变量与五类挂载类名存在；左栏真实层级为 `aside.side > div.col > div.sidebar-actions`（内部 `.btn-new-chat`、`button.search` 均 `grid-column: 1 / -1`）与 `div.col` 末尾 `.side-footer`。manifest `name` 正则、禁字段（`info` 诊断）、20 个 Hook 事件与 4 键约束未变；支持 `sessionStart`、`skillInstructions`、单 MCP 子开关与 `transport` 推断等（见 `references/visual-spec.md` §7）。

## 2. 五类官方对齐 UI 契约（`@kpk-ui kind=...`）

| kind | 适用位置 | 官方参照 | 模板（相对 `<工具包根>/templates/`） |
|---|---|---|---|
| `left-entry` | 左侧栏一级按钮入口 | `.btn-new-chat` / `.search`（`aside.side > .col > .sidebar-actions` 内） | `left-entry/loader.js` |
| `right-entry` | 右侧栏/面板启动入口列表 | `PanelLauncher` 的 `.pl` + `.ui-button--md` | `right-entry/loader.js` |
| `session-info-entry` | 会话详情面板分组入口列表 | `.sit-section` / `.sit-label` / `button.sit-link` | `session-info-entry/loader.js` |
| `side-widget` | 侧栏常驻小面板 | `aside.side` 内官方字体字号体系，挂 `.col` 内 `.side-footer` 前 | `side-widget/loader.js` |
| `full-page` | 无顶栏宿主 overlay 骨架 + `web/` 页面本体 | 左栏固定露出、overlay 占满左栏右侧空间 + 官方 token 桥接 | `full-page/loader.js` 与 `full-page/web/` |

精确数值见 `<工具包根>/references/visual-spec.md`。JS 标记写 `/* @kpk-ui kind=<kind> */`（HTML 写 `<meta name="kpk-ui:kind" content="full-page">`；旧 `@kpi-ui`/`kpi-ui:kind` 兼容识别）。**只有 loader 文件与 overlay 页面写契约标记，后端脚本不要加标记以免被当 loader 检查。**

### UI 硬红线摘要（`error` 级）
- **单色线性 SVG**：`width="16" height="16"`（紧凑 14px 或 `var(--p-ic-md)`/`--p-ic-sm`），根 `<svg>` `fill="none"`、`stroke="currentColor"`、`stroke-width="1.5"`（全文件统一）、`stroke-linecap="round"`、`stroke-linejoin="round"`。禁彩色 `stroke`/`fill`（hex/rgb/颜色名）；颜色由 CSS 灰阶控制（左栏 `var(--color-text)`，会话详情 `var(--color-text-faint)`）。尺寸属性为 JS 动态拼接表达式时不做字面尺寸误判，其余 SVG 规则照查。
- **官方变量白名单**：字号只用 `var(--text-xs)`/`var(--text-sm)`/`var(--text-base)`（可带对应 px 回退），禁 10/11/15/18px；字重只用 `400`/`500`（或 `var(--weight-regular)`/`var(--weight-medium)`）；`font-family` 用 `var(--font-ui)`；文字色只用 `var(--color-text)`/`--color-text-muted`/`--color-text-faint`/`currentColor`/`inherit`；背景只用 `transparent` 或灰阶背景变量白名单（禁品牌/强调色底与 hex/rgb/命名色）；边框用 `var(--color-line)` 等官方线色。
- **结构与样式**：按模板起步——左栏 `<button type="button">` 本体直接插入 `button.search.parentNode` 内 `search` 紧后（不套无样式外层 div，CSS 带 `grid-column: 1 / -1`）、`gap:var(--sb-gap)`、`padding:8px calc(var(--sb-pad-x) - var(--sb-inset))`、`border-radius:var(--radius-sm)`、label 非空（中文建议 2–6 字）且省略号截断、hover `var(--sb-hover)`、focus-visible `box-shadow:var(--p-focus-ring)`；右栏行 `height:32px` 等对齐 `.ui-button--md` 且有 `:disabled`；会话详情分组与行负 margin 对齐官方 `.sit-*`；`side-widget` 挂 `.col` 内 `.side-footer` 前且内部子按钮 `<button type="button">`；`full-page` overlay 为**无顶部栏整页覆盖**（`KPK-PAGE-OVERLAY`）：有 `role="region"`、非空 `aria-label`、`getSidebarRight()` 赋 `style.left`、`position:fixed; top:0; right:0; bottom:0`（左缘贴左栏右缘，占满左栏右侧全部空间，含右侧栏区域）、`background:var(--color-bg)`、`z-index:var(--kpi-overlay-z)`、主体 `.kpi-overlay-body` `flex:1; min-height:0`、Esc 退出、单例 iframe 隐藏切换；**禁止**顶部栏容器（`overlay-header` 等）、标题/状态栏与「在独立窗口打开」「返回对话」顶栏按钮（检测到即报 `KPK-PAGE-OVERLAY`）。
- **左栏点击进出（toggle）协议**：`left-entry` 按钮点击切换并 dispatch `window` `CustomEvent('kpi-left-entry:toggle', { detail: { open, plugin: PLUGIN_ID } })`；`full-page` 监听本插件（`detail.plugin === PLUGIN_ID`）该事件调 `openOverlay()`/`closeOverlay()` 实现点一下进入、再点一下退出，同时保留 Esc 退出。overlay 实际开关状态变化（含 Esc 关闭、官方开关禁用 `teardown`、禁用态拒绝打开）时 dispatch `CustomEvent('kpi-fullpage:state', { detail: { open, plugin } })`；`left-entry` 监听该事件并按 `detail.plugin` 过滤后幂等同步当前按钮（`document.getElementById(ROOT_ID)` 动态取，防重挂旧闭包）的 `.is-open` 高亮与 `aria-pressed`（回传只改 DOM 不再发 toggle，防死循环）。两个总线监听都在脚本初始化注册一次，`full-page` 的 `kpi-left-entry:toggle` 监听常驻不移除（禁用安全由 `enabledNow` 门禁保证），卸载 overlay 自身 `keydown`/`resize`/轮询/focus/visibilitychange 监听并完整清理 DOM 与定时器。单插件同时用 `left-entry` + `full-page` 时两者 `PLUGIN_ID` 必须一致且指向本插件 `manifest.name`（模板默认 `my-plugin`，复制后一起改）。
- **生命周期（`KPK-LIFECYCLE`）**：所有 DOM loader JS 同时具备契约标记、`window.__<ns>Boot` 幂等守卫、点击/开关事件绑定（`KPK-CLICK`：普通 loader 需 `addEventListener('click', ...)` 或 `.onclick`；无顶栏 `full-page` 接受监听 `'kpi-left-entry:toggle'`）与 §1.2 铁律四要求的 `isPluginEnabled`/`teardown`/定时器清理（支持 `clearInterval` 或 `clearTimeout`、标准函数或箭头函数写法）/`mounted = false` 复位/轮询与前台触发。

## 3. 标准工作流

1. **先加载本 Skill 再改代码**：修改受控 loader/页面文件前若被提示「闸门 1 未加载」：
   - 优先调用当前 Skill 列表显示的**命名空间全名**（本机 1.8.0 实测调用名为 `Skill(skill="kimi-plugin-kit:kimi-plugin-kit")`；裸名 `kimi-plugin-kit` 实测会报 `not found`，切勿按旧经验调裸名）。
   - 若你已通过斜杠/提及激活本 Skill、全文已在上下文中（官方 `UserPromptSubmit`/`PostToolUse` 在 `skill_activation` 下不会触发，Hook 无法自动感知）：运行 `python3 <工具包根>/scripts/check.py <目标文件> --session-id "${KIMI_SESSION_ID}"` 自证（官方会把 `${KIMI_SESSION_ID}` 展开为当前会话 id）后重试。闸门 1 不与 kit 小版本号死绑，闸门 2 每次按当前安装的最新规则实时检查完整预览。
   - Hook 只是防呆护栏：不要用 Bash/python/node 脚本偷偷绕过 Edit/Write 去改 loader 逃避闸门 2；改 loader 请用 Edit/Write 工具。普通后端脚本在插件内只做语法检查。
2. **选路线与模板起步**：先按 §0.3 与用户确认路线 A 或 B（存量插件保留原设计）。骨架参考 `templates/plugin-package/`；DOM loader 复制 `templates/` 对应类别，填 `PLUGIN_ID`、`STATE_URL`（组合使用 `left-entry` + `full-page` 时保持两边 `PLUGIN_ID` 一致并打开联动），实现后端只读 `/plugin-state`（参考骨架 `host/plugin-state.mjs` 与 `hooks/session_start.py`）。有宿主导航载荷的可在插件根放 `kpk.config.json`（`entryPayload`）启用三方核验。复制 `testing/lifecycle-harness.mjs` 用法写目标插件生命周期单测（模板本身已通过该 harness）。
3. **源码自检**：运行 `python3 <工具包根>/scripts/check.py <目标插件目录>`，exit 0 再继续。目标自带测试全绿（运行测试命令直接取真实退出码，不用 `| tail` 掩盖失败）。
4. **官方安装注册与交付核验（同一迭代只升一次版本）**：交付前升一次 `kimi.plugin.json.version` 并同步选用的镜像与 CHANGELOG 顶条，然后：
   ```bash
   python3 <工具包根>/scripts/install-plugin.py --source-dir <目标插件源根> --install
   python3 <工具包根>/scripts/install-plugin.py --source-dir <目标插件源根> --check
   python3 <工具包根>/scripts/install-plugin.py --source-dir <目标插件源根> --check-registered
   python3 <工具包根>/scripts/check.py <目标插件源目录> --require-registered
   ```
   全部 exit 0，并核对读回的 `managed/<id>/kimi.plugin.json` 版本为新版本、`installed.json` `enabled` 保留原值、用户数据完整。若路线 B 有宿主导载荷，在官方安装完成后用插件显式维护参数（如 `desktop-entry.mjs --apply`）刷新 `desktop-dist` 载荷并跑 `check.py --require-registered` 确认 `KPK-ENTRY-PAYLOAD` 通过，再请用户在方便时按一次 `Cmd+R`（不要擅自刷新用户正在用的窗口）。不要为通过检查删测试断言或伪造状态文件。
