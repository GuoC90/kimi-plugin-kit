# kimi-plugin-kit（Kimi 插件工程规范）

`kimi-plugin-kit` 是一个 **Kimi Code 官方原生插件**，提供插件官方注册与启停、五类官方对齐 UI 契约、DOM 入口生命周期、对称打包与秘密扫描、以及由官方开关统一启停的防呆与契约检查 Hook。

当前权威版本：`kimi.plugin.json` 的 `version`（`0.8.1`）。唯一设计文档见 [`docs/DESIGN.md`](docs/DESIGN.md)，视觉与官方机制速查见 [`references/visual-spec.md`](references/visual-spec.md)。

## 两条入口路线（先分清官方事实）

官方 1.8.0 manifest **没有**自动把插件 loader `.js` 加载进主界面渲染进程的字段（`inject` 等字段被官方忽略并报 `info` 级诊断）。本工具包如实区分两条路线：

- **路线 A（纯官方能力，新建插件优先）**：`commands` + `mcpServers`/`skills`/`hooks` 等官方原生能力，页面经内置浏览器或外部浏览器打开。零 DOM 注入、无需 `/plugin-state`，官方开关 100% 管理。
- **路线 B（官方托管 + DOM 增强）**：插件包官方装进 `managed` 管理官方能力与开关；DOM loader 依赖宿主 `<script>` 引导标签加载，并用本地只读 `/plugin-state` 联动官方 `enabled` 做 `mount`/`teardown`，同时提供官方 `commands` 兜底。引导标签可能被客户端升级或重部署抹掉，需显式维护恢复并刷新宿主页面（`Cmd+R` 由用户方便时自己按）。

**存量适配纪律**：默认保留用户已有产品入口与交互设计；删改入口或切换路线必须先经用户明确同意，严禁为过检查自行改产品设计。

## 第 0 条硬规则：所有插件必须官方注册托管

- 新建或迭代的插件必须有合法 `kimi.plugin.json`，经官方通道安装到 `plugins/managed/<id>` 并写入 `plugins/installed.json`（脚本绝不手写 `installed.json`），在「设置 → 插件」可见可启停。
- 插件自带 Hook 写 manifest `hooks`（随官方开关启停），不写全局 `config.toml`。
- 推荐用本工具包的一键官方 TUI 安装器（自动打干净临时安装源、后台 pty 驱动官方 `kimi` TUI `/plugins install`、处理 `Trust this folder` / `Trust and install` 默认光标差异、支持含空格路径不加引号传入、核验安装后 `enabled` 保留与文件一致，全程不直接写 `installed.json`）：

  ```bash
  python3 <本工具包根>/scripts/install-plugin.py --source-dir <目标插件源根绝对路径> --install
  ```

  也可手动走桌面「设置 → 插件 → 自定义（Custom）」本地目录安装，或交互式 TUI `/plugins install <路径>`（TUI 内卸载子命令是 `/plugins remove <id>`，不是 `uninstall`）。

## full-page 无顶栏与左栏点击进出

左侧栏固定露出，`full-page` overlay 紧贴左栏右缘、占满右侧全部空间（`top/right/bottom:0`，左缘 `getSidebarRight()` 动态同步），**去掉顶部栏**（不再有标题栏、「在独立窗口打开」「返回对话」按钮）。点击左栏插件入口一次进入、再点一次退出（或按 `Esc` 退出），通过 `kpi-left-entry:toggle` 与 `kpi-fullpage:state` 双向事件同步开关与按钮 `.is-open`/`aria-pressed` 高亮；单例 iframe 隐藏切换保留页面状态。

## 检查器与打包核验命令

```bash
# 一键检查整个插件目录（manifest + loader + 页面 + 后端脚本按角色分类；.mjs 后端脚本只查语法不套 loader 规则）
python3 <本工具包根>/scripts/check.py <目标插件目录>

# 交付门禁：检查目录 + 官方注册托管核验（含 DOM loader 的 commands 兜底与可选 entryPayload 三方载荷核验）
python3 <本工具包根>/scripts/check.py <目标插件目录> --require-registered

# 源与官方 managed 副本一致且已登记（--source-dir 默认当前目录，建议显式传目标源根）
python3 <本工具包根>/scripts/install-plugin.py --source-dir <目标插件源根> --check
python3 <本工具包根>/scripts/install-plugin.py --source-dir <目标插件源根> --check-registered
```

### 打包与注册核验特性

- **对称 denylist（非正向目录白名单）**：默认排除 `.git`、`.gitignore`、`.kpkignore`、`__pycache__`、`*.pyc`、`.DS_Store`、`*.log`、顶层 `build/`/`tests/`/`docs/`、`.env`/`.env.*`（保留 `.env.example`）和私钥文件模式；支持 `.kpkignore` 追加排除插件本地数据。**保留** `host/`、`web/`、`desktop/`、`package.json`、`LICENSE*`、`node_modules` 等合法运行文件。
- **符号链接**：本打包器为保证源与 `managed` 哈希集合精确比对，拒绝打包符号链接（含根内软链，`KPK-PACK-SYMLINK`），请放真实文件。
- **秘密扫描（`KPK-PACK-SECRET`）**：打包前检测 PEM 私钥头与常见云密钥 ID 明文，命中拒绝打包且不回显秘密。
- **版本镜像**：`VERSION`/`CHANGELOG.md` 存在即校验与 manifest 版本一致，不强制其他插件多建镜像；本仓库自身保留并测试强制两者一致。
- **`entryPayload` 三方载荷核验**：插件根可选 `kpk.config.json` 配置 `entryPayload`（`source`、`payloadFile`、`tagSrcIncludes`）后，`--require-registered` 自动核对源 loader 与 `desktop-dist` 实际载荷字节一致，且 `index.html` 引导标签 `src` 非外部 URL、解析后本地路径正好指向 `payloadFile`（`KPK-ENTRY-PAYLOAD`）。

## 双闸门 Hook 与规则分级（manifest 声明，共 4 条 Hook）

`kimi.plugin.json` 声明 4 条 `ui_guard.py` Hook（`timeout: 5`，随官方开关启停）：

- `PostToolUse`（`^Skill$`）`record-skill`：Skill 工具成功加载后记录会话闸门 1 状态。
- `PreToolUse`（`^(Edit|Write)$`）`pretool-edit`：
  - 对真实宿主 `.app` 的 `desktop-dist/index.html` 防呆拦截**新增脚本 URL**（改已有标签 `?v=` 参数、加属性或删除标签不拦）；
  - `loader`/`page` 文件先过闸门 1 再过闸门 2 完整预览契约检查；`script`（后端脚本）只查 JS 语法；`style` 级建议与精确豁免项不阻断并写审计。
- `PreToolUse`（`^Bash$`）`pretool-bash`：窄拦重定向/`tee`/`sed -i` 绕过 Edit/Write 预览检查直写受控 loader，以及 Bash 直写塞 `<script>` 到真实启动页。
- `SessionEnd` `cleanup-session`：会话结束清理闸门 1 状态文件（写状态时也会顺手清理 7 天以上过期状态；审计日志 5MB 有界轮转）。

**闸门 1 提示与自证**：Skill 调用提示使用命名空间全名（`kimi-plugin-kit:kimi-plugin-kit`，以当前列表为准）。由于官方在用户斜杠/提及激活 Skill（`origin.kind = skill_activation`）时**不触发任何 Hook 事件**，若全文已在上下文却被闸门 1 拦，可直接自证：

```bash
python3 <本工具包根>/scripts/check.py <目标文件或manifest> --session-id "${KIMI_SESSION_ID}"
```

闸门 1 不与 kit 小版本号死绑；闸门 2 每次都用当前安装目录的最新 `ui_contract.py` 实时检查写入预览。Hook 是防呆与契约护栏，**不是阻止任意子进程写盘的安全沙箱**（详见 `docs/DESIGN.md`）。

**规则分级与业务豁免**：
- 核心单色线性 SVG、官方字号/字重/颜色/背景 token、生命周期与结构规则为 `error` 级（Hook 硬拦）。
- 仅 `KPK-STYLE-LABEL`（中文 label 建议 2–6 字）与 `KPK-PAGE-STYLE`（页面桥接 CSS / 窄宽断点建议）为 `style` 级（Hook 不拦，`check.py` 默认仍报告，`--no-style` 过滤）。
- 业务功能状态色确需局部偏离 `error` 视觉规则时，不删功能提示，在文件内写精确规则号注释：`/* @kpk-style-exempt: KPK-SVG-COLOR 业务理由 */`（不支持 `*`）。Hook 放行并记审计；`check.py` 默认仍严格报告，需要按豁免视图核对时加 `--respect-exemptions`。

## 五类官方对齐 UI 与骨架模板

- `templates/left-entry/loader.js`：对齐 1.8.0 真实 DOM `aside.side > div.col > .sidebar-actions`，直接把按钮本体插到 `button.search` 后并带 `grid-column: 1 / -1`；点击派发 `kpi-left-entry:toggle` 并监听 `kpi-fullpage:state` 同步 `.is-open`/`aria-pressed`。
- `templates/{right-entry,session-info-entry,side-widget,full-page}/`：五类契约与生命周期模板统一实现 1.5s 状态查询超时、`plugin` 防串台、`teardown` 完整清理与 20 次有界挂载重试；其中 `full-page` 为无顶栏、占满左栏右侧空间的单例 iframe overlay。
- `templates/plugin-package/`：可直接复制打包的标准骨架（含 `VERSION`/`CHANGELOG.md`、多语言、`commands`、Hook 幂等拉起的 `host/plugin-state.mjs`）。
- `testing/lifecycle-harness.mjs`：**随官方包分发**的零依赖生命周期/位置/竞态/超时运行时测试 harness，其他插件可直接用 Node 跑自己的 loader（用法：`node testing/lifecycle-harness.mjs <loader.js路径> <left|right|sit|widget|page>`；左栏与整页联动端到端测试用 `node testing/lifecycle-harness.mjs <left-loader.js> combo <full-page-loader.js>`）。

## 仓库结构与开发测试

仓库根即插件包根，目录包含：`kimi.plugin.json`、`VERSION`、`CHANGELOG.md`、`README.md`、`skills/`、`commands/`、`hooks/`、`scripts/`、`locales/`、`references/`、`templates/`、`testing/`，开发态另有 `tests/` 与 `docs/`（不进安装包）。

在仓库根运行（Python 3.9 标准库即可；测试脚本会自动查找 `node`，或通过 `KPK_NODE_BIN` 指定）：

```bash
python3 -m unittest discover -s tests -v
for f in templates/*/loader.js testing/lifecycle-harness.mjs; do node --check "$f"; done
node --check templates/plugin-package/host/plugin-state.mjs
python3 scripts/check.py .
python3 scripts/check.py templates/plugin-package
```

GitHub Actions（`.github/workflows/ci.yml`）在 push 到 `main`、PR 与手动触发时，于 Python 3.9/3.12 矩阵自动运行上述检查，并额外执行打包与 zip 内容/denylist 校验；`.github/` 已通过 `.kpkignore` 排除在安装包之外。

## 打包与在官方设置中启停

1. 只生成发布目录与 zip（不安装）：`python3 scripts/install-plugin.py` → 产出 `build/install-src/` 与 `build/kimi-plugin-kit-<version>.zip`（原子替换，成功后不残留 `.prev-*` 备份目录；若旧构建目录混入了非包文件则保留备份以免误删用户文件）。
2. 官方安装更新：`python3 scripts/install-plugin.py --install`，或手动桌面「设置 → 插件 → 自定义」安装 `build/install-src`。
3. 启停：在「设置 → 插件」关闭 `kimi-plugin-kit` → 官方自动停用全部 4 条 Hook 并停用 Skill/commands 等官方声明能力，不再拦截任何写入；重新开启即恢复。若刚更新了插件文件，建议按官方提示 `/reload` 或开新会话让所有目录缓存完全收敛。
