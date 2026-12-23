# HANDOFF — kimi-plugin-kit 跨会话交接文档

> **下次开新会话怎么用**：在新会话里直接说「读取 `/Users/guochao/codeing/kimi-plugin-kit/HANDOFF.md` 并按后续工作清单继续」，或把本文件路径发给 AI 即可。
> 本文件记录截至 **2026-12-23** 已完成状态、未定项（需要用户拍板/条件触发的）、评审非阻塞建议（未自动实施的）与后续迁移路线。本文件只记录交接信息，唯一设计契约见 `docs/DESIGN.md`；当继续修改时若改动了 DESIGN 内容，先更新 `docs/DESIGN.md` 再改代码，并在完成后同步本 HANDOFF 或标注已销项。

---

## 1. 当前已完成状态快照（可复核的事实）

- **仓库与工作区**：`/Users/guochao/codeing/kimi-plugin-kit`（由 `~/codeing/kimi-plugin-ui` 改名而来；已 `git init`）。
  - Git 远端（Gitee，私有仓）：`https://gitee.com/guochao9002/kimi-plugin-kit.git`（分支 `main`）。
  - 本机凭证：git 已配置/可使用 `osxkeychain`（仓库本地 `credential.helper=osxkeychain`；`~/.git-credentials` 也存有 `guochao9002` 条目，API 用 `access_token` 方式调用已实测通过）。**严禁把任何 token 写入本文件、`.git/config` 或提交内容。**
- **插件身份与版本**：
  - 插件 id / 包名：`kimi-plugin-kit`，中文显示名「Kimi 插件工程规范」。
  - 当前版本：**`0.2.1`**。唯一权威版本源是根目录 `kimi.plugin.json` 的 `version`，镜像为 `VERSION` 文件与 `CHANGELOG.md` 顶条（测试守护一致，脚本源码中无硬编码版本字面量）。
- **官方注册与安装状态**：
  - 已通过**桌面官方「设置 → 插件 → 自定义」弹窗**正式安装到 `/Users/guochao/.kimi-code/plugins/managed/kimi-plugin-kit`，`~/.kimi-code/plugins/installed.json` 中 `id = kimi-plugin-kit`、`enabled: true`（共 12 个已装插件：原 11 个 + 本插件，开关当前为**开启**）。
  - 在官方「设置 → 插件 → 我的插件」中可见中文名称与「启用」开关。
  - `~/.kimi-code/skills/` 下已无 `kimi-plugin-ui` 或 `kimi-plugin-kit` 裸 Skill 目录（旧的 `kimi-plugin-ui` 目录已打 tar 归档到 `~/.kimi-code/kpk-rollback/`，删除前已备份）。
- **Hook 部署形态**：
  - 3 条 Hook 写在 `kimi.plugin.json` 的 `hooks` 字段（`PostToolUse ^Skill$` → `record-skill`；`PreToolUse ^(Edit|Write)$` → `pretool-edit`；`PreToolUse ^Bash$` → `pretool-bash`，`command` 形如 `python3 ./hooks/ui_guard.py <子命令>`，`timeout=5`）。官方 Hook 运行器自动以插件根为 `cwd` 并注入 `KIMI_PLUGIN_ROOT`。
  - 全局 `~/.kimi-code/config.toml` 中**已无** `ui_guard.py` Hook（恢复为原有 16 条其他 Hook：coding-flow、deja、KCM 等，均完好）。
  - 状态与审计目录：`~/.kimi-code/kpk-guard-state/`（`<session_id>.json` 与 `audit.jsonl`）。
- **已拍板的第 0 条最高硬规则**：
  - 后续**所有插件建设一律必须注册为官方插件统一管理**：必须有 `kimi.plugin.json`、经官方通道安装到 `managed/<id>`、在官方设置可见并由官方开关启停；交付前必须通过 `check.py <目标插件 kimi.plugin.json> --require-registered`（exit 0）。
  - 已禁止：裸 `~/.kimi-code/skills` 目录冒充插件、新建插件只靠 `desktop-dist/index.html` 硬编码 `<script>`（非官方托管）、脚本手改 `installed.json` 或 `kimi -p "/plugins install ..."` 模型代装、把插件 Hook 写进全局 `config.toml`。
- **本机实测环境与机制要点（避免下轮重复踩坑）**：
  - 本机默认 `python3` 为 `/usr/bin/python3`（3.9.6，**无 `tomllib`**）：所有运行时代码与测试兼容 3.9 纯标准库；校验 `config.toml` 的 `tomllib` 时用绝对路径 `/Users/guochao/.local/bin/python3.12`。
  - Node 不在默认 PATH：在 `~/codeing/node/bin/node`（代码会自动查找常见路径，也可用 `KPK_NODE_BIN` 指定）。
  - `kimi -p` 参数：不能与 `--auto` 或 `-y` 同用；纯 `kimi -p "<prompt>" --output-format stream-json` 就是非交互自动批准常规工具执行。
  - **绝对禁止用 `kimi -p "/plugins install ..."` 安装插件**：实测 `-p` 不会本地执行 `/plugins` 命令，而是把字符串当自然语言交给大模型，模型会自己写 Python 脚本拷目录改 `installed.json`。官方安装要么用桌面「设置 → 插件 → 自定义」UI，要么用 PTY 驱动交互式 TUI `/plugins install` 并在确认框选 `Trust and install`（TUI `/plugins` 是本地原生命令，不消耗模型）。
  - 运行中的桌面主进程 `PluginService` 有内存快照、不 watch 磁盘 `installed.json`：外部进程改磁盘后必须官方 reload（或桌面内 `/plugins install`）才刷新；从桌面「设置 → 插件 → 自定义」安装/点击开关则由当前桌面进程自己执行，立即生效并触发 `onDidReload` → Hook 自动重载。
  - Skill 调用名：桌面 Skill 列表显示 `kimi-plugin-kit:kimi-plugin-kit`，部分新 CLI 会话列表显示裸名 `kimi-plugin-kit`；`ui_guard.py` 的 `record-skill` 同时兼容两者（从 manifest `name` 与 `skills/*/SKILL.md` frontmatter `name` 动态匹配）。闸门 1 提示文案目前输出裸名 `Skill(skill="kimi-plugin-kit")`——若某会话只接受带前缀名，模型可按当前 Skill 列表显示的准确名调用（Skill §3 已写明以列表为准）。
  - Hook stdin 顶层为 snake_case（`hook_event_name`、`session_id`、`cwd`、`tool_name`、`tool_input`、`tool_output` 等），嵌套 `tool_input` 保持原参数名（`path`、`content`、`old_string`、`new_string`、`replace_all`）；`path` 可能为相对路径，Hook 按 `payload["cwd"]` 解析并 `.resolve()`（macOS `/tmp` 会解析成 `/private/tmp`）。Skill 失败发 `PostToolUseFailure`（不发 `PostToolUse`）。阻塞用 exit 2 + stderr（客户端取 stderr 作工具错误返回）；超时/崩溃 fail-open。
  - 原生 `Edit` 换行语义：纯 CRLF 先转 LF 视图做非重叠计数与替换、落盘前物化回 CRLF；`mixed`/`lf` 保持原文；`old==new`、空 `old`、非字符串参数、严格 UTF-8 解码失败、找不到、`count>1` 且未 `replace_all` 均原生不写盘（Hook 此时 exit 0 且不写审计，安全无绕过）。
  - 测试运行时生命周期：`tests/lifecycle-harness.mjs`（零依赖 Node 模拟 DOM + 可控 deferred Promise/定时器）验证五套 loader 的最新请求获胜（`reqSeq` + `epoch`）、禁用清重试、禁用下公开 Open 不生效、多轮开关监听/样式不泄漏。修改 loader 模板后必须跑它。

---

## 2. 未定项（需要用户决定或特定条件才能推进）

1. **存量插件迁移是否启动（原计划 §5 `activation-mint`、§6 KCM 均未做）**：
   - 目前用户明确指令是「不动 `activation-mint` 和 KCM 源码」。两插件仍保持现状：
     - `activation-mint`：已在官方 `installed.json`（版本 `1.1.1`），但左栏「激活码」按钮来自写死在 `desktop-dist/index.html` 的 `/tvmint/loader.js` `<script>` 标签，官方设置开关管不住该侧栏按钮的显示/隐藏；彩色图标 `#24bfa4` 与自有 CSS 尚未迁移到灰阶官方变量。母计划版本目标 `1.1.1 → 1.2.0` 未执行。
     - KCM（`kimi-code-monitor-gc`）：当前以桌面补丁注入包形式运行（`desktop-dist/kcm/loader.js`），**不在官方 `plugins/installed.json` 里**。按 v0.2.1 第 0 条硬规则，后续若继续建设它，需要先和用户讨论「KCM 桌面补丁注入机制」与「官方插件注册托管机制」如何统一（例如保留桌面包补丁作为宿主注入壳，但同时把插件主体/MCP/命令/Hook 注册成官方插件，还是把侧栏 UI 改成官方插件 + 生命周期感知加载）——不要静默改掉 KCM 自更新/重部署机制（它有 `kcm-redeploy` 与 `SessionHeartbeat` 自更新脚本）。母计划版本目标 `4.0.1.2 → 4.0.1.3` 未执行。
   - 决策归属：必须等用户明确拍板后再做；做之前先建安装前回滚包（存 `~/.kimi-code/kpk-rollback/` 或 `~/.kimi-code/kpi-rollback/`）与全量 UI 表面矩阵，并先更新目标仓库的 `docs/DESIGN.md` 和相关测试。
2. **是否给 `~/.kimi-code/AGENTS.md` 添加路由规则**：
   - 目前刻意不创建（避免全局副作用），依赖 `SKILL.md` 的 `whenToUse` 触发 + Hook 拦截提示。注意：本插件自带的 3 条 Hook 只在其 Skill 已加载/拦截规则下工作——未加载 Skill 时受控文件写操作会被闸门 1 拦下并提示 `Skill(skill="kimi-plugin-kit")`。若用户希望所有会话「一进相关任务就主动加载」更稳，可经用户同意后新建/追加 ≤10 行路由规则（母计划 §4B-4 有文案草案）。
3. **「第 0 条硬规则」的 Hook 拦截强度**：
   - 当前「必须注册官方插件」由 `SKILL.md` 第 0 条红线 + 交付前 `check.py --require-registered` 硬门禁保证；开发期源码阶段（尚未官方安装时）不会按 `installed.json` 卡写源码（否则无法开发迭代）。
   - 未实施的可选强化：Hook 拦截用 `Edit`/`Write` 工具直接往 `desktop-dist/index.html` 写入插件 `<script>` 标签的行为（防新野路子插件）；若要加，注意不能误伤 KCM/activation-mint 的既有安装脚本（脚本走 Bash 不在 `Edit/Write` matcher 内）。是否加这条由用户决定。
4. **本机当前生效时机提醒**：
   - 对通过 `install-plugin.py` 打包后再走官方安装更新的改动，桌面 UI 安装会立即重载 Hook；若用 TUI `/plugins install` 安装，运行中桌面需要 `/reload` 或重启桌面后设置列表与 Hook 才同步最新。

---

## 3. 非阻塞评审建议清单（全部未自动实施，待用户决定是否处理）

| 编号 | 来源 | 建议内容与最小修法 | 状态 |
|---|---|---|---|
| S1 | v0.2.0 代码终审（`agent-42`）第 1 轮 SUGGESTION 1 | `references/visual-spec.md` 第 1 行标题及升级复核清单末段仍写 `kimi-plugin-ui` 和已删除的 `scripts/sync-skill.py` → 改为 `kimi-plugin-kit`、权威版本源 `kimi.plugin.json.version` 以及「打包后用官方 Custom 安装重装 + `install-plugin.py --check` / `--check-registered`」。 | 未改 |
| S2 | v0.2.0 代码终审（`agent-42`）第 1 轮 SUGGESTION 2 | `templates/plugin-package/host/plugin-state.mjs` 示例响应返回 `{ enabled, plugin }`，比 SKILL/DESIGN 声称的只返回 `{enabled}` 多了 `plugin` 字段 → 删除响应里的 `plugin` 字段（或把文档描述改为包含 `plugin`；删字段更贴合最小暴露原则）。 | 未改 |
| S3 | v0.1.0 计划评审（`agent-36`）SUGGESTION 2 | 用前后 sha256 清单证明 `activation-mint`、KCM 安装目录与 `desktop-dist` 注入文件未被改动 → 可做只读基线快照与核对脚本。**注意**：KCM 自身的 `SessionHeartbeat` 后台脚本会定期跑 `redeploy.sh` / 更新自身缓存，比对若出现差异需先区分「用户/AI 改动」与「KCM 自更新」，不能盲目当违规。 | 未做 |
| S4 | v0.1.0 计划评审（`agent-36`）SUGGESTION 1 | 「终审修复若改动受管文件，交付前必须重新 `install-plugin.py` + 官方重装 + `--check`/`--check-registered` 并重跑受影响真实 E2E」固化为固定流程规则 → 本次已人工执行重打包与重装核验，是否写进 `SKILL.md` 的强制自检流程由用户定。 | 未写入流程 |
| S5 | v0.2.0 计划评审（`agent-41`）SUGGESTION | E5 类开关测试开头若当前会话 Skill 目录未刷新，可用闸门 1（不依赖状态文件）完成开关热切换证明，避免依赖 `record-skill` 异步写盘 → 仅作为测试编写经验记录（v0.2.1 的 E5 已完整跑通无需改代码）。 | 记录备查 |

> 若处理 S1/S2（它们属于受管文件 `references/` 或 `templates/`），流程必须是：先更新 `VERSION` 对应源（改 `kimi.plugin.json` 的 `version` 从 `0.2.1` → `0.2.2`，同步 `VERSION` 与 `CHANGELOG.md` 顶条）→ 改代码/模板 → 跑全套测试与模板 `check.py`/`node --check` → `python3 scripts/install-plugin.py` → 在桌面官方「设置 → 插件 → 自定义」重新安装 `build/install-src`（或 TUI `/plugins install`）→ 跑 `install-plugin.py --check`、`--check-registered` 确认一致。由于当前会话状态里记的插件版本是 `0.2.1`，升版本后当前会话若要再改受控文件需重新调用一次本插件 Skill。

---

## 4. 代码评审与计划评审状态记录（供下次核对，勿误报为 APPROVE）

- **v0.2.0 计划评审**：`agent-41`（完整显示名 `DeepSeek V4.1 Flash 1017`，API key 渠道 `api_key`，alias `DeepSeek/deepseek-flash`，底层 `deepseek-flash`），rounds=2，最终 verdict **`APPROVE`**。
- **v0.2.0 代码终审**：`agent-42`（完整显示名 `K3.1 Pro`，订阅/OAuth 渠道 provider `managed:kimi-code`，alias `kimi-code/k3.1-pro`，底层 `k3.1-pro`），rounds=**2**（已达两轮上限）：
  - 第 1 轮 `CHANGES_REQUIRED`（4 条阻塞已修复并补测试）；
  - 第 2 轮 `CHANGES_REQUIRED`（2 条：请求并发最新请求获胜 `reqSeq` 与测试器 FIFO 顺序写反、整页测试未真实调 Open 验证监听解绑）。
  - 第 2 轮指出的 2 条已由主 agent 定点修复并用 `tests/lifecycle-harness.mjs` 正反向乱序与整页真实 Open 循环测试验证（48 项单测全绿），但因两轮上限已满**未派第 3 轮评审员**，故正式终审结论仍是 `CHANGES_REQUIRED`，未获独立评审员签署的最终 `APPROVE`。
- **v0.2.1 增量改动**（`registration_check.py`、`install-plugin.py` / `check.py` 参数扩展、`SKILL.md`/`README.md`/`DESIGN.md` 第 0 条红线）：局部规则与文档扩展，已做 TDD 与真机门禁验证，未单独派新一轮独立代码终审。
- **下次可补做**：在准备对外发布或合并大版本前，派一次全新上下文只读代码终审覆盖「v0.2.0 第 2 轮修复点 + v0.2.1 增量 + S1/S2 若实施的改动」，一次整合审，不重复按文件拆审。

---

## 5. 后续工作建议顺序（下次新会话按此推进）

1. **确认本次 Gitee 仓库与交接文件状态**：`git status --short` 干净、`git log -1` 与 Gitee 远端 `main` 一致（用户首次建仓 push 已完成，下一次 commit/push 仍需先问用户，不自动提交）。
2. **询问用户本轮优先级**：是处理上面的建议项 S1/S2（清理小尾巴并发布 `0.2.2`），还是启动存量迁移（建议先做 `activation-mint`，再讨论 KCM 形态统一），或是补一轮独立代码终审。
3. **若迁移 `activation-mint`**（工作目录 `~/codeing/TV project/kimi-plugins/activation-mint`，先读 `TV project/AGENTS.md` 与项目 `docs/DESIGN.md`）：
   - 建回滚包（managed 目录 tar、当前 `desktop-dist/tvmint` 目录、`index.html` 状态记录、记录 `index.html.bak-tvmint`）。
   - 建全量 UI 表面矩阵并先更新 DESIGN；保留业务安全逻辑（明文安全、SHA-256 指纹台账、原生桥外开、端口/版本占位符）不动。
   - 目标：官方 `managed` 安装为唯一分发方式（去掉 `index.html` 硬编码 `<script>` 依赖或把 loader 做成随官方开关自动 `mount/teardown` 的加载器 + 官方斜杠命令 `/activation-mint:...` 兜底）；`left-entry` 单色 SVG、图 1 官方 CSS 变量、`KPK-LIFECYCLE` 生命周期（本地后端只读 `/plugin-state` 返回官方 `enabled`），overlay/`web/` 走 `full-page` 与桥接 tokens 窄宽单列。
   - TDD RED → GREEN、版本 `1.1.1 → 1.2.0`（同步 manifest/package/app.js fallback/CHANGELOG）、`check.py` 与 `--require-registered` 全过、官方安装更新 → `Cmd+R` 后用 `kimi-cu` 截图矩阵逐项核销（含官方设置开关真实隐藏/恢复侧栏入口实测）。
4. **若迁移 KCM**：必须先和用户拍板「桌面包补丁机制 vs 官方插件托管」的统一架构（见 §2.1），建 `4.0.1.2` 基线回滚 zip 与全量 UI 触点矩阵，先更新 DESIGN 面板契约再改 `src/`（不手改 `dist`），版本四段号规则按其 `tests/release-sync.test.js` 与 `docs/REDEPLOY.md` 同步。
5. **全程纪律**：未经用户明确要求不 `git commit` / `git push`；不把 `~/.kimi-code` 下的配置备份、token、状态文件提交进 Git；老插件不迁移时保持其源码不动。

---

## 6. 常用验证与回滚命令速查

在 `/Users/guochao/codeing/kimi-plugin-kit` 下运行（Bash 显式带 `cwd`）：

```bash
# 全套测试（默认 python3 3.9 可跑）
python3 -m unittest discover -s tests -v

# 静态检查与语法检查
export PATH="$HOME/codeing/node/bin:$PATH"
for f in templates/*/loader.js tests/lifecycle-harness.mjs; do node --check "$f"; done
python3 scripts/check.py kimi.plugin.json templates/plugin-package/kimi.plugin.json \
  templates/*/loader.js templates/full-page/web/index.html templates/full-page/web/tokens-bridge.css

# 打包干净安装源（产物在 build/install-src 和 build/*.zip）
python3 scripts/install-plugin.py

# 源与已安装副本一致性 + 官方注册托管核验（只读）
python3 scripts/install-plugin.py --check
python3 scripts/install-plugin.py --check-registered
python3 scripts/check.py kimi.plugin.json --require-registered

# TOML 校验（用 3.12 的 tomllib）
/Users/guochao/.local/bin/python3.12 -c "import tomllib; tomllib.load(open('/Users/guochao/.kimi-code/config.toml','rb')); print('TOML OK')"
```

**回滚 / 停用资产位置**（均在仓库外 `~/.kimi-code/` 下，不会进入 Git/Gitee）：
- 停用本插件 Hook 的最简单方法：**桌面「设置 → 插件」把 `kimi-plugin-kit` 开关关掉**（立即停用 Hook，无需改配置）。
- 配置备份：`~/.kimi-code/config.toml.bak-kpk-migrate-1798024082`、`~/.kimi-code/config.toml.bak-kpi-final-1798022440`、`~/.kimi-code/config.toml.bak-kpi-probe-1798021872`（恢复前先对比之后是否有 KCM 等新增配置，优先只回退目标块而不是盲目覆盖整文件）。
- 项目/工作区记录备份：`~/.kimi-code/projects.json.bak-kpk-rename-1798037161`、`~/.kimi-code/workspaces.json.bak-kpk-rename-1798037161`。
- 旧 v0.1.0 Skill 归档与审计：`~/.kimi-code/kpk-rollback/kimi-plugin-ui-skill-0.1.0-1798024082.tar.gz`、`~/.kimi-code/kpk-rollback/v0.1.0-audit-archived.jsonl`。
