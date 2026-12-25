# kimi-plugin-kit 设计文档

本文档是 `kimi-plugin-kit` 唯一权威设计文档，描述当前目标、约束、架构、接口、数据流、状态机与挂起项；逐版变更记录见 `CHANGELOG.md`。

## 0. 最高硬原则：官方注册托管 + 不改用户产品设计（用户拍板）

- **官方托管前提**：凡在 Kimi Code 中新建、修改、适配、重构或修复的插件，都必须有合法 `kimi.plugin.json`，通过官方安装通道（桌面「设置 → 插件 → 自定义」或交互式 TUI `/plugins install`）安装到 `$KIMI_CODE_HOME/plugins/managed/<id>/` 并写入 `$KIMI_CODE_HOME/plugins/installed.json`，在「设置 → 插件」可见且受官方开关控制。
- **严禁的最终交付形态**：只放裸 Skill 目录；未官方注册、只靠脚本手写 `installed.json` 或只改 `desktop-dist` 塞标签运行的「野路子插件」；脚本直接写/合并 `installed.json` 冒充官方安装；用 `kimi -p "/plugins install ..."` 代装；插件自带 Hook 写进全局 `config.toml`。
- **适配不改产品设计（与官方托管同级红线）**：存量插件「按规范优化/适配」默认保留用户已有入口与交互设计。官方 1.8.0 manifest 没有渲染进程 loader 自动加载字段（`inject` 等字段被官方忽略并报 `info` 级诊断），因此 DOM loader 要执行物理上依赖宿主 `<script>` 引导。删除 DOM 入口改纯命令/MCP，或新增 DOM 入口/引导标签，都属于产品设计或宿主文件变更，必须先经用户明确同意，严禁为过检查自行删改。
- **两条入口路线（如实区分官方原生与非官方渲染层扩展）**：
  - **路线 A（纯官方能力路线）**：`commands` + `mcpServers`/`skills`/`hooks` 等官方能力，页面通过内置浏览器（`mcp__desktop_browser__run`）或外部浏览器打开。零 DOM 注入、无需 `/plugin-state`，100% 受官方开关与生命周期管理。
  - **路线 B（官方托管 + DOM 增强路线）**：包体与官方能力（Hook/MCP/Skill/commands）官方托管进 `managed`；DOM loader 经用户知情同意的引导机制（如存量 `/tvmint/loader.js` 标签）进入宿主页面，用本地只读 `/plugin-state` 轮询官方 `enabled` 执行 `mount`/`teardown` 对齐官方开关。必须如实告知：引导标签不在官方渲染层 API 内，客户端升级或 KCM 重部署可能抹掉，恢复需经用户同意后运行插件自带维护脚本并让用户方便时 `Cmd+R`。
- **Hook 定位**：`ui_guard.py` 是防止模型用 `Edit`/`Write`/简单 shell 重定向误改的**防呆与契约护栏**，不是阻止任意子进程写文件的安全沙箱。脚本内部写盘（`node script.mjs`、`python -c` 等）不在 Hook 拦截承诺内；相关存量维护脚本自身默认只读，写入需显式参数。

## 1. 目标、非目标与工具链

- **九大工程规范维度**：官方注册与 manifest/interface、官方安装与启停联动、目录骨架与打包、配置与用户数据隔离、版本与发布、安全与秘密保护、幂等与优雅降级、质量门与自检、客户端升级兼容复核。
- **五类 UI 视觉契约**：`left-entry`、`right-entry`、`session-info-entry`、`side-widget`、`full-page`（JS 标记 `/* @kpk-ui kind=<kind> */`，HTML `<meta name="kpk-ui:kind" content="full-page">`；兼容识别旧 `@kpi-ui`/`kpi-ui:kind`）。
- **核心视觉红线（`error` 级，Hook 硬拦）**：单色灰阶线性 SVG（`fill="none"`、`stroke="currentColor"`、`stroke-width="1.5"`、`round` 线帽转角、14/16px 尺寸）、官方字号/字重/颜色/背景 token 白名单。确有业务语义的功能提示色不删提示，改用文件内精确规则号豁免注释（见 §6）。
- **非目标**：不劫持页面 `fetch` 偷 Bearer token；不手写 `installed.json`；不自动 `git commit`/`git push`；不把本机个人路径或特定业务插件硬编码进通用检查逻辑。

## 2. 标识、版本与运行环境

- **插件 id / Skill**：`name` 为 `kimi-plugin-kit`，Skill 目录 `skills/kimi-plugin-kit/`、frontmatter `name: kimi-plugin-kit`。官方在会话 Skill 列表中以命名空间全名 `kimi-plugin-kit:kimi-plugin-kit` 暴露；1.8.0 实测 `Skill(skill="kimi-plugin-kit")` 裸名会报 `Skill not found`（取决于当前列表命名），因此所有提示优先给 `<插件id>:<技能名>` 全名并注明「以当前 Skill 列表全名为准」。`record-skill` 同时接受全名与裸名（按 `:` 后缀匹配）。
- **唯一权威版本源**：`kimi.plugin.json.version`（当前 `0.8.1`）。本仓库保留镜像 `VERSION`（内容 `0.8.1\n`）与 `CHANGELOG.md` 顶条 `## 0.8.1`，由测试强制一致；`scripts/`、`hooks/` 不含硬编码三段版本字符串字面量。第三方插件的 `VERSION`/`CHANGELOG.md` 由打包器「存在即校验一致，缺失不报错」。
- **版本节奏**：同一交付迭代只升一次 SemVer（与 `coding-flow` 一致）；开发调试可多次本地打包/测试，交付安装前统一 bump 并走官方安装。
- **运行环境**：Python 纯标准库、兼容 `/usr/bin/python3`（3.9.6，禁 `tomllib` 与 3.10+ 语法）；Node 查找顺序为 `KPK_NODE_BIN` → `shutil.which("node")` → `~/codeing/node/bin/node`、`~/.local/bin/node` → 客户端 Electron 内置运行时（`ELECTRON_RUN_AS_NODE=1` 执行 `--check`）。完全无 JS 运行时且未显式设 `KPK_ALLOW_NO_NODE=1` 时报 `KPK-JS-RUNTIME`（`error`），绝不静默跳过语法检查冒充通过。
- **目录解析环境变量**：
  - `KIMI_CODE_HOME`：官方家目录（官方 Hook 运行器自动注入）。统一解析顺序 `resolve_kimi_home()`：显式参数（如 `--kimi-home`）→ `KIMI_CODE_HOME` → 兼容 `KPK_KIMI_HOME` → `~/.kimi-code`。
  - `KPK_STATE_DIR`：Hook 状态与审计目录覆盖（测试用），默认 `<resolve_kimi_home()>/kpk-guard-state`。
  - `KPK_PLUGIN_ROOT`（测试）→ `KIMI_PLUGIN_ROOT`（官方注入）→ `Path(__file__).resolve().parents[1]` 决定 Hook 所属插件根。
  - `KPK_KIMI_BIN`：覆盖官方 `kimi` CLI 路径（`--install` 测试用）。
  - `KPK_DESKTOP_DIST_DIR` / `entryPayload` 参数：指定桌面 `desktop-dist` 目录（核验与测试用）。
  - `KPK_SOURCE_REPO_DIR`：可选环境变量，仅用于闸门 1 附加源仓版本漂移提示，**不用于豁免检查**。

## 3. 官方机制核实基线（1.8.0 源码与实机）

### 3.1 官方插件与 Hook 运行器
- `PluginService` 维护内存快照并落盘 `plugins/installed.json`；运行只认 `managed/<id>`。官方 `copyPluginToManagedRoot` 直接 `fs.cp(sourceRoot, stagingRoot, {recursive: true})`（暂存目录重命名原子交换，无自造目录白名单；干净包由安装源目录/打包器保证）。安装记录 `enabled: existing?.enabled ?? true`、`capabilities` 保留、`updatedAt` 每次安装更新。
- `enabledHooks()` 仅收集 `enabled && state === "ok"` 的插件 manifest hooks，附加 `cwd = record.root` 与 `env = { KIMI_CODE_HOME, KIMI_PLUGIN_ROOT }`；官方订阅 `plugins.onDidReload` 自动 `reloadSafe()`，开关切换即热更新 Hook 集合。
- Hook 进程协议（`RSt`/`GSt`/`kSt`/`jSt`/`MSt`）：
  - stdin JSON 顶层键 camelCase→snake_case（`hook_event_name`、`session_id`、`tool_name`、`tool_input`、`tool_output`、`error` 等），含 `cwd`。
  - 拦截仅两种：进程 `exit 2`（stderr 为理由）或 `exit 0` 且 stdout 合法 JSON 含 `hookSpecificOutput.permissionDecision == "deny"`。其他非零退出码与超时（默认 30s，`timeout` 1–600）均 fail-open 并记 Hook 错误（超时 SIGTERM 后 100ms SIGKILL）。
  - `exit 0` JSON 非 deny 时可提供 `additionalContext`、`updatedInput`（对象）、`updatedToolOutput`（字符串或内容块数组）、`message`。
  - 工具失败发 `PostToolUseFailure`（带 `error`、`tool_output` 为空）而非 `PostToolUse`（`tool_output` 截断 2000 字符），因此 `record-skill` 不会在失败 Skill 上误记。
  - `matcher` 为 JS `new RegExp(matcher)`（语法错静默不匹配），去重 key 为 `(cwd, command)`，并发 `Promise.all` 执行。20 个合法事件含 `SessionEnd`。
- **Skill 激活与 Hook 可见性（已核实源码）**：用户通过斜杠/提及激活 Skill 时 `turn.prompt.origin.kind == "skill_activation"`、不走 `Skill` 工具；官方 `UserPromptSubmit` 只在 `origin.kind == 'user'` 时触发，且过滤非 `'normal'` pending。**没有任何官方 Hook 事件在用户 slash 激活 Skill 时触发**，因此闸门 1 不能依赖自动侦测 slash 加载，采用「Skill 工具 `PostToolUse` 自动记录 + `check.py --session-id` 已读自证」双通道（`${KIMI_SESSION_ID}` 在 Skill/命令 markdown 中由官方展开，文档中展示字面 `$ARGUMENTS` 用 `&#36;ARGUMENTS` 防被替换）。

### 3.2 Manifest 1.8.0 核实要点
- 根 `kimi.plugin.json` 优先于 `.kimi-plugin/plugin.json`（后者记 `shadowedManifestPath`）；`name` 正则 `^[A-Za-z0-9_-]+(\.[A-Za-z0-9_-]+)*(@[A-Za-z0-9_-]+)?$`；禁字段 `tools`/`apps`/`inject`/`configFile`/`config_file`/`bootstrap` 官方报 `info` 诊断并忽略（kit 检查器仍按 `KPK-MANIFEST-FORBIDDEN` 禁写）；`rootSkillFallback` 为官方内部派生字段，禁手写。
- `skills`/`agents` 条目为 `./` 根内目录；`skills` 未声明时官方只回退根 `SKILL.md`（`root-skill-only`），不自动扫 `./skills/`；`agents` 未声明存在 `./agents/` 自动采用；`commands` 为目录或 `.md` 文件（支持数组；`$ARGUMENTS` 占位）。包内不得有越出插件根的符号链接。
- `sessionStart.skill` 必须裸技能名且存在于插件 skills 中（官方找不到仅记 warn 日志不注入）；`skillInstructions` 在任意本插件 Skill 调用时拼接；`systemPrompt`/`systemPromptPath` 各 ≤32768 字节（同时存在会拼接）。
- MCP：`transport` 可推断（`command`→stdio，`url`→http），显式限 `stdio`/`http`/`sse`；stdio `command` 为 PATH 纯命令名或根内 `./` 路径，`cwd` 根内 `./`；http/sse `url` 须 `http(s)://`。stdio `command: "node"` 在桌面自动改用 Electron 二进制加 `ELECTRON_RUN_AS_NODE=1`。单 MCP 子开关存于 `installed.json` `capabilities.mcpServers.<server>.enabled`（TUI `/plugins mcp enable|disable <id> <server>` 修改后官方提示 `/reload` 或 `/new` 应用）。

### 3.3 宿主真实 DOM 与 CSS 基线（已从 `desktop-dist/assets/main-*.js` 编译 render 与 CSS 复核）
- **左栏精确层级**：`<aside class="side">` → 唯一布局子节点 `<div class="col">`（flex 纵向容器），`.col` 直接子节点依次为 `.ch`、`.sidebar-actions`（及可选状态页签等）、会话面板组件、`.side-footer`（与 `.folder-drop-overlay`）。
  - `.sidebar-actions`：`display:grid; grid-template-columns:minmax(0,1fr) auto; align-items:center; gap:0 var(--space-2); padding:0 var(--sb-inset) var(--space-1)`，直接子按钮为 `button.btn-new-chat` 与 `button.search`（二者均 `grid-column: 1 / -1`，padding `8px calc(var(--sb-pad-x) - var(--sb-inset))`，`border-radius: var(--radius-sm)`）。
  - 左栏入口必须插入 `button.search.parentNode` 内 `button.search` 紧后（**不能判断 `searchBtn.parentNode === col`**），并直接插 `<button>` 本体带 `grid-column: 1 / -1`（不套无 grid-column 的 div）；无 `search` 时插 `.side-footer.parentNode` 内 `.side-footer` 前。`teardown` 只移除按钮/插件自身节点，**绝不 `btn.parentNode.remove()`**。
- `side-widget` 挂 `aside.side` 下 `.col`（回退 `aside.side`）内 `.side-footer` 前；`right-entry` 挂 `.global-preview .pt-body` 内列表；`session-info-entry` 挂 `aside.session-info` 内分组。

### 3.4 官方 TUI `/plugins` 与信任弹窗（已从 `kimi` 二进制内嵌源码核实）
- CLI 无 `plugins` 顶层子命令。交互式 TUI 支持 `/plugins install <path>`、`marketplace [<source>]`、`enable|disable <id>`、`mcp enable|disable <id> <server>`、`info <id>`、`list`、`reload`、`remove <id>`（**卸载子命令是 `remove` 不是 `uninstall`**，`remove` 有确认弹窗）。
- `/plugins install` 参数解析为 `split(/\s+/)` 后 `rest.join(" ")`：路径含空格**不加引号**可直接拼接；加引号会把引号带进路径导致失败。`local-path` 非官方 CDN 源必弹第三方信任框。
- 弹窗光标默认值：
  - 工作区信任 `Trust this folder?`（`TrustPromptComponent`）：options `[Trust this folder, Don't trust]`，默认 index 0 在 `Trust this folder`，直接 `\r` 即信任；Esc 触发 `distrust` 退出 Kimi，禁止按 Esc。
  - 第三方插件安装确认（`PluginInstallTrustConfirmComponent`）：options `[Exit, Trust and install]`，默认 index 0 在 `Exit`，需 `\x1b[B` 下移一次到 `Trust and install` 再 `\r`。

## 4. 目录骨架、对称打包与秘密卫生

- **对称 denylist 文件集**：`registration_check.iter_package_files(root, extra_excludes)` 用同一排除函数遍历源与 `managed`：
  - 默认排除：任意层 `.git/`、`__pycache__/`、`.DS_Store`，文件名 `.gitignore`、`.kpkignore`，`*.pyc`、`*.log`，顶层 `build/`、`tests/`、`docs/`，`.env` 与 `.env.*`（保留 `.env.example`），私钥文件后缀/命名（`*.pem`、`*.key`、`*.p12`、`id_rsa*` 等）。
  - 支持源根可选 `.kpkignore`（每行一个相对路径前缀或 glob，`#` 注释）声明插件私有数据排除规则；`collect_actual` 对同一插件使用相同排除规则集，避免非对称 `extra`。
  - **不排除** `host/`、`web/`、`desktop/`、`mcp/`、`assets/`、`bin/`、`package.json`、`LICENSE*`、`NOTICE*`、`node_modules`、`testing/`、`.mjs` 文件。
- **打包符号链接策略（`KPK-PACK-SYMLINK`）**：本打包器把包内容表示为真实文件字节字典做哈希比对，符号链接（含根内合法软链）无法在该模型下无损核验，因此 `validate_source`、`--check` 与 `check_official_registration` 遇到候选包内符号链接一律报 `KPK-PACK-SYMLINK` 拒绝（不静默跳过），且源目录与目标 `managed` 目录都会用**同一组 `.kpkignore` 排除规则**对称检查（含 `--check`），防止 managed 独有软链假绿；manifest 检查器 `KPK-MANIFEST-SYMLINK` 仍按官方规则只拦越界软链。需要打包时放真实文件。
- **打包秘密卫生（`KPK-PACK-SECRET`）**：对打包文件检测私钥 PEM 头与高置信硬编码 token 模式，命中即拒绝打包（只输出相对路径，不输出秘密内容）；`.env`/`.env.*`（非 `.example`）本已在排除集。
- **骨架模板**：`templates/plugin-package/` 自带完整 `kimi.plugin.json`（显式 `skills`、`commands`、`hooks`、`skillInstructions`、多语言）、`VERSION`、`CHANGELOG.md`、`host/plugin-state.mjs`、幂等拉起状态接口的 `hooks/session_start.py`、`commands/open.md`、Skill 与 locales，复制后可直接通过 `validate_source` 打包且不丢 `host/` 文件。
  - `plugin-state.mjs` 绑 `127.0.0.1`（默认 `PORT=17890` 可环境变量覆盖），返回 `{ "plugin": PLUGIN_ID, "enabled": bool }`，`Access-Control-Allow-Origin: *`、无凭据；`PLUGIN_ID` 默认向上读最近 `kimi.plugin.json` 的 `name`。端口占用时报错退出，不静默顶替。
  - `session_start.py` 幂等探活 `http://127.0.0.1:<PORT>/plugin-state`（校验返回 JSON `plugin` 匹配本插件，避免误判被别的服务占用），不可达时以 detached 方式启动 `host/plugin-state.mjs`（日志/PID 放 `$KIMI_CODE_HOME/<插件id>/`，目录 `0700`），短超时返回 0、异常 fail-open。明确告知：启用开关本身不保证后台进程已启动，状态服务随会话启动（或 MCP 拉起）恢复，未就绪期间 loader 不挂载并在后续轮询自然收敛。

## 5. 官方注册托管核验与 `check.py`

- **`KPK-REGISTERED-*`**：
  - `KPK-REGISTERED-ENTRY`（`installed.json` 有该 id；`install-plugin.py --check` 也检查存在登记，杜绝未注册残留目录假绿）；
  - `KPK-REGISTERED-ROOT`（`root` 解析后等于官方 `<kimi_home>/plugins/managed/<id>`）；
  - `KPK-REGISTERED-ENABLED`（`enabled` 为布尔）；
  - `KPK-REGISTERED-COMMANDS`（**仅当插件包含 DOM loader**（含 `@kpk-ui`/`@kpi-ui` 标记或位于 `desktop/` 的 `.js`）时强制 `commands` 声明非空；纯 MCP/Hook/Skill 插件不强制）；
  - `KPK-REGISTERED-SYNC`（源与 `managed` 按对称 denylist 文件集和字节哈希完全一致）。
- **可选 `kpk.config.json` 载荷一致性核验（`KPK-ENTRY-PAYLOAD`）**：
  - 插件根存在 `kpk.config.json` 且含 `entryPayload` 对象（必需 `source`（包内 loader 相对路径）、`payloadFile`（`desktop-dist` 内相对路径）、`tagSrcIncludes`（标签 `src` 包含子串），可选 `replacements: [{"from": "...", "to": "..."}]`）时，`check_entry_payload` 核验：
    1. 源 loader 存在且在包内；
    2. `desktop-dist/<payloadFile>` 内容与 `apply_replacements(源 loader)` 字节完全一致（无 `replacements` 时即原字节一致）；
    3. `desktop-dist/index.html` 含匹配的 `<script>` 标签：其 `src` 同时包含 `tagSrcIncludes` 子串、且 `src` 经 `urlparse` 不含 `scheme`/`netloc`（拒绝外部 http(s) URL 与协议相对 `//host` URL），并按根相对（`dist / pathname.lstrip("/")`）或相对 `index.html` 解析后的本地绝对路径正好等于 `payloadFile` 路径（拒绝 `?next=` 查询串伪装与路径前缀近似）。
  - `check_official_registration(..., check_entry_payload=True)` 默认开启；`install-plugin.py --install` 后置内部核验传 `False`（载荷在官方安装后单独同步再跑外部完整检查），避免循环依赖。`desktop-dist` 定位顺序：`--desktop-dist` 参数 > `KPK_DESKTOP_DIST_DIR` 环境变量 > `/Applications/Kimi Code.app/Contents/Resources/desktop-dist` > `~/Applications/...`。
- **`check.py` CLI**：
  - 位置参数可传文件或目录（可混合多个）：目录含 manifest 视为插件根并用 `registration_check` 包内文件集展开；无 manifest 目录递归收集 `.js/.mjs/.cjs/.html/.css`；manifest 路径只查该 manifest（兼容旧单 manifest 用法，但 `--require-registered` 传插件目录或 manifest 均可）。
  - 传插件目录时自动检查 manifest、所有按 `classify_file` 分类的运行文件，并在 `--require-registered` 时做官方注册核验。退出码统一：`0` 无违规、`1` 有违规、`2` 用法/路径/读取错误。
  - 参数：`--json`、`--require-registered`、`--kimi-home`、`--desktop-dist`、`--no-style`（过滤 `level=="style"`）、`--respect-exemptions`（按文件豁免注释过滤已豁免项，默认关）、`--kind auto|manifest|loader|page|script|css`（仅对显式单文件生效的覆盖，目录内仍按分类器逐文件判定）、`--session-id <sid>`（调用 `ui_guard` 状态写入函数记录本 session 已接触规范，并打印实际状态文件路径以证明与 Hook 读取路径一致）。

## 6. 检查器与文件角色契约（`ui_contract.py`）

- **`level` 字段**：所有 `_finding` 输出含 `level`（默认 `"error"`）。仅以下两类为 `level="style"`：
  - `KPK-STYLE-LABEL`：中文 label 非 2–6 字的长度建议（从 `KPK-LEFT-STRUCT` 拆出；`KPK-LEFT-STRUCT` 保留锚点、`button type="button"`、SVG、非空 label 检查为 `error`）；
  - `KPK-PAGE-STYLE`：`full-page` HTML 中 `color-scheme`、`tokens-bridge.css`、`max-width<=560px` 窄宽规则、`min-width` 溢出保护项（`KPK-PAGE-HTML` 保留 viewport、非空 `<title>`、`kpk-ui:kind` meta 为 `error`）。
- **显式业务豁免**：`extract_style_exemptions(text)` 解析 `@kpk-style-exempt: <KPK-RULE-ID> <理由>`（支持 JS/CSS 块注释与 HTML 注释；只接受精确 `KPK-` 大写规则号格式，忽略 `*`），返回 rule_id 集合。Hook 闸门 2 对被列出的 `error` finding 放行并记入审计；`check.py` 仅在 `--respect-exemptions` 时过滤。
- **文件角色 `classify_file(path, text, plugin_root=None)`**：
  - `manifest`：根 `kimi.plugin.json` 或 `.kimi-plugin/plugin.json`。
  - `loader`：`.js`/`.mjs`/`.cjs` 含 `@kpk-ui`/`@kpi-ui` 标记；或无标记时 `.js`/`.mjs` 在插件内相对路径首段为 `desktop`、文件 stem 或上级目录名含 `loader`、或 stem 为五类 kind 之一（排除 `node_modules`/`.git`，未写标记也按 loader 查以命中 `KPK-MARKER`）。显式单传 `.js` 默认按 `loader`（向后兼容）；显式无标记 `.mjs` 默认 `script`。
  - `page`：`.html`（有 kind meta 按对应 kind 规则；无 kind meta 的普通 Web 页只跑通用 CSS 检查 + 基础 `<title>`/viewport `KPK-PAGE-HTML` 检查，不强制 `full-page` kind/meta）。
  - `script`：其余 `.js`（在非 loader 上下文的插件脚本如 `scripts/` 下工具 `.js` 且非显式单文件调用时）/`.mjs`/`.cjs` → 只做 `check_js_syntax`。
  - `css` / `plain-css`：带 `@kpk-ui kind=` 契约标记（或显式单传 `.css`）走 `css` 角色做 token 检查；目录自动发现的无标记 `.css` 归为 `plain-css`（业务样式表，不报 loader token 白名单规则，与 Hook 只控带标记 CSS 一致）。
- **`check_js_syntax`**：stdin 模式调用（`node --check -`、`node --input-type=module --check -`），不写临时文件；`.mjs` 用 module 模式、`.cjs` 用 script 模式、`.js` 先按 script 检查、失败再按 module 复测（module 通过则采纳通过结果）。Electron 回退时通过 `env["ELECTRON_RUN_AS_NODE"]="1"` 调用。
- **`KPK-LIFECYCLE`**：`_function_body` 支持 `function name(`、`async function name(`、`const/let/var name = (...) => {`（含单参数无括号箭头函数体内块）、`name = function(` 与方法简写 `name(` 的 `{...}` 块；`isPluginEnabled` 同样支持箭头函数声明。`teardown` 内（含其零参数调用的辅助函数体内）要求 DOM `.remove(`/`.style.display`、定时器清理 `clearInterval` 或 `clearTimeout`、`mounted = false` 或 `__*Mounted = false`；全文要求 `setInterval` 或 `setTimeout` 轮询与 `visibilitychange`/`focus` 前台触发。作用域限制保持防外部诱饵。
- **动态 SVG**：`width`/`height` 属性值含 `+`、`${`、单双引号拼接痕迹时跳过尺寸字面量白名单检查，其他 SVG 规则不变。
- **其他保留**：manifest 路径/`skills` 显式声明/`sessionStart`/symlink/MCP/hooks 规则保持 v0.3.0 语义，`KPK-MANIFEST-FORBIDDEN` 文案更正为「官方不消费并报 info 级诊断」。
- **`full-page` 与 `KPK-CLICK` 规则**：
  - `KPK-PAGE-OVERLAY`（loader 分支）：硬查 `role="region"`、非空 `aria-label`、`getSidebarRight` 且左缘 `style.left` 同步、`background: var(--color-bg)`、`z-index` 变量、`keydown` + `Escape`；硬查 overlay 根 CSS 含 `position: fixed; top: 0; right: 0; bottom: 0` 且 body 容器 `flex: 1`、`min-height: 0`（占满左栏右侧全部空间）；**禁止** `overlay-header`/`overlay-title`/`overlay-status` 类名与「返回对话」「在独立窗口打开」顶栏文案。单例 iframe 检查 `KPK-PAGE-IFRAME` 不变。`web/` iframe 页面自身标题/头部属于业务页面内容，不受宿主 overlay 去顶栏限制。
  - `KPK-CLICK`：其他 kind 仍要求 `addEventListener('click'` 或 `.onclick`；`full-page` kind 额外接受 `addEventListener('kpi-left-entry:toggle'`（无顶栏时开关点击由左栏入口触发）。

## 7. 双闸门 Hook（`hooks/ui_guard.py` 与 manifest 声明）

- **manifest hooks（4 条，`timeout: 5`）**：
  - `PostToolUse` `matcher: "^Skill$"` → `python3 ./hooks/ui_guard.py record-skill`
  - `PreToolUse` `matcher: "^(Edit|Write)$"` → `python3 ./hooks/ui_guard.py pretool-edit`
  - `PreToolUse` `matcher: "^Bash$"` → `python3 ./hooks/ui_guard.py pretool-bash`
  - `SessionEnd`（无 matcher，匹配全部）→ `python3 ./hooks/ui_guard.py cleanup-session`
- **闸门 1（针对 `loader`/`page`/`css` 受控目标）**：
  - 状态文件 `<state_dir>/<safe_sid>.json` 存在且 `plugin` 或 `skill` 字段等于当前 kit 插件 id 即通过（**不再比对 kit 版本号**；写入时仍记录 `version` 与 `ts` 供审计，兼容 0.3.0 旧状态文件）。规范正确性由每次实时读取当前 `managed` 代码的闸门 2 保证。
  - 不通过时 `exit 2`，stderr 给出 `Skill(skill="<pid>:<skill名>")` 全名提示（附「以当前列表全名为准」）以及已读规范时可执行的 `check.py --session-id` 自证命令。
  - 过期清理：`record-skill`/`cleanup-session`/`record_session_attestation` 写状态时删除 state_dir 内 mtime 超过 7 天的 `*.json`（仅限该目录直属 `*.json`）。`cleanup-session` 删除当前会话 state 文件，恒 exit 0。
  - `audit.jsonl` 仅追加通过闸门 2 的受控写入（记录 `session_id`、绝对路径 `path`、`action`、`preview_sha256`、`ts`、可选 `style_only`/`exempted` 列表），权限 `0o600`，超过 5MB 先覆盖轮转到 `audit.1.jsonl`。
- **闸门 2（Edit/Write 完整预览）**：`compute_edit_preview` 与客户端 CRLF/失败语义保持一致（原逻辑保留并有测试）。目标角色为 `script` 时只跑 `check_js_syntax`（无需闸门 1）；`loader`/`page`/`css` 先闸门 1 再跑对应 `check_text`/`check_js_syntax`；`level != "error"` 或命中豁免注释的 finding 不阻断，剩余 `error` finding 一次列全（rule_id + level + message + fix）exit 2。
- **`desktop-dist/index.html` 防呆（独立于闸门 1/2，先于受控判定执行）**：
  - `_is_desktop_index_html(abs_p)` 仅在以下情况为真：路径匹配 `*.app/Contents/Resources/desktop-dist/index.html`，或位于环境变量 `KPK_DESKTOP_DIST_DIR`（测试用 `KPK_TEST_DESKTOP_DIST` 也可）指定目录下的 `index.html`。
  - `_script_keys(text)`：对有 `src` 的 `<script>` 取 `src` URL 去 query/hash 后的 pathname 集合（保留多重计数 Counter），无 `src` 的内联脚本取标签原文集合。预览相对磁盘出现新的 key（或 `<script>` 总数增加）即 exit 2；仅改已有 `src` 的 `?v=` 查询参数、加属性或删除标签放行。
  - 拦截文案说明路线 A 与路线 B（官方托管 + 知情同意存量维护），不再写「只能用 commands」。
- **`pretool-bash`**：对命令中直接重定向、`tee`、`sed -i` 目标为 loader 文件（统一 `classify_file` 判定）先查闸门 1 再始终提示改用 Edit/Write（exit 2）；对真实 desktop `index.html` 直接写且命令含 `<script` 同样 exit 2。解析使用 `shlex` 标点分词与既有 sed 参数处理，引号内字符串不误判重定向。

## 8. 五类 loader 模板生命周期与运行时测试标准

- **统一生命周期骨架**（保持 `function name()` 声明以便审计清晰）：
  - `window.__<ns>Boot` 一次性脚本守卫 + `mounted`/`window.__<ns>Mounted` 当前挂载态双状态；
  - `isPluginEnabled()`：GET `STATE_URL`（`credentials:'omit'`），带 1.5s 超时（`AbortController` 可用时用 signal 并在 settle 后 `clearTimeout`；不可用时 Promise race 超时并清理句柄），返回 `data.enabled === true && (!data.plugin || data.plugin === PLUGIN_ID)`（接口不可达/非 200/超时/插件 id 不符均 false）；
  - `reconcile()`：`reqSeq` + `epoch` 防陈旧响应覆盖新状态；禁用态调 `teardown()` 后 `startPolling()`；启用态置 `enabledNow`/监听/轮询并尝试挂载，挂载失败调用 `scheduleMountRetry()`（500ms 间隔、最多 20 次 `MAX_MOUNT_RETRIES`，`mountAttempts` 在禁用或前台 focus/visibilitychange 时复位）；
  - `startPolling()`：单实例 4s `setInterval`，`document.hidden` 时跳过，`focus`/`visibilitychange` 立即补查（先 remove 再 add 防重复监听）；`clearAllTimers()` 明确 `clearInterval(pollTimer)` 与 `clearTimeout(mountRetryTimer)`（不使用死代码 `timers` 数组）；
  - `teardown()`：递增 `epoch`、移除自身根 DOM 与自身 `<style>`（overlay 类先隐藏/销毁）、清全部定时器、移除按钮/overlay 自身注册的 window/document 监听（`left-entry`/`full-page` 的常驻总线状态监听按下两条专属约定单次注册、不在 `teardown` 移除）、复位 `mounted = false` 与 `window.__<ns>Mounted = false`；绝不触碰宿主原生父容器或兄弟节点。
- **`left-entry` 专属**：`grid-column: 1 / -1` 写入按钮 CSS；`<button id=ROOT_ID type="button" class="kpi-side-entry">` 直接插入 `searchBtn.parentNode` 中 `searchBtn` 紧后（无 `search` 插 `.side-footer` 前，两者都无则返回 false 重试）。点击切换 `is-open`/`aria-pressed` 并向 `window` 派发 `CustomEvent('kpi-left-entry:toggle', { detail: { open, plugin: PLUGIN_ID } })`；脚本初始化注册一次 `kpi-fullpage:state` 监听，收到本插件 `detail.plugin === PLUGIN_ID` 的回传后用 `document.getElementById(ROOT_ID)` 取当前按钮（不闭包旧节点）幂等设置 `.is-open` 与 `aria-pressed`（不再派发 toggle，杜绝回环）。初始 `aria-pressed="false"`。
- **`full-page` 专属（0.5.0 无顶栏）**：overlay 为 `position:fixed; top:0; right:0; bottom:0` + 动态 `style.left = getSidebarRight()+'px'`，`z-index: var(--kpi-overlay-z)`，只有 `.kpi-overlay-body`（`flex:1; min-height:0`）+ 单例 iframe（`createElement('iframe')` 全文件 1 处，收起只改 `style.display`）。无任何 header/顶栏按钮 DOM 或 CSS。保留 Esc（`keydown` + `'Escape'`）关闭与 `window.__kpiFullPageOpen/Close/Toggle/Teardown`。
  - 开关联动状态机：`enabledNow` 由 `/plugin-state` 驱动。`openOverlay()` 在 `!enabledNow` 时拒绝打开并回传 `kpi-fullpage:state { open: false, plugin }` 复位入口高亮；实际打开/关闭（含 `teardown` 关闭与 `closeOverlay` 幂等关闭）后均 dispatch `kpi-fullpage:state` 同步真实 `isOpen`。脚本初始化注册一次 `kpi-left-entry:toggle` 总线监听（**常驻不在 `teardown` 移除**，避免 `teardown` 重启用后未 `ensureOverlay` 时漏监听；禁用态安全由 `enabledNow` 门禁保证，`teardown` 不重复注册故监听器总数不随启停增长）。
  - 退出路径：左栏入口再次点击 toggle、Esc 键；业务页面若自带外开/返回操作属于 `web/` 内部产品设计，不由宿主 overlay 顶栏承担。
- **随包 `testing/lifecycle-harness.mjs`**（取代 `tests/` 私有 harness，随 `install-plugin.py` 打包进 `managed`）：
  - 模拟 DOM 的 `aside.side` 采用 §3.3 真实层级（含 `.col`、`.sidebar-actions`、`.btn-new-chat`、`button.search`、`.session-panel`、`.side-footer`；同时含 `aside.session-info` 与 `.global-preview .pt-body`）；
  - `sandbox` 提供 `window`/`document`/`fetch`/`CustomEvent`/`AbortController`/`URL`/定时器集合；`classList.toggle(c, force)` 支持标准第二参数；
  - 测试覆盖全部五套模板：初始挂载、禁用清除与监听器不泄漏、多轮启停无重复 DOM、乱序 Promise 竞态（旧 true 迟到不覆盖新 false，旧 false 迟到不覆盖新 true）、禁用后遗留重试不挂载、`left` 位置在 `search` 紧后且跨整行 + `teardown` 后原生节点完好、错误 `plugin` id 不挂载、慢挂起 fetch 超时按 false 处理不堆积、`page` 禁用态 Open/Toggle 无效且 style 不泄漏；
  - 0.5.0 新增：`page` 无 `.kpi-overlay-header` 与「返回对话」DOM、本插件 `kpi-left-entry:toggle` 可开关 overlay、跨插件 id toggle 忽略、禁用态 toggle 不打开；`left` 点击派发 toggle 且收到本插件 `kpi-fullpage:state` 同步 `.is-open`/`aria-pressed`、跨插件 state 忽略、teardown 重挂后新按钮仍被 state 同步。另支持 `combo` 模式（`node testing/lifecycle-harness.mjs <left-loader.js> combo <full-page-loader.js>`）：在同一模拟 window 中加载真实左栏与整页两份 loader，端到端验证点击进出、程序化开关回传、Esc 高亮复位与官方禁用收敛。

## 9. `install-plugin.py` 打包、`--check` 与 `--install` 官方安装器

- **普通打包（无 `--check`/`--install`）**：输出干净目录 `build/install-src` 与 `build/<name>-<version>.zip`（可用 `--build-dir` 覆盖目录），原子替换（staging → 重命名）后**立即删除 `moved_old` 备份**（异常时回滚恢复旧目录），并清理同级本工具旧版遗留的 `install-src.prev-*` 目录。`validate_source` 校验 manifest、可选 VERSION/CHANGELOG 一致性、包内 `.js`/`.mjs` 语法与秘密扫描（不强制 kit 模板目录结构）。
- **`--check`**：只读比对源包文件集与 `managed` 文件集哈希一致，且校验 `installed.json` 存在该插件 id 的注册记录；不写入目标。
- **`--check-registered`**：调 `check_official_registration`（默认含 `entryPayload` 载荷核验）。
- **`--install`（官方 TUI pty 自动化，绝不直接写 `installed.json`）**：
  - 输入互斥检查：`--install` 与 `--check`/`--check-registered` 同传报用法错误 exit 2。
  - 输出路径共享保护 `validate_build_dir(source_root, build_dir)`（普通打包与 `--install --build-dir` 在任何写盘前共用）：拒绝 `/`、家目录、等于源根或为源根祖先目录、源内 `build/` 之外的子目录、路径含 `plugins/managed` 段。managed 清单版本读取统一走 `registration_check.find_manifest_path(managed_root)`，兼容仅 `.kimi-plugin/plugin.json` 的插件。
  - 先用 `collect_expected` 写入干净临时安装目录（默认 `tempfile.mkdtemp(prefix="kpk-install-")`，安装结束在 `finally` 清理；显式 `--build-dir` 时写入该目录并保留供核查）；校验路径无 `\r\n` 控制字符。
  - 只读记录安装前 `installed.json` 对应 id 的 `enabled` 与 `updatedAt`。
  - 定位 `kimi` 二进制（`KPK_KIMI_BIN` → `<resolve_kimi_home()>/bin/kimi` → `~/.kimi-code/bin/kimi` → `PATH`），cwd 固定为 `<resolve_kimi_home()>/kpk-tui-workdir`（mkdir `0700`）以隔离业务项目 `Trust this folder` 干扰，环境继承并显式设 `KIMI_CODE_HOME`、`TERM=xterm-256color`。
  - pty 驱动（`pty.fork()`，`select` 非阻塞读，缓冲保留尾部 16KB 原文并缓存去 ANSI 文本；`handled_prompt_count` 防止同一弹窗重复按键）：状态机循环（单步间隔 0.05s）：
    1. 子进程退出（`waitpid WNOHANG`）且未达到成功条件 → 失败退出。
    2. 当前可见尾部含 `Trust this folder?` 且该段文本 hash 未处理 → 发 `\r`（默认已在 `Trust this folder`），记录处理标记。
    3. 当前可见尾部含 `Trust and install` 且未确认完成（`PluginInstallTrustConfirmComponent` 特征文本 `Kimi has not reviewed` 或 `Trust and install`）且该段未处理 → 发 `\x1b[B`，延时 0.2s 后发 `\r`（同一弹窗指纹只处理一次，避免连按多移）。注意：指纹去重结合「缓冲消费游标」——每次处理后把已处理文本标记为已消费，后续只检查新到达输出片段，这样两个不同阶段的同名提示或重新渲染不会无限触发，同一静态屏幕也不会反复按键。
    4. 尚未发送安装命令且启动已超过 3s、最近 1s 无新输出且尾部无弹窗关键词 → 分块写入 `/plugins install <abs_staging_dir>`（无引号）后发 `\r`，标记已发送。
    5. 成功条件：`installed.json` 中该 id `updatedAt` 与安装前不同（重装必更新 `updatedAt`，比单纯文本匹配更可靠）**且** `managed/<id>/kimi.plugin.json` `version` 等于源 manifest `version` → 停止子进程（SIGTERM→最多 3s→SIGKILL，`waitpid`），做后置核验。
    6. 超时（默认 180s，`--install-timeout` 可配）→ 杀子进程回收，输出脱敏尾部文本（不含任何读取的本地秘密文件内容），exit 1。
  - 后置核验（失败 exit 1）：`installed.json` 存在该 id、`enabled` 为布尔且若安装前存在则严格相等、`root` 正确、`managed` manifest `version` 正确、`check_official_registration(source_root, kimi_home, check_entry_payload=False)` 为空；打印 id、版本、`enabled`、managed 路径摘要。工具本身任何路径都不写 `installed.json`。

## 10. 插件包文件清单与测试策略

- **运行包内容**：由对称 denylist 决定，包含 `kimi.plugin.json`、`VERSION`、`CHANGELOG.md`、`README.md`（0.8.3 起为 GitHub 英文主文 + 中文简介展示版，版本号只指向 `kimi.plugin.json` 不写死数字，小修预检 `off`/yes=0）、`LICENSE`（MIT）、`skills/`、`commands/`、`locales/`、`references/`、`scripts/`、`hooks/`、`templates/`、`testing/`；不含 `build/`、`tests/`、`docs/`、`.git`、缓存与秘密。仓库 `.kpkignore` 追加排除 `.github/`，使 GitHub Actions 配置不进入安装包与 `managed`。
- **GitHub Actions CI（小修预检：`off`/yes=0，单一路径且回退成本低）**：`.github/workflows/ci.yml` 在 `push`（`main`）、`pull_request`、`workflow_dispatch` 触发，`ubuntu-22.04` + Python 3.9/3.12 矩阵 + Node 20（固定 22.04 保证 3.9 可用，规避 `ubuntu-latest` 升至 26.04 后无 3.9 构建），执行全量 `unittest`、JS `node --check`、`check.py` 目录与骨架检查、`install-plugin.py` 打包及 zip 版本/denylist 断言；不在 CI 跑真实 `--install` 或真实 `git push`。
- **测试（`unittest` + Node，全量隔离在 `tempfile` 与 `KPK_*`/`KIMI_CODE_HOME` 环境变量内）**：
  - 打包与注册：denylist 保留 `host`/`web`/`desktop`/`package.json`/`LICENSE*`/`testing` 并排除 `.gitignore`/`tests`/`build`/顶层 `docs`/`.env.local`/`*.key`；`.kpkignore` 自定义排除对称作用于源与 managed；`KPK-PACK-SECRET` 阻断私钥文件内容；骨架模板复制到临时目录直接打包成功且含 `host/plugin-state.mjs`；无 VERSION/CHANGELOG 插件打包通过、存在但不一致失败；`--source-dir` 默认 cwd；`--check` 在未登记 `installed.json` 时失败；DOM 插件缺 `commands` 报 `KPK-REGISTERED-COMMANDS` 而纯 MCP/Hook 插件不报；`entryPayload` 正反例（一致通过、载荷字节不同、缺 tag、缺 desktop-dist 文件各报错）。
  - 检查器：五模板与 `plugin-package` 全过；`.mjs` 语法错误报 `KPK-JS-SYNTAX`、普通后端 `.mjs` 不报 loader 规则；`--source-dir` 与目录 `check.py` 自动发现；找不到 JS 运行时且无 `KPK_ALLOW_NO_NODE=1` 报 `KPK-JS-RUNTIME`（通过 `KPK_NODE_BIN` 指向不存在路径并隔离 PATH/临时 HOME 测试）；箭头函数/`setTimeout`+`clearTimeout` 过 `KPK-LIFECYCLE`，外部诱饵仍失败；动态 SVG 拼接不误报尺寸；`level` 分级、`--no-style`、`--respect-exemptions`；退出码 0/1/2。
  - Hook：闸门 1 全名提示、`check.py --session-id` 自证后可写（且跨 kit 版本变化 state 仍有效）、`SessionEnd` 清理状态与 7 天过期清理、audit 轮转、无 marker 的 loader 文件仍被 `KPK-MARKER` 拦截、`script` 角色无闸门 1 但语法错误被拦、`style`-only 放行且带 `style_only` 审计、精确豁免注释放行 error 且审计记 `exempted`、无硬编码个人路径；`index.html` 只在真实 `.app` 结构或指定环境变量下生效，改 `?v=` 放行、新增 URL key 拦截、Bash 窄拦不误伤引号字符串。
  - pty `--install`：用临时假 `kimi` 可执行脚本（模拟先输出 `Trust this folder?` 等输入、再输出 `Trust and install` 等输入、断言收到 `\r` 与 `\x1b[B`+`\r` 后模拟官方安装写测试 `installed.json` 到 `KIMI_CODE_HOME` 并打印 `Updated ...`）验证状态机完整跑通、路径含空格正确、enabled 保留校验、超时清理与失败返回非零。测试模拟写 `installed.json` 只发生在测试夹具伪造的 `KIMI_CODE_HOME` 内。
  - 生命周期运行时：`test_lifecycle_runtime.py` 对全部五套模板分别调用 `testing/lifecycle-harness.mjs` 验证 §8 全部断言，并额外以 `combo` 模式运行左栏+整页双 loader 同进程端到端联动测试。
- **官方安装与交付核验**：目标插件通过 `install-plugin.py --install` 官方 TUI 安装到 `managed`；读回 `managed` manifest 版本为新版本、核对 `installed.json` `enabled` 保持原值、`--check`、`--check-registered` 与 `check.py <源目录> --require-registered` 均 exit 0。第三方插件各自的业务数据/载荷验收按该插件自身测试与 `kpk.config.json` 声明执行，不在本通用工具包内硬编码特定业务插件的检查项。


## 11. full-page 无顶栏与左栏 toggle 设计记录

### Research 预研
- 结论：**自研**（不引入外部代码/依赖）。已核对官方 1.8.0 宿主 DOM 与现有生命周期检查器，无外部库复用。

### Glossary 术语
| 术语 | 定义 | 边界 / 不是什么 |
|---|---|---|
| 左栏 toggle 进出 | 点击 `left-entry` 按钮切换 overlay 开/关，按钮状态由 `kpi-fullpage:state` 收敛 | 不同于「设置 → 插件」官方 `enabled` 开关（后者经 `/plugin-state` 驱动 mount/teardown） |

### Decision Ledger 决策台账
| 决策 | 内容 | 谁决定 |
|---|---|---|
| 左栏点击语义 | 「点击插件进入/退出」指点击左栏插件入口按钮 toggle，非设置页总开关 | 用户确认（按计划做） |
| toggle 总线监听生命周期 | `kpi-left-entry:toggle` / `kpi-fullpage:state` 监听在脚本初始化注册一次、常驻不移除；`enabledNow` 门禁保证禁用态不开窗，避免 `teardown` 后重启用漏监听与重复绑定 | agent 设计（经跨模型计划评审与终审通过） |
| 版本节奏 | 同一交付迭代只升一次 SemVer | 用户确认 |
| 不做插件包图标规范 | 官方 1.8.0 设置列表图标只读商店目录条目的图片地址，本地目录直装不读包内图片。已按用户决定放弃该规范，删除对应检查规则、图片资产、目录安装辅助脚本与本地代理，不再强制要求生成图标或改目录源 | 用户当场决定（放弃图标规范并回退） |
