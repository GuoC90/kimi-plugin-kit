# kimi-plugin-kit（Kimi 插件工程规范）

`kimi-plugin-kit` 是一个 **Kimi Code 官方原生插件**（前身是 `kimi-plugin-ui` v0.1.0），把「插件 UI 官方对齐」扩展为完整的插件工程规范与双闸门质量工具，并提供插件自带的 Skill、官方斜杠命令和随官方开关启停的 Hook。

当前权威版本：`kimi.plugin.json` 的 `version`（`0.3.0`）。唯一设计文档见 [`docs/DESIGN.md`](docs/DESIGN.md)，视觉与机制速查见 [`references/visual-spec.md`](references/visual-spec.md)。

`0.3.0` 已对齐官方客户端 `1.8.0`：补入 `sessionStart`（会话启动注入技能）、`skillInstructions`（技能附带指令）、单 MCP 服务独立开关（`capabilities.mcpServers`）、MCP `transport` 推断与 OAuth、仓库子目录安装源（`#ref:子目录` 等）与 Marketplace 精确字段规范；并在检查器中新增对漏声明 `skills`、`sessionStart` 技能不存在、越界符号链接、`skills`/`agents` 非目录、`rootSkillFallback` 误写、双 manifest 遮蔽与 MCP transport/url 错误的检查（覆盖官方只报 warn 或直接静默跳过的坑）。同时明确 Hook 硬拦截必须用 `exit 2` 或 `exit 0` JSON `permissionDecision:"deny"`（`exit 1` 会被官方当执行错误放行）。

## 它能规范什么

- **官方注册与设置可见**：`kimi.plugin.json` 字段、`interface` 中英文显示与多语言、`skillOverrides`/`mcpOverrides`、禁用官方忽略字段（`tools`/`inject` 等），保证 `/plugins info` 零诊断。
- **官方「设置 → 插件」启停联动**：
  - Hook 走插件 manifest 的 `hooks`（关闭插件开关 → 官方 Hook 运行器自动移除；打开 → 自动恢复，运行中的桌面进程内即时生效）。
  - DOM 注入的左/右栏 UI loader 必须具备 `KPK-LIFECYCLE` 生命周期（`isPluginEnabled` 查询、`teardown` 清理 DOM 与定时器、挂载状态复位以支持重挂、轮询 + 前台触发），禁止偷官方 token；必须配官方 `commands` 斜杠命令兜底入口。
- **五类官方对齐 UI**：`left-entry`、`right-entry`、`session-info-entry`、`side-widget`、`full-page`，灰阶单色 SVG 与官方 `var(--*)` 字号/颜色/间距白名单。
- **工程与安全基线**：目录骨架与干净打包、配置卫生与用户数据目录隔离（不放 managed 安装目录）、保留 `enabled:false`、SemVer 版本与官方分发源、本地服务绑 `127.0.0.1` 与秘密保护、幂等降级与性能、自检命令与真机验收矩阵、客户端升级巡检。


## 第 0 条硬规则：所有插件都必须注册为官方插件管理

本 Skill 把「官方插件注册管理」定为一切插件建设的硬门槛（不只是建议）：
- 新建或迭代的任何插件都必须有 `kimi.plugin.json` 并经官方通道安装到 `plugins/managed/<id>`、登记进 `plugins/installed.json`，在官方「设置 → 插件」可见且由官方开关启停。
- 不允许把 `~/.kimi-code/skills/` 下的裸 Skill、只往 `desktop-dist/index.html` 塞 `<script>` 的脚本、手改 `installed.json` 或 `kimi -p` 模型代装当作官方插件交付。
- 插件自带 Hook 写 manifest `hooks`（随官方开关启停），并提供 `commands` 斜杠命令入口。
- Hook 硬拦截手动往 `desktop-dist/index.html` 新增 `<script>` 标签（`Edit`/`Write` 或 Bash 直写），即使已加载本 Skill 也不允许绕过官方插件托管；纯删除标签或非 script 修改不误拦。

交付前跑官方注册托管核验（只读，不改任何记录）：

```bash
python3 /Users/guochao/codeing/kimi-plugin-kit/scripts/check.py <目标插件>/kimi.plugin.json --require-registered
# 或
python3 /Users/guochao/codeing/kimi-plugin-kit/scripts/install-plugin.py --source-dir <目标插件源根> --check-registered
```

两者均校验 `KPK-REGISTERED-*`（官方 `installed.json` 登记、官方 `managed/<id>` 运行目录、布尔 `enabled` 字段、`commands` 声明、托管副本与源一致），不通过则 exit 1 并给出官方安装修法。

## 仓库结构（根即插件包根）

- `kimi.plugin.json`：官方插件清单（`skills`、`commands`、`hooks`、`interface`、多语言）。
- `skills/kimi-plugin-kit/SKILL.md`：随插件分发的规范 Skill。
- `commands/doctor.md`、`commands/check-ui.md`：官方斜杠命令 `/kimi-plugin-kit:doctor`、`/kimi-plugin-kit:check-ui <文件>`。
- `hooks/ui_guard.py`：三角色双闸门 Hook（`record-skill`、`pretool-edit`、`pretool-bash`），由 manifest `hooks` 调用，官方保证 `cwd` 为插件根并注入 `KIMI_PLUGIN_ROOT`。
- `scripts/ui_contract.py`、`scripts/check.py`：纯标准库规范检查器（支持 `kimi.plugin.json`、`.js`、`.html`、`.css`）。
- `scripts/install-plugin.py`：生成干净安装目录与 zip，以及 `--check` 核验源与官方 `managed/<id>` 副本一致（**绝不直接改写 `installed.json`**）。
- `templates/`：五套 UI loader 模板与 `templates/plugin-package/` 标准插件包骨架模板（含 `host/plugin-state.mjs` 只读启用状态接口示例）。

## 开发与测试（Python 3.9 兼容）

本机系统默认 `python3` 为 3.9.6；Node 在 `~/codeing/node/bin`（代码会自动查找常见路径）：

```bash
cd /Users/guochao/codeing/kimi-plugin-kit
python3 -m unittest discover -s tests -v
export PATH="$HOME/codeing/node/bin:$PATH"
for f in templates/*/loader.js; do node --check "$f"; done
node --check templates/plugin-package/host/plugin-state.mjs
python3 scripts/check.py kimi.plugin.json templates/plugin-package/kimi.plugin.json \
  templates/*/loader.js templates/full-page/web/index.html templates/full-page/web/tokens-bridge.css
```

## 打包与官方安装

1. 运行打包脚本生成干净安装源（自动排除 `.git`、`tests`、`docs`、`build`、`__pycache__`、`.DS_Store` 等）：

   ```bash
   python3 scripts/install-plugin.py
   ```

   产出：
   - 干净安装目录：`/Users/guochao/codeing/kimi-plugin-kit/build/install-src`
   - 可选 zip 包：`/Users/guochao/codeing/kimi-plugin-kit/build/kimi-plugin-kit-<version>.zip`

2. 用**官方原生通道**安装（任选其一，都会走官方 `PluginService.installPlugin` 复制到 managed 并写 `installed.json`）：

   - **桌面官方界面**：打开桌面 **设置 → 插件 → 自定义（Custom）**，点 **安装自定义插件**，在输入框填入 `/Users/guochao/codeing/kimi-plugin-kit/build/install-src`（源码确认该框支持本地目录路径），点 **安装**。此方式由当前桌面进程执行，内存立即生效。
   - **交互式 TUI（本机已实测通过）**：在交互式 `kimi` 终端界面输入 `/plugins install /Users/guochao/codeing/kimi-plugin-kit/build/install-src`，在官方第三方插件确认弹窗中选择 **Trust and install**（会显示 `Installed Kimi 插件工程规范 ... from local-path`）。随后按官方提示执行 `/reload` 或开新会话让桌面进程重载插件目录与 Hook。

   **重要提醒**：不要用 `kimi -p "/plugins install ..."` 当安装器——`-p` 非交互模式不会本地拦截该斜杠命令，而是把文本交给大模型自己写脚本拷贝（本项目实测踩过这个坑并已在规范中列为反例）。同样地，插件运行目录是 `managed/<id>` 副本，改源码后必须重新打包并重新走官方安装（官方安装会保留你原来的 `enabled` 开关状态）。

3. 校验源与已安装副本完全一致（只读，不写任何文件）：

   ```bash
   python3 scripts/install-plugin.py --check
   ```

## 在官方设置中启停本插件

- 打开本插件开关：本插件的规范 Skill、斜杠命令与 3 条 `ui_guard.py` Hook 生效。修改受控插件 UI 文件前需先在当前会话加载本插件规范 Skill（否则闸门 1 拦截并提示）。
- 关闭本插件开关：官方 Hook 运行器自动移除本插件 Hook（**不再拦截任何文件写入、也不再写状态**），本插件 Skill/斜杠命令按官方规则停用。无需手动编辑 `config.toml`。
- 源码有更新时：修改源仓后升 `kimi.plugin.json.version`（并同步 `VERSION`、`CHANGELOG.md` 顶条），重新运行 `python3 scripts/install-plugin.py` 打包，再到官方设置 Custom 安装重新安装（或 TUI `/plugins install ...`），然后执行 `python3 scripts/install-plugin.py --check` 确认一致。插件被关闭时 Hook 不会拦截更新。

## 手动运行检查器

```bash
python3 scripts/check.py /path/to/plugin/kimi.plugin.json /path/to/loader.js /path/to/web/index.html
```

每条违规输出 `[KPK-...]` 规则编号、问题与修法；全部通过 exit 0，存在违规 exit 1，用法/路径错误 exit 2（部分有效部分路径不存在但有违规也返回非 0）。

## 边界与限制

- Hook 是**轻量硬拦截而非绝对安全屏障**：客户端对 Hook 超时（5s）/崩溃/信号中断按 fail-open 放行；脚本内未预期异常也兜底 exit 0。`pretool-bash` 只拦明显的重定向/`tee`/`sed -i` 覆写，不解析所有混淆 shell。
- 找不到 node 时跳过 `node --check`，其余静态契约照常检查。
- 本机实测插件内规范 Skill 在 Skill 列表中以 `kimi-plugin-kit` 显示并可通过 `Skill(skill="kimi-plugin-kit")` 加载；`record-skill` 同时兼容带插件前缀的写法。

## 回滚与恢复

- **停用新插件**：桌面「设置 → 插件」把 `kimi-plugin-kit` 开关关掉即可（Hook 立即不再运行）。
- **配置回滚备份**：`~/.kimi-code/config.toml.bak-kpk-migrate-<ts>`（迁移前配置，含旧的全局 Hook）以及更早的 `config.toml.bak-kpi-*`。由于运行中的桌面不会自动重读外部改写的配置文件以外的插件记录，恢复配置备份后用 `/reload` 或重启客户端。
- **旧 v0.1.0 纯 Skill 文件归档**：`~/.kimi-code/kpk-rollback/` 下的 `kimi-plugin-ui-skill-0.1.0-*.tar.gz`，解压到 `~/.kimi-code/skills/` 即可恢复旧 Skill 文件（如需旧全局 Hook 另需从备份恢复对应配置项）。
