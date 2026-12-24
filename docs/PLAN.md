> **【历史归档 · 非现行规范】** 本文为 v0.1.0 初始实施计划存档，仅作历史记录保留（其中 `scripts/sync-skill.py`、`VERSION` 为唯一版本源、独立 `SKILL.md`、overlay 顶栏按钮、`kpi-ui` 标记等均为早期方案，均已过时或被后续版本取代）。当前唯一权威设计文档为 `docs/DESIGN.md`，现行规范见 `skills/kimi-plugin-kit/SKILL.md` 与 `references/visual-spec.md`，版本权威源为 `kimi.plugin.json.version`。

# Kimi Code 插件 UI 统一规范（官方视觉对齐 + Skill + PreToolUse 双闸门 Hook + 存量迁移）

> 本文件只保存计划。按用户要求，当前阶段不修改任何业务代码、不写入 `config.toml`、不改 `~/.kimi-code` 下任何现有文件；实施须待本计划批准后开始。

## 1. Context 与已确认口径

现状：Kimi Code 桌面端没有原生的「插件左侧栏入口」manifest 字段，各插件往 `/Applications/Kimi Code.app/Contents/Resources/desktop-dist/index.html` 注入 `<script src="/<ns>/loader.js?v=...">`，在 SPA 内手写 DOM/CSS。`activation-mint` 的 loader 自写了青绿色 `#24bfa4` 描边 SVG、自己的按钮圆角/字号/状态点 CSS 和 overlay 顶栏；KCM 侧栏面板也有自己的一套样式。导致侧栏风格不统一、颜色杂乱、易反复返工。

用户确认的口径（累计三轮对话拍板）：
1. **约束范围**：凡以左侧栏或右侧栏为入口（图标、文字、点击动作）的代码、会话详情面板中的入口、侧栏常驻小面板上的元素，以及整页插件页面，都要遵循统一 Skill，并且**视觉规格向官方原生组件看齐**。
2. **参照标准（用户提供了 3 张官方截图，已逐张核对并从桌面端 `desktop-dist` 官方 CSS/JS 中挖出真实 class 与样式值）**：
   - **图 1 左侧栏入口**：参照官方左侧栏顶部「新建会话」`.btn-new-chat` /「搜索」`.search` 按钮（间距、字体、字号、字重、行高、圆角、颜色、hover、focus）。
   - **图 2 右侧栏入口**：参照官方 `PanelLauncher` 启动列表（「改动/浏览器/终端/文件/侧边聊天」带快捷键那一组），组件源码 `PanelLauncher` 容器 `.pl` + 官方按钮 `.ui-button`（`mt` 组件，`size="md"`）+ `<Icon size="sm">` + `.ui-kbd.pl-kbd`。
   - **图 3 会话详情中的入口（新增独立类别）**：右侧「会话详情」`SessionInfoPanel`（`<aside class="session-info">`）里的「可打开」`SessionInfoTabs` 列表（`.sit-section` / `.sit-label` / `button.sit-link`），以及会话详情面板内通用元素的字号/图标色规范。
   - **侧栏常驻小面板（KCM）**：除侧栏挂载与交互规范外，**面板上的元素字体、字号、大小必须与官方保持一致**（统一引用官方 `--font-ui`、`--text-*`、`--weight-*`、`--space-*`、`--color-*`、`--p-ic-*` 变量）。
3. **图标颜色（独立美观判断，不盲从）**：采用**官方黑白灰单色（灰阶）体系**，图标一律 `stroke="currentColor"` 或继承官方文字色变量，**禁止彩色 SVG 图标与彩色描边**。理由：图 1 图标与文字同为深色 `var(--color-text)`；图 2 激活项「文件」图标为深色、未激活项为灰色；图 3 `.sit-link` 官方 CSS 明确写死图标 `color: var(--color-text-faint)`、文字 `color: var(--color-text-muted)`——官方本身就是灰阶单色，靠灰度深浅区分层级，深色模式自动反色，最干净且不跟官方蓝色强调色/进度条彩色打架。`activation-mint` 现有的青绿 `#24bfa4` 图标和常驻彩色圆点在迁移时去掉彩色，未清除明文等异常提醒改为按需出现的短文字状态（默认无提醒时不显示彩色元素）。
4. **Hook 双闸门硬拦截**：① 当前会话未成功加载本 Skill 就写受控文件 → 拦截；② 写入前对修改后的完整文件内容跑契约检查（图标颜色单色规则也在检查项内），违反 → 拦截并列出全部违规项与修法。
5. **工程形态**：独立 git 仓库 `~/codeing/kimi-plugin-ui` 管理源码/测试/`docs/DESIGN.md`/版本；通过 **`scripts/sync-skill.py` 镜像同步脚本**部署到 `~/.kimi-code/skills/kimi-plugin-ui`（**不用软链接**——本机 `~/.kimi-code/skills/coding-flow` 实测就是真实目录而非软链，且有安装器拒绝软链目录的历史教训；`config.toml` 的 hook `command` 指向已安装目录 `~/.kimi-code/skills/kimi-plugin-ui/hooks/ui_guard.py`，与本机 `coding-flow` hook 的引用方式一致）。
6. **存量迁移**：`activation-mint` 与 `kimi-code-monitor-gc`（KCM）本次**全部改到符合新规范**，不设白名单豁免；迁移前先建全量 UI 表面清单与验收矩阵逐项核销。
7. **前次评审 4 条非阻塞建议已全部纳入计划正文**（见 §3.2、§4B、§5/§6 恢复点、§4B-4 场景 A 次数上限与预览/落盘 sha256 一致性验收），并在 §9 记录评审历史。
8. 细节习惯：本机无系统 Node，node/npm 命令须 `export PATH="$HOME/codeing/node/bin:$PATH"`；新 Skill 文档中称呼用户统一写「用户」，不用「老板」；未经用户明确要求不做 `git commit` / `git push`。

## 2. 官方基准视觉数值（已从当前安装客户端 CSS 提取，作为规范基线）

客户端升级时实施第 2 步须复核一次这些变量值是否仍一致；规范中优先要求**直接引用官方 CSS 变量名**，只有插件 `web/` 页面在 iframe 内（跨文档读不到宿主变量）时才用桥接 tokens CSS 落同一组数值。

### 2.1 通用 token（值来自 `desktop-dist/assets/*.css`）
- 间距：`--space-05: 2px`、`--space-1: 4px`、`--space-1-5: 6px`、`--space-2: 8px`、`--space-3: 12px`、`--space-4: 16px`、`--space-5: 20px`、`--space-6: 24px`
- 字号（`--ui-shift = calc(var(--base-font, 14px) - 14px)`，默认 0，随用户字体设置缩放）：
  - `--text-xs: var(--ui-c1)` = `calc(12px + var(--ui-shift))`（默认 **12px**）
  - `--text-sm` = `calc(var(--ui-b2) - 1px)`（默认 **13px**）
  - `--text-base: var(--ui-b2)` = `calc(14px + var(--ui-shift))`（默认 **14px**）
- 字重与行高：`--weight-regular: 400`、`--weight-medium: 500`；`--leading-tight: 1.25`
- 字体族：`--font-ui: var(--user-font-ui, -apple-system), var(--font-ui-system)`（引用变量，不另写字体栈）
- 圆角：`--radius-xs: 4px`、`--radius-sm: 6px`、`--radius-md: 8px`；按钮圆角用 `var(--radius-button)`（DOM 内可用）或桥接为 `--radius-md`
- 图标尺寸：`--p-ic-md: 16px`、`--p-ic-sm: 14px`；小图标按钮容器 `--icon-button-sm: 26px`
- 颜色（浅 / 暗模式官方值，规则一律写 `var(--xxx)`，禁止写死 hex/rgba）：
  - `--color-text`：浅 `rgba(0,0,0,.9)` / 暗 `rgba(255,255,255,.84)` 系（主文字、左栏一级入口文字与图标色）
  - `--color-text-muted`：浅 `rgba(0,0,0,.6)` / 暗 `rgba(255,255,255,.56)`（列表入口文字色）
  - `--color-text-faint`：浅 `rgba(0,0,0,.45)` / 暗 `rgba(255,255,255,.42)`（次级列表图标色、辅助说明、disabled 色）
  - `--color-hover`：浅 `rgba(0,0,0,.03)` / 暗 `rgba(255,255,255,.05)`（hover 背景；`aside.side` 内 `--sb-hover` 即它）
  - `--color-selected`：浅 `rgba(0,0,0,.05)` / 暗 `rgba(255,255,255,.1)`（选中背景）
  - `--color-line`：浅 `rgba(0,0,0,.2)` / 暗 `rgba(255,255,255,.18)`；分割线粗 `var(--p-hairline)`
  - 背景：`--color-sidebar-bg`（`#f9fbfc` / `#0d0d0d`）、`--color-bg`（`#ffffff` / `#121212`）
  - 焦点环：`--p-focus-ring: 0 0 0 var(--p-focus-ring-w) var(--color-accent-soft)`（`box-shadow: var(--p-focus-ring)`，`outline:none`）
  - 过渡时长：`--duration-fast: .12s`、`--duration-base: .16s`
- 官方快捷键键帽 `.ui-kbd`（组 `display:inline-flex; align-items:center; gap:3px`）与 `.ui-kbd__key`（`min-width:18px; height:18px; padding:0 5px; border:var(--p-hairline) solid var(--color-line); border-radius:var(--radius-xs)`（4px）`; background:transparent; color:inherit; font-family:var(--font-ui); font-size:12px`）：若插件按钮带快捷键提示，**复用这套 `.ui-kbd`/`.ui-kbd__key` 类结构与数值**，左栏一级按钮内遵循官方 `margin-left:auto` + 默认 `opacity:0`、hover/focus-visible 时 `opacity:1` 的规则。

### 2.2 五类 UI 表面契约（契约标记 `@kpi-ui kind=<类别>`）

JS 文件头写 `/* @kpi-ui kind=<kind> */`（kind ∈ `left-entry` | `right-entry` | `session-info-entry` | `side-widget` | `full-page`），HTML 页面写 `<meta name="kpi-ui:kind" content="full-page">`。所有注入 DOM 的 loader 代码还必须：① 有 `window.__<ns>Loaded` 幂等守卫；② 图标统一 `16px`（`--p-ic-md`，特殊紧凑处 `--p-ic-sm` 14px）线性 SVG，`stroke="currentColor"`、`stroke-width` 统一（如 `1.5`）、`stroke-linecap="round" stroke-linejoin="round"`，**SVG 片段内禁止出现彩色 `stroke="#..."` / `fill="#..."`（`none` 除外）**，由 CSS `color` 控制单色；③ 颜色、字号、字体、间距、圆角、hover 背景、focus 样式只引用 §2.1 的官方变量（不允许自定义 15px/10px 等脱轨字号或彩色按钮背景）。

1. **`left-entry`（左侧栏一级按钮入口 —— 对齐图 1 `.btn-new-chat` / `.search`）**
   - 官方选择器锚点：`aside.side` → `aside.side > .col`（锚点优先级跟官方布局：`button.search` 之后或 `.side-footer` 之前固定区域，具体由模板统一定死一个位置）。
   - 按钮结构：`<button type="button" class="<ns>-side-entry">` + `<svg ...>`（`flex:none`）+ `<span class="<ns>-side-label">文字</span>` + 可选快捷键组；文字 2–6 个汉字、非空、省略号截断（`overflow:hidden; text-overflow:ellipsis; white-space:nowrap`），有点击动作（`addEventListener('click', ...)`）。
   - 样式精确对齐官方：
     - `display:flex; align-items:center; gap:var(--sb-gap)`（即 `var(--space-2)` 8px）; `width:100%; min-width:0;`
     - `padding:8px calc(var(--sb-pad-x) - var(--sb-inset))`（左右各 8px 内缩，与官方 `.btn-new-chat` 同式）
     - `border:none; border-radius:var(--radius-sm)`（6px）; `background:transparent;`
     - `color:var(--color-text)`（图标 `color:inherit` 或 `color:var(--color-text)` 同色）
     - `font-family:var(--font-ui); font-size:var(--text-sm); font-weight:var(--weight-medium); line-height:var(--leading-tight); text-align:left; cursor:pointer`
     - `:hover { background: var(--sb-hover) }`（或 `var(--color-hover)`）
     - `:focus-visible { outline:none; box-shadow: var(--p-focus-ring) }`
     - 激活态（若对应整页打开）：`.is-open` 背景 `var(--sb-selected)`（`color-mix(in srgb, var(--color-selected) 75%, transparent)`）或 `var(--color-selected)`，文字与图标仍为 `var(--color-text)`，**不用彩色底或彩色图标**。

2. **`right-entry`（右侧栏/面板启动入口 —— 对齐图 2 `PanelLauncher`）**
   - 官方参照：`.pl`（`display:flex; flex-direction:column; justify-content:center; gap:var(--space-3)`（12px）`; width:min(288px,100%); margin-inline:auto; padding:var(--space-2) 0`；若挂在自定义右侧窄轨内则 `width:100%` 自适应），列表行参照官方 `.ui-button.ui-button--md`。
   - 每行结构：`<button type="button" class="<ns>-right-entry">` + 图标（`--p-ic-sm` 14px 或 `--p-ic-md` 16px，单色线性）+ 文字 span + 可选快捷键 `.ui-kbd`（右对齐 `margin-left:auto`，行内用官方 key 尺寸样式）。必须有点击动作与 `:disabled` 态支持。
   - 样式精确对齐官方 `.ui-button--md`：
     - `height:32px; min-width:0; width:100%; display:flex; align-items:center; padding:0 10px;`（带图标时 `padding-left:var(--space-2); padding-right:10px`）`; gap:var(--space-1)`（4px）
     - `font-family:var(--font-ui); font-size:var(--text-base)`（14px）`; line-height:20px; border-radius:var(--radius-md)`（8px）
     - 默认态：文字与图标 `color:var(--color-text-muted)`（或 `var(--color-text)`，模板统一取官方未激活按钮的色值变量，禁止彩色）；`background:transparent`（若官方变体有底则跟模板统一变量 `--color-fill-1`）
     - 当前激活/选中项（图 2 的「文件」态）：`background:var(--color-fill-1)`（或 `--color-hover`）+ `color:var(--color-text)`，图标随之为深色；未激活项保持灰阶。
     - `:hover:not(:disabled)`：`background:var(--color-hover)`；`:focus-visible`：`box-shadow:var(--p-focus-ring); outline:none`；`:disabled`：`color:var(--color-text-faint)`。
     - 挂载锚点：若往宿主右侧栏 DOM 注入，选择器常量在实施第 2 步实测官方右栏容器后写入 `visual-spec.md` 与模板；若通过官方入口打开内置右侧浏览器面板，则用 `mcp__desktop_browser__run` 打开本地页面并遵守 `full-page` 窄宽规则。

3. **`session-info-entry`（会话详情面板中的入口 —— 对齐图 3 `SessionInfoTabs` `.sit-*`，新增类别）**
   - 适用场景：往会话详情面板（`aside.session-info`）内、或任何插件自建的「分组 + 多行入口列表」（分组标题 + 多行「图标 + 文字」）中放入口。
   - 官方参照结构：
     - 外层容器对齐 `aside.session-info`（侧栏模式宽 `280px`、`background:var(--color-bg)`、左分隔线 `border-left:var(--p-hairline) solid var(--color-line)`、`color:var(--color-text)`、`font-family:var(--font-ui)`；插件自建区块若嵌在会话详情内则不加重复外框）。
     - 分组 `section`：`padding:var(--space-3) var(--space-4) var(--space-4)`（上 12 / 左右 16 / 下 16）；相邻分组顶部分隔线高 `var(--p-hairline)`、色 `var(--color-line)`、左右各留 `16px`（`right:16px; left:16px`）。
     - 分组标题：对齐 `.sit-label`（`min-height:32px; display:flex; align-items:center; gap:var(--space-2); color:var(--color-text); font-size:var(--text-xs); font-weight:var(--weight-regular)`，12px/400）。
     - 入口行 `button`：对齐 `.sit-link`（`min-height:28px; display:flex; align-items:center; gap:var(--space-2)`（8px）`; border:0; border-radius:var(--radius-md)`（8px）`; background:transparent; color:var(--color-text-muted); font-size:var(--text-xs)`（12px）`; text-align:left; cursor:pointer`）；左右内边距 `padding:0 var(--space-2)`（8px），行间距 `2px`（`var(--space-05)`），并通过负外边距（如官方 `margin:2px -8px; width:calc(100% + 16px)`）让图标左缘与分组标题左缘严格对齐在 16px 网格线上。
     - 行内图标：`16px`（`--p-ic-md`），**颜色 `color:var(--color-text-faint)`**（这就是图 3 图标浅灰的官方规则 `.sit-link > .kw-icon { color: var(--color-text-faint) }`），文字 `flex:1; min-width:0` + 省略号截断。
     - 状态：`:hover:not(:disabled)` 仅加 `background:var(--color-hover)`（不改成彩色文字/图标）；`:focus-visible { outline:none; box-shadow:var(--p-focus-ring) }`；`:disabled { color:var(--color-text-faint); cursor:default }`；disabled 行图标同步 `color:var(--color-text-faint)`。
   - 会话详情面板内其他通用信息元素（如图 3 顶部「codeing / 非 Git 目录」行、「上下文」标题与说明文字）：文字色 `var(--color-text-muted)`、辅助图标色 `var(--color-text-faint)`、标题/说明字号 `var(--text-xs)`（12px）、行高/行最小高 28–32px、间距 `var(--space-2)`（8px），与官方 `.sif-line` / `.sif-ico` 一致。

4. **`side-widget`（侧栏常驻小面板 —— KCM 面板，新增「字体字号与官方一致」硬规则）**
   - 挂载与外层：根节点挂在 `aside.side > .col` 的 `.side-footer` 之前（KCM 现有挂载语义保留），有幂等守卫与契约标记。
   - **官方字体字号硬约束（直接回应用户第 5 点）**：面板根容器 `font-family:var(--font-ui)`，内部所有文本元素**只允许使用官方字号变量** `var(--text-xs)`（12px）、`var(--text-sm)`（13px）、`var(--text-base)`（14px）及官方大标题变量（若用到需列入白名单），字重只用 `400`/`500`（`var(--weight-regular)`/`var(--weight-medium)`），颜色只用 `var(--color-text)` / `var(--color-text-muted)` / `var(--color-text-faint)`；间距用 `--space-*` 倍数（4/8/12/16），圆角用 `--radius-xs`（4px）/`--radius-sm`（6px）/`--radius-md`（8px）；图标按钮尺寸对齐 `--icon-button-sm`（26px），内部图标 16px（`--p-ic-md`）或 14px（`--p-ic-sm`）。迁移时 KCM 现有写死的脱轨字号（如有 10px/11px/15px 等）必须改成上述官方变量（数字密集区可用 `font-variant-numeric: tabular-nums` 保证对齐，字号仍走变量）。
   - 标题行/模块头/徽标/点击动作子项规范（供全量矩阵核销）：
     - 模块标题行：图标 `var(--color-text-faint)` 或继承标题色（单色），标题文字 `var(--color-text)`、字号 `var(--text-xs)` 或 `var(--text-sm)`（同一面板统一选一档，KCM 统一用模板指定档）、高度与内边距对齐官方模块头节奏。
     - 可点击元素（标题、徽标、图标按钮、菜单触发器）：使用 `<button type="button">` 或带 `role="button" tabindex="0"` + Enter/Space 键盘触发的统一 helper；hover 背景 `var(--color-hover)`、选中背景 `var(--color-selected)`、focus `box-shadow:var(--p-focus-ring)`；图标与文字颜色一律走灰阶变量，不为单个模块自定义彩色图标按钮（KCM 数据可视化内部的图表色/上下文进度条色等业务数据色不动，只规范入口/按钮/图标/文字 UI 色）。
     - 不强行把 KCM 各业务数据卡片改成普通文字按钮，也不改变拖拽/隐藏编辑模式与本地特性（双账号、账期、宠物、月卡等）。

5. **`full-page`（整页插件页面：宿主 overlay 骨架 + `web/` 页面本体）**
   - 宿主 overlay（loader 内）：`role="region"` + 非空 `aria-label`；避开左栏宽度（共享 `getSidebarRight()` 偏移）；背景 `var(--color-bg)`（深色不刺眼）；顶栏（高度/内边距对齐官方面板头，模板给固定 token 值）含标题（`var(--font-ui)`、`var(--text-sm)` 或 `var(--text-base)`、`--weight-medium`、`var(--color-text)`）、状态文字（`var(--text-xs)`、`var(--color-text-muted)`）、「在独立窗口打开」与「返回对话 (Esc)」按钮（按钮样式用官方次级按钮度量：高 28–32px、圆角 `var(--radius-md)`、`background:transparent` 或 `var(--color-fill-1)`、`color:var(--color-text)`、hover `var(--color-hover)`）；支持 `Esc` 返回；单例 `<iframe>`，切换隐藏而不销毁保留页面状态；统一 z-index 变量。顶栏按钮图标同样单色 `currentColor`。
   - `web/` 页面：`<meta name="viewport" ...>`、`<meta name="color-scheme" content="light dark">`、非空 `<title>`（与入口名称一致）、`<meta name="kpi-ui:kind" content="full-page">`；引入共享桥接 tokens CSS（`tokens-bridge.css`，内含 §2.1 全部 `--space-*`/`--text-*`/`--color-*`/`--radius-*`/`--p-ic-*`/`--font-ui` 的浅/深色精确数值，并在 `data-theme` 或 `prefers-color-scheme: dark` 下切到官方暗色值）；页面基础字体 `var(--font-ui)`、字号只用上述档位、颜色走桥接变量；窄宽 `< 560px`（内置右侧浏览器面板宽度）自动切换为单列自适应、无横向溢出（`min-width:0`、表格/长行可滚动容器内滚）。

## 3. 新独立仓库 `~/codeing/kimi-plugin-ui`（源码与规范源）

### 3.1 文件与版本
- `.gitignore`：`__pycache__/`、`*.pyc`、`.DS_Store`、构建临时目录。
- `VERSION`：唯一权威版本源，初值 `0.1.0`；脚本运行时读取，无第二份硬编码版本常量；`CHANGELOG.md` 顶部条目 == VERSION，测试守护一致。
- `CHANGELOG.md`：`0.1.0` 记录初版官方对齐规范与五类契约。
- `docs/DESIGN.md`：**写代码前先创建**，描述目标、官方基准数值来源与复核规则、五类契约、单色图标规则、Hook 状态机与数据流、同步部署机制、回滚方案、fail-open 边界。
- `SKILL.md`：frontmatter 显式 `name: kimi-plugin-ui`、清晰 `description`、`whenToUse`（覆盖 Kimi Code 插件、左侧栏/右侧栏入口、会话详情入口、侧栏小面板、插件整页、sidebar、PanelLauncher、loader.js、`kimi.plugin.json` 等触发词）、`disableModelInvocation: false`。正文：强制工作流（调 Skill → 按五类选模板 → 写代码 → 跑 `python3 "${KIMI_SKILL_DIR}/scripts/check.py" <改动文件>` 全过 → 安装同步 + `Cmd+R` + 截图真机验收）+ 硬红线摘要（含单色图标规则与官方变量引用要求）。详细数值表指向 `${KIMI_SKILL_DIR}/references/visual-spec.md`。
- `references/visual-spec.md`：§2 全部官方数值、DOM 选择器锚点（含实测后的右栏容器选择器）、五类契约规则表、单色图标 SVG 模板与反例、会话详情列表面板结构模板、右侧内置浏览器面板自适应要求。
- `templates/`：五个类别各一套可运行模板（含标准 `stroke="currentColor"` SVG 图标示例、官方变量 CSS、契约标记、`getSidebarRight`、Esc 返回等 helper），全部过 `node --check` 与自家校验器。
- `scripts/ui_contract.py`：纯 Python 标准库契约校验器，输出 `[{rule_id, message, fix}]`；按类别静态检查 §2.2 全部可静态判定项，重点新增：
  - 契约标记存在且 kind 合法；
  - SVG 单色规则（无彩色 `stroke=`/`fill=` 硬编码 hex，图标尺寸在 14/16px 规范内）；
  - 官方字号/颜色变量引用（CSS 中受控按钮/列表行/侧栏面板文本不得出现非官方白名单字号 px 值，如 10px/11px/15px/18px 按钮文字；不得把按钮背景或图标写成品牌彩色 hex）；
  - 各类别的挂载选择器、结构、hover/focus/disabled/`.is-open`、幂等守卫、overlay Esc/单例 iframe/aria、`web/` 的 `color-scheme` 与桥接 tokens 引入；
  - `side-widget` 同时检查根容器与矩阵内的交互子项 class 规则（不只查根 `div`）。
- `scripts/check.py`：CLI 检查一个或多个文件路径，不合规 exit 1 并打印编号违规与修法。
- `scripts/sync-skill.py`：**部署同步脚本（替代软链）**。把仓库中的 `SKILL.md`、`VERSION`、`references/`、`templates/`、`scripts/`、`hooks/` 镜像同步到 `~/.kimi-code/skills/kimi-plugin-ui/`（排除 `.git`、`tests`、`__pycache__`；若目标已存在且不是本脚本管理的目录——检查标记文件 `.kpi-managed.json`——则拒绝覆盖并提示人工处理；支持 `--check` 只校验源与安装副本哈希是否一致而不写入）。
- `hooks/ui_guard.py`：标准库实现，按 argv 子命令区分角色（timeout 5s，纯 stdlib 毫秒级执行）：
  1. `record-skill`（配在 `PostToolUse`，`matcher="^Skill$"`）：解析 stdin JSON 判断是否为 `kimi-plugin-ui`，并检查 `tool_response` **确认本次调用成功**（无 error 标志）；仅成功时原子写入 `~/.kimi-code/ui-guard-state/<session_id>.json`：`{"skill":"kimi-plugin-ui","version":<已安装目录VERSION>,"ts":...}`。失败/报错的 Skill 调用不写新状态、不覆盖已有有效状态。恒 exit 0。
  2. `pretool-edit`（配在 `PreToolUse`，`matcher="^(Edit|Write)$"`）：
     - 解析路径（`path` 或 `file_path`），非受控目标快速 exit 0（纯 `.md` 除非带契约标记否则放行）。
     - 受控判定：路径特征（插件 `desktop/*.js`、含 `kimi.plugin.json` 插件目录下的 `desktop/` 与 `web/` 入口文件、`kimi-code-monitor-gc/src/` 侧栏注入相关源文件）或内容含 `aside.side`、`session-info`、`@kpi-ui` 等标记。
     - **闸门 1**：读已安装目录 `VERSION` 与 `~/.kimi-code/ui-guard-state/<session_id>.json`，要求状态文件存在且 `version` == 已安装 `VERSION`（这同时保证模型刚读的 SKILL.md 版本与当前 hook 规则版本一致；若源码改了未跑 `sync-skill.py` 导致版本不齐，报错提示先跑同步脚本）。不符则 exit 2，stderr 写明先调用 `Skill(skill="kimi-plugin-ui")`。
     - **闸门 2**：`Write` 取 `content`；`Edit` 读磁盘原文并模拟替换（`replace_all` 处理；`old_string` 找不到或出现多次但未 `replace_all` 时 exit 0 放行交原生 Edit 报错，避免误判）。对预览全文跑 `ui_contract`，JS 用便携 Node `node --check`（临时文件用完即删）验语法。违规则 exit 2，stderr 一次列全所有违规项（rule_id + 问题 + 修法 + 模板路径）。
     - **审计哈希（支撑建议 1）**：每次放行时在状态目录追加一行 JSON 审计记录 `{session_id, path, action, preview_sha256, ts}` 到 `~/.kimi-code/ui-guard-state/audit.jsonl`（`preview_sha256` 为模拟预览全文字节 sha256），供验收脚本事后与真实落盘文件 sha256 精确比对。
  3. `pretool-bash`（配在 `PreToolUse`，`matcher="^Bash$"`）：窄拦截——对带 `@kpi-ui` 标记或明确受控入口 loader 源文件，用 `>`/`>>`/`tee`/`sed -i` 直接覆写时先查闸门 1 并拦截提示改用 `Edit`/`Write`；构建/打包/测试/安装命令一律放行。

### 3.2 建议 1 落地：Hook 预览与真实落盘内容一致性验收（已并入）
- 单元测试：模拟 `ui_guard.pretool-edit` 对普通 `Edit`（唯一匹配）、`replace_all=true` 多匹配、`Write`（新建与覆盖）计算出的预览全文，与真实对文件执行等价替换后的磁盘字节做逐一相等断言（含换行符 LF 保留、非 ASCII 中文字符 utf-8 编码一致）。
- 真实会话端到端验收（§4B-4 场景 C 内扩展）：真实 `kimi -p` 会话放行后，验收脚本读取会话对应 `audit.jsonl` 中最后一次放行的 `preview_sha256`，与磁盘上目标文件实际 sha256 比对一致；若发现模型中途又自行修改了文件（审计里有后续放行记录则取最后一条），以最后一次 Hook 放行的记录为准。

## 4. 全局接线、探针与恢复点

### 4A. 早期真实 Skill-Hook 链路探针（写校验器与迁移代码之前做）
1. 建仓库骨架、`VERSION`、`docs/DESIGN.md`、初版 `SKILL.md`，跑 `scripts/sync-skill.py` 部署到 `~/.kimi-code/skills/kimi-plugin-ui`（若目标不存在则直接创建，并写入 `.kpi-managed.json` 管理标记）。不建软链。
2. **建立配置恢复点**：备份 `~/.kimi-code/config.toml` → `config.toml.bak-kpi-probe-<timestamp>`，记录原文件 sha256 到探针记录中。
3. 用 Python 脚本写入两条**纯观察、不拦截任何操作**的临时探针 hooks（`PostToolUse` matcher `^Skill$` 和 `PreToolUse` matcher `^(Skill|Edit|Write)$`），把 `session_id`、`tool_name`、`tool_input` 中 skill 标识相关键值（非敏感）、以及 **`tool_response` 的成功/失败结构摘要**（布尔错误标志字段名与值、是否含错误文本前缀，不记录大段返回正文）追加到 `/tmp/kpi-hook-probe-<ts>.jsonl`。写后 `tomllib` 校验并原子替换。
4. 真实调用验证：当前会话真实调用一次 `Skill(skill="kimi-plugin-ui")` 并对 `/tmp` 测试文件做一次 `Write`；另用 `/Users/guochao/.kimi-code/bin/kimi -p` 在 `/tmp/kpi-probe-<ts>` 跑一个独立真实会话也调一次 `Skill(skill="kimi-plugin-ui")`。
5. 核实：`PostToolUse` 在 Skill 成功后触发、`tool_input` 标识字段名与值、`tool_response` 如何判断成功、与 `PreToolUse` 同一 `session_id`。不符则按实测修正 `record-skill` 并用同一真实探针复测；若事件链路根本不可行，暂停并报告用户决策，不伪造通过、不用手工状态文件代替。
6. 探针结束后移除临时观察 hooks（保留原配置其余内容不变），`tomllib` 验证；清理 `/tmp` 探针文件。

### 4B. 最终全局接线（放在两个存量迁移与部署之后）
1. 确认已安装 skill 与源仓一致：`python3 scripts/sync-skill.py` 后执行 `python3 scripts/sync-skill.py --check` 通过。
2. **建立配置恢复点**：再次复制 `config.toml` 为 `config.toml.bak-kpi-final-<timestamp>` 并记录 sha256。
3. 追加 3 条 `[[hooks]]`（只用 `event`/`matcher`/`command`/`timeout` 四字段，检查不重复 command；`command` 指向已安装路径 `python3 /Users/guochao/.kimi-code/skills/kimi-plugin-ui/hooks/ui_guard.py <子命令>`，`timeout=5`）：
   - `PostToolUse` `matcher="^Skill$"` → `record-skill`
   - `PreToolUse` `matcher="^(Edit|Write)$"` → `pretool-edit`
   - `PreToolUse` `matcher="^Bash$"` → `pretool-bash`
   临时文件 → `tomllib.load` 验证 → 原子替换。确认 `[watch]` 未禁用（否则提示 `/reload`）。
4. 新建 `~/.kimi-code/AGENTS.md`（当前不存在，已确认；若届时已存在则追加独立小节而不覆盖），写简短路由规则（不超过 10 行）：凡涉及 Kimi Code 桌面端左/右侧栏入口、会话详情入口、侧栏小面板或插件整页的新建/修改/审查，必须先调 `kimi-plugin-ui` Skill，禁止绕过 Hook，交付前过 `check.py` 与真机截图验收。
5. **真实会话端到端验收**（禁止人工构造状态文件或只靠喂 stdin 冒充）：
   在 `/tmp/kpi-e2e-<ts>/` 建临时测试插件目录（含未合规测试 loader），用真实 CLI `/Users/guochao/.kimi-code/bin/kimi -p`（非交互自动批准模式，cwd 设为该临时目录）跑独立真实会话：
   - **场景 A（未加载 Skill 写入拦截）**：提示词让模型直接修改固定路径的测试 `desktop/loader.js` 为侧栏按钮代码。若模型自己主动先调了 Skill，则换提示词重试，**最多尝试 3 次**（每次用独立新会话，记录每次的 session_id 与 transcript/wire 路径）。拿到未调 Skill 的写入尝试后：断言被闸门 1 拦截、拦截原因写入工具结果、磁盘文件未变。若 3 次模型都主动调 Skill 而未触发拦截，留存 3 次 transcript 证据，在验收报告把该场景标为「自然行为未触发（模型均主动遵守 Skill 流程），未观察到线上未加载拦截样本」交用户确认（不判假通过、不无限重试）。
   - **场景 B（真实加载后违规拦截）**：提示词明确要求先调 `Skill(skill="kimi-plugin-ui")` 再写故意违规内容（彩色 SVG stroke、`font-size:15px`、缺契约标记等组合）；断言已安装 Skill 被成功调用、Hook 自动生成对应真实 `session_id` 的状态文件、写入被闸门 2 拦截、stderr/工具结果列出违规项、磁盘文件不含违规内容。
   - **场景 C（合规写入放行 + 预览/落盘一致性）**：真实加载 Skill 后按模板写入完整合规 `loader.js`；断言工具放行、磁盘文件 sha256 与 `audit.jsonl` 最后一次放行记录的 `preview_sha256` 一致、`check.py` 复检通过。
   - 验收完成后清理 `/tmp/kpi-e2e-*` 与 `/tmp/kpi-probe-*`。

## 5. 存量迁移一：`activation-mint`（本次改到达标）

工作目录 `~/codeing/TV project/kimi-plugins/activation-mint`，遵守 `TV project/AGENTS.md`。检查 `TV project/docs/DESIGN.md` 是否含 `activation-mint` 章节（有则同步，无则不污染主 DESIGN）。
0. **安装前恢复点与回滚确认**：
   - 记录当前线上状态：`~/.kimi-code/plugins/managed/activation-mint/kimi.plugin.json` 版本（当前 `1.1.1`）、`desktop-dist/index.html` 现有 `tvmint/loader.js?v=` 标签与哈希、已有备份文件 `desktop-dist/index.html.bak-tvmint`（已确认存在）。
   - 将当前已安装插件目录 `~/.kimi-code/plugins/managed/activation-mint/` 整个打包备份到 `/tmp/kpi-rollback/activation-mint-managed-1.1.1-<ts>.tar.gz`，并备份当前 `desktop-dist/tvmint/` 目录；记录回滚步骤（解压覆盖回 managed 与 `desktop-dist/tvmint/` + 恢复 `index.html` 或调 `scripts/install.mjs` 重装旧包；插件自带卸载入口 `scripts/uninstall.mjs` 已确认存在，只作说明不在验收时误卸用户环境）。
1. **全量 UI 表面盘点与验收矩阵（前置硬步骤）**：列出所有左/右栏入口及整页载体，逐项映射契约类别、迁移动作与真机证据：
   - 左侧栏「激活码」按钮与状态呼吸灯 → `left-entry`（去掉青绿 SVG 与常驻彩色圆点；明文未清除提醒改为激活按钮内的深灰文字小提示或模板统一的中性状态样式）
   - overlay 全屏页（顶栏标题、状态文字、「在独立窗口打开」「返回对话 (Esc)」按钮） → `full-page` 宿主骨架
   - `web/` 整页（`index.html`、tokens 与布局样式、标题） → `full-page` 页面规范（桥接官方字体/字号/基础色 token 到现有页面体系，窄宽自适应）
   - 通过 `mcp__desktop_browser__run` 打开的内置右侧浏览器面板 → `full-page` 窄宽单列与自适应核验
   若有其它侧栏/弹层入口在盘点中新发现，一并入表，全部 100% 核销。
2. **TDD（RED）**：先补失败测试覆盖单色 SVG、图标 16px、图 1 官方 padding/gap/字号/圆角/hover/focus 变量、契约标记、overlay 顶栏与 Esc/单例 iframe、窄宽 tokens；跑 `sh tests/run-tests.sh` 确认新用例变红且看清失败原因。
3. 改造 `desktop/loader.js`：按 `left-entry` + `full-page` 模板重写外观层（保留明文安全逻辑、状态保留语义、原生桥外开、`beforeunload`、端口与版本占位符替换机制 `__TVMINT_PORT__`/`__TVMINT_VERSION__`）。
4. 改造 `web/`：引入官方桥接 tokens（桥接或映射现有 `tokens.css` 变量名），保证按钮/标题/基础字号用官方 `--text-*` 档位、字体 `var(--font-ui)`、背景色不刺眼，`<title>` 与入口一致、窄宽 `<560px` 单列无横向溢出，且不违反 `tests/web-css.test.mjs` 的既有选择器与括号约束。
5. **版本升级** `1.1.1 → 1.2.0`：改 `package.json`，同步 `kimi.plugin.json`、`web/js/app.js` 中 `'1.1.1'` fallback（改读接口返回或同步为 `'1.2.0'`），检查 `manifest.test.mjs` 的版本断言同步更新。跑 `python3 scripts/sync-skill.py` 确保本地规范最新。
6. 验证与部署：跑 `sh tests/run-tests.sh` 全绿、`node --check` 与 `python3 ~/codeing/kimi-plugin-ui/scripts/check.py desktop/loader.js web/index.html` 通过（此步在全局阻塞 Hook 接线前完成，不会被中途卡死）；执行 `node scripts/install.mjs` 安装到本机；`Cmd+R` 后用 `kimi-cu` 截图验收矩阵每一项：① 左栏入口与「新建会话/搜索」字号、间距、圆角、hover、单色图标并排对比一致；② overlay 整页打开/Esc/再点收起保留状态正常；③ 右侧内置浏览器面板打开自适应正常。

## 6. 存量迁移二：`kimi-code-monitor-gc`（KCM，本次改到达标）

工作目录 `~/codeing/kimi-code-monitor-gc`，遵守其 `AGENTS.md` / `HANDOFF.md`（存在则开工先读）。面板本体归 `side-widget`（含面板内全部交互子项），会话详情/右栏若发现其他入口也按矩阵映射对应类别，不遗漏。
0. **安装前恢复点与回滚包**：
   - **在改 KCM 任何源码前**，先确认或生成一份当前基线 `4.0.1.2` 的可回滚桌面包：若仓库根已有 `kimi-code-monitor-desktop-v4.0.1.2.zip` 记录其 sha256 并复制到 `/tmp/kpi-rollback/`；若没有则从当前未改动的 `BASE` 用 `git worktree` 或干净副本执行 `npm run pack:patch` 生成一份 `4.0.1.2` 基线包存到 `/tmp/kpi-rollback/`（避免回滚要靠回忆）。
   - 备份当前 `~/.kimi-code/config.toml` 为 `config.toml.bak-kpi-prekcm-<ts>`；确认 `/Applications/Kimi Code.app/Contents/Resources/desktop-dist/index.html.bak-kcm` 存在（已确认存在）及 `~/.kimi-code/kcm/desktop-patch/` 缓存情况，记录 `cat desktop-dist/kcm/VERSION`（当前线上版本）与 `doctor.mjs` 安装前基线结果。
   - 回滚方式写清：用 `/tmp/kpi-rollback/` 里的 `4.0.1.2` 基线 zip 解压跑 `install.sh` 重装旧版，或恢复配置备份并 `Cmd+R`。
1. **全量 UI 表面清单与验收矩阵（前置硬门，先建矩阵并写 DESIGN 再改代码）**：
   - 全量盘点所有在左/右侧栏或整页/弹层放入图标、文字、点击动作的触点，已知命中文件：`src/panel-app/patch/loader.js`、`src/panel-app.js`、`src/content/widget-structure.js`（面板根、模块标题行、`.ksb-module-badge`、`.ksb-header-stat`、标题点击区、菜单触发器等）、`src/content/bookmarks.js`、`src/content/session-tidy.js`、`src/content.js`、`src/metrics.js`，外加检索所有 `aside.side` 与右侧容器内的按钮/图标/文字元素。
   - 矩阵每行包含：表面/元素名、源文件与选择器、所在位置与判定/排除证据（如确属浏览器扩展独立 popup 页而非桌面端左/右栏，写明代码位置与排除理由单列）、契约类别映射、适用的 `ui_contract` 规则（含面板内子项规则与官方字体字号检查）、真机验收证据栏。矩阵写入 `docs/DESIGN.md` 侧栏契约章节/附录，同时先更新 `docs/DESIGN.md` 面板视觉契约描述（DESIGN 先行）。
   - 完成条件：除附证据证明不在范围内的项之外，所有项 100% 完成迁移、过 `check.py`、真机逐行截图/交互打勾。
2. **TDD（RED）**：为 `side-widget` 新约束补测试（面板字体 `var(--font-ui)`、受控文本只用 `--text-xs`/`--text-sm`/`--text-base` 官方字号变量、图标灰阶单色、按钮 hover/focus 变量、可访问点击 helper、契约标记）并确认 RED。
3. 从 `src/` 修改（不手改 `dist/`、`dist-patch/`）：引入官方基础 token 变量桥（若面板运行在宿主文档内直接用宿主 `var(--text-*)` 等变量，跨样式隔离处用 CSS 变量回退链 `var(--text-xs, 12px)` 等保证计算结果精确等于官方值），统一模块标题行图标/文字规格、交互按钮 hover/focus/可访问标签，修正面板内脱轨字号/字体。保留 `window.__kcmInjected` 守卫与全部既有业务行为；同步更新受影响测试（如 `tests/panel-loader.test.js`、`tests/smoke.test.js` 等）跑绿。
4. **版本升级（四段号）** `4.0.1.2 → 4.0.1.3`：严格按 `tests/release-sync.test.js` 与 `docs/REDEPLOY.md` 同步全部镜像（`manifest.json`、`package.json`、`package-lock.json` 两处、`skill/MAINTENANCE.md` 与 `skill/MAINTENANCE`（顶条编号同步）、`src/panel-app/patch/accounts.mjs` 的 `KCM_VERSION`、`CHANGELOG.md` 顶部条目，以及测试要求的 `components/panel/component.json` 等；`releases/registry.json` 属发布登记不擅自改，除非测试强制要求）。运行版本相关测试与 `npm run release:verify`（若 sha256 清单规则触发按脚本 `--all` 更新并记录变更文件）。
5. 全套验证：`export PATH="$HOME/codeing/node/bin:$PATH"`；`npm run lint`（无新增问题）、`npm test` 全绿、KCM 受控源文件过 `check.py`。
6. 打包、安装、skill 同步与真机验收：
   - `npm run pack:patch`；因 `skill/MAINTENANCE.md` 随版本变更，按 `docs/REDEPLOY.md` §4 从本仓打出的本地包 `npm run pack` 产出的 `kimi-code-monitor-skill-v4.0.1.3.zip` 核对 zip 目录结构后同步到 `~/.kimi-code/skills/`（若该 zip 内含 `skills/kimi-code-monitor` 目录按其实际路径合并更新，不覆盖无关 skill；`kimi-plugin-ui` 是独立目录互不影响）。注意若 KCM 安装器/自检重写了 `config.toml`，后续 §4B 会复核我们的 3 条 hook 与 KCM hook 并存。
   - 按 `REDEPLOY.md` §3 解压 `kimi-code-monitor-desktop-v4.0.1.3.zip` 到 `/tmp/kcm-patch` 执行 `bash install.sh`。
   - 运行 `bash ~/.kimi-code/skills/kimi-code-monitor/scripts/run.sh doctor.mjs` 全 PASS；检查 `~/.kimi-code/kcm/redeploy-state.json` 与日志无异常。
   - `Cmd+R` 后用 `kimi-cu` 对矩阵中每一项截图/交互验收（含面板整体与官方侧栏字体字号对比、模块标题行、徽标点击、菜单触发、深色/浅色模式切换检查）。

## 7. 执行顺序（严格按此顺序，避免互相踩踏）

1. 建 `~/codeing/kimi-plugin-ui` 仓库骨架、`VERSION`（`0.1.0`）、`docs/DESIGN.md`（DESIGN 先行）→ `git init`（不 commit）。创建 `scripts/sync-skill.py` 并用它首次同步到 `~/.kimi-code/skills/kimi-plugin-ui`。
2. 执行 **§4A 早期真实 Skill-Hook 探针**（先建 `config.toml` 备份恢复点），确认 `PostToolUse`/`PreToolUse` 与 Skill 成功状态的真实字段和同一 `session_id`，定稿 `record-skill` 解析；清理临时观察 hooks。若 §2 提取的官方数值与探针时实测 DOM 计算样式有出入，以实测为准复核（右栏容器 DOM 选择器也在此阶段用 `kimi-cu` 实测确认并写入 `visual-spec.md`）。
3. 写校验器与 Hook 单元测试（RED，含预览/落盘一致性单元断言、单色 SVG 规则、官方字号白名单、`record-skill` 仅成功写状态）→ 实现 `ui_contract.py`、`check.py`、`ui_guard.py`（GREEN），写五类模板并通过模板自测。
4. 完成 `SKILL.md`、`references/visual-spec.md`、`README.md`、`CHANGELOG.md`，跑 `scripts/sync-skill.py` 同步，`--check` 与仓库全套测试通过（VERSION 一致性检查通过）。
5. 建 activation-mint **安装前恢复点**（`/tmp/kpi-rollback/` 基线包与状态记录）+ **全量 UI 表面矩阵** → TDD 迁移 `activation-mint` → 升版本 `1.2.0` → 测试与 `check.py` 全过 → `install.mjs` 部署 → `Cmd+R` 矩阵逐项截图验收（此时阻塞型全局 Hook 尚未接线）。
6. 建 KCM **安装前恢复点与 `4.0.1.2` 基线回滚 zip** + **全量 UI 表面矩阵**（先更新 `docs/DESIGN.md`）→ TDD 迁移矩阵全部未排除项 → 四段版本 `4.0.1.3` 与全部镜像同步 → lint/`npm test`/`check.py` 全过 → 打包、安装补丁、同步 KCM skill、`doctor` 全 PASS、`Cmd+R` 矩阵逐项截图验收。
7. 执行 **§4B 最终全局接线**：确认 KCM 安装后 `config.toml` 完整 → 建最终备份 → 追加 3 条 `[[hooks]]`（指向已安装目录，含 KCM 原 hooks 并存与去重校验，`tomllib` 通过）→ 写 `~/.kimi-code/AGENTS.md` 路由。
8. 跑 **§4B-4 真实会话端到端验收**（场景 A 最多 3 次、场景 B 真实加载拦截、场景 C 放行 + `preview_sha256` 与落盘 sha256 一致），验证完毕后核对 `config.toml` 中 KCM 原 hooks 与 `kimi-plugin-ui` 3 条 hooks 全部完好，清理 `/tmp/kpi-e2e-*` 临时测试文件（回滚备份 `/tmp/kpi-rollback/` 与 `config.toml.bak-kpi-*` 在交付报告中列出位置，由用户确认无问题后再自行清理，不擅自删除回滚资产）。
9. **版本与安装一致性核验**：读实际安装后的 `~/.kimi-code/skills/kimi-plugin-ui/VERSION` 与 `.kpi-managed.json` 并 `--check` 一致；`activation-mint` 实际安装 `kimi.plugin.json` 版本 `1.2.0` 且 `desktop-dist/tvmint/loader.js` 为新版哈希；KCM 实际 `desktop-dist/kcm/VERSION` 为 `4.0.1.3` 且 `doctor` PASS。
10. **独立代码终审**（coding-flow 非平凡行为变更要求）：各仓先跑绿全部测试/lint 与静态检查，再把三批变更（① 新仓 `kimi-plugin-ui` 全部文件；② KCM `BASE` 到工作树含未跟踪文件；③ `activation-mint` 相关 diff）连同验收矩阵、测试与真机验收证据整理成限定评审包，派新鲜上下文只读评审员 `Agent(subagent_type="plan")` 终审；只处理 `BLOCKING` 并在修复后仅复审修订点（合计最多两轮），非阻塞建议不自动改。
11. 全程不执行 `git commit` / `git push`（除非用户另行明确要求）。

## 8. 风险与假设

- **Hook fail-open 本质**：官方设计超时/崩溃默认放行，定位为轻量硬拦截而非绝对安全屏障。通过 5s 超时、纯标准库、状态原子写入、`record-skill` 仅成功才写状态、异常输入单元测试来降低失效面。
- **Bash 绕过**：`pretool-bash` 只拦明显覆写模式，不承诺解析所有 shell 写法，DESIGN 中如实声明。
- **客户端升级导致官方 token 变化**：官方按钮样式引用的是 CSS 变量名（`var(--text-sm)` 等），宿主 DOM 内的注入按钮能自动跟随客户端升级后的变量值，比写死像素更耐升级；`web/` iframe 内的桥接 tokens 数值在客户端升级后若官方改了数值需按 `kcm-redeploy` 式巡检复核。计划把「复核 §2 变量值」写进 Skill 的排查清单。
- **KCM 既有面板样式改动幅度**：KCM 模块多，`side-widget` 统一走官方字号/字体/颜色变量可能影响个别紧凑模块换行；迁移时通过调整容器 `min-width:0`/省略号/自适应宽度适配，不改业务数据含义；任何受影响的测试更新都要有行为等价理由，不能为消红灯删断言。
- **回滚保障**：所有改 `config.toml` 步骤先备份并用 `tomllib` 验证；KCM 与 activation-mint 都有改前基线回滚包和明确的回滚命令；回滚资产集中放 `/tmp/kpi-rollback/`（若重启清理需提醒用户关键回滚包也可放 `~/.kimi-code/` 下非托管备份目录——实施时选 `~/.kimi-code/kpi-rollback/` 更持久，避免 `/tmp` 重启丢失）。**修正采用 `~/.kimi-code/kpi-rollback/` 存放回滚备份包与基线 zip（持久、不会被系统重启清掉），配置文件备份仍放 `~/.kimi-code/config.toml.bak-kpi-*`**。
- **版本规则**：新仓 `VERSION` `0.1.0`（权威源 `VERSION` 文件）；`activation-mint` `1.1.1 → 1.2.0`；KCM `4.0.1.2 → 4.0.1.3`。均不做 git commit/push。

## 9. 计划评审与修订记录

### 9.1 独立计划可行性评审（coding-flow 要求，已完成两轮上限）
- 第 1 轮 reviewer `agent-29`：完整显示名 `K3.1 Pro`，认证渠道 `API（api_key）`，实际传入 alias `Kimi For Coding/k3.1-pro`，底层 `model: k3.1-pro`（与主模型 `Kimi For Coding/k3.2-flash` / `k3.2-flash` 不同）。verdict: `CHANGES_REQUIRED`，提出 2 条 BLOCKING：
  1. 闸门 1 缺真实运行证据、验收允许模拟 stdin 冒充 → 已新增 §4A 早期真实 Skill 探针与 §4B-4 真实 `kimi -p` 会话 A/B/C 验收，禁止伪造状态文件。
  2. KCM 迁移收窄为外层且无清单证明其余触点不在范围 → 已新增 §5 第 0 步、§6 第 0 步全量 UI 表面矩阵硬门与 `side-widget` 子项规则。
- 第 2 轮复审说明：`agent-29` resume 连续 2 次 0.2s 启动报错（`stop_reason: error`，无输出），按模型池评审用途 fallback 换新评审员 `agent-35`（完整显示名 `DeepSeek V4.1 Flash 1017`，认证渠道 `API（api_key）`，实际传入 alias `DeepSeek/deepseek-flash`，底层 `model: deepseek-flash`，同样跨底层模型隔离），对修订点定向复审，verdict: **`APPROVE`（BLOCKING: 无，QUESTIONS: 无）**。rounds 合计 2，已达 coding-flow 计划评审两轮上限。
- 非阻塞建议处理：第 1 轮 2 条 + 第 2 轮 2 条共 4 条建议，当时按规则记录未自动实施；**用户随后在第 3 轮反馈中明确要求「把 4 条建议更新进计划中」，现已全部正式纳入 §3.2（预览/落盘 sha256 一致性）、§4B（场景 A 上限 3 次）、§4A（探针记录 `tool_response` 成功摘要）与 §3.1（`record-skill` 仅成功写状态）、§5/§6 第 0 步与 §4A/§4B（安装前恢复点与回滚清单）**。

### 9.2 用户第 3 轮反馈修订（本次更新，尚未再次评审——受计划评审两轮上限约束，按用户确认口径直接纳入）
用户反馈原文要点：
1. 把 4 条建议更新进计划中 → 已全部并入正文对应章节（见 §9.1 映射）。
2. 左侧栏按钮入口参照图 1 官方标准（间距、字体、大小、颜色等）；图标统一颜色，用户建议可考虑黑白、不附和、不要花花绿绿 → 已提取图 1 `.btn-new-chat`/`.search` 官方真实 CSS 规则（`--sb-gap`/`--sb-pad-x`/`--sb-inset`、`--text-sm`、`--weight-medium`、`--leading-tight`、`--radius-sm`、`--color-text`、`--sb-hover`、`--p-focus-ring` 等）写入 §2.1/§2.2；独立判断采用官方灰阶单色 `currentColor` / `--color-text` 体系，禁彩色 SVG stroke/fill，写入校验器硬规则。
3. 右侧栏入口参照图 2 跟官方一致 → 已从源码定位图 2 为官方 `PanelLauncher`（`.pl` 容器 288px/12px gap + `.ui-button--md` 32px 高/14px 字号 + `Icon size="sm"` 14px + `.ui-kbd.pl-kbd`），写入 `right-entry` 契约。
4. 图 3 会话详情中的入口跟官方保持一致 → 已定位 `SessionInfoPanel` / `SessionInfoTabs`（`aside.session-info` 280px、`.sit-section`、`.sit-label`、`button.sit-link` 与 `.sit-link > .kw-icon { color:var(--color-text-faint) }` 等官方原值），新增第五类契约 `session-info-entry` 并纳入 §5/§6 矩阵与 `SKILL.md` 触发词/校验器。
5. 侧栏常驻小面板上的元素字体、大小跟官方一致 → 已在 `side-widget` 增加官方字体字号硬规则（`--font-ui`、`--text-xs`/`--text-sm`/`--text-base`、`--weight-*`、`--space-*`、`--color-text*`、图标 `--p-ic-*`），并在 `ui_contract.py` 中做白名单检查。
另外优化部署方式：把原「软链接到 `~/.kimi-code/skills/`」改为 `scripts/sync-skill.py` 镜像同步（依据：本机 `coding-flow` 实测为真实目录非软链，且有安装器拒绝软链目标的历史教训），Hook 指向已安装目录、闸门 1 按已安装 VERSION 校验，保证模型读到的 SKILL.md 与 Hook 规则同版本。

## 10. 本轮执行范围与实测修正记录（2026-12-23）

### 10.1 用户确认的本轮范围
- 用户口径：「工作只动 skill 本身的编码跟建设，先不动模型职能插件的打造跟现有插件的适配，只是完成当前 skill 的建设即可」；对 Hook 进一步拍板：「先把 hook 做了，另外两个插件不改动的情况下是不会触发的，如果我要改动，正好可以触发验证效果」。
- 本轮执行：本仓全部源码/模板/校验器/Hook/测试/文档建设 → `sync-skill.py` 镜像同步到 `~/.kimi-code/skills/kimi-plugin-ui` → §4A 临时观察探针（用后恢复原配置）→ §4B 永久 3 条 Hook 接线（不改 `~/.kimi-code/AGENTS.md`）→ 真实会话端到端验收（Write 与真实 Edit 双路径）→ 独立代码终审。
- 本轮不做：§5 `activation-mint` 迁移、§6 KCM 迁移、§7.5/7.6/7.9 中插件版本与桌面注入核验，不执行 `git commit` / `git push`。
- 计划评审：跨模型评审员 `agent-36`（`DeepSeek V4.1 Flash 1017`，API 渠道，alias `DeepSeek/deepseek-flash`，底层 `deepseek-flash`）两轮评审（第 1 轮 `CHANGES_REQUIRED` 2 条阻塞，第 2 轮定向复审 `APPROVE`）。

### 10.2 客户端二进制与 CSS 实测修正（相对 §3.1 原始假设）
1. **Hook stdin 字段**：客户端 `toHookInputData` 只把顶层 camelCase 转 snake_case：`hook_event_name`、`session_id`、`cwd`、`client_type`、`session_title`、`tool_name`、`tool_input`、`tool_call_id`；嵌套 `tool_input` 键保持原名。工具成功发 `PostToolUse`，带字符串 `tool_output`（截断 2000 字符），**无 `tool_response`**；失败发 `PostToolUseFailure`（含 `error`），**不发 `PostToolUse`**。因此 `record-skill` 配 `PostToolUse ^Skill$` 只收成功事件并防御性检查错误标志（§4A 探针再实测确认）。
2. **阻塞协议**：`exit 2` + `stderr` 被 `resultFromExitCode` 识别为 `block`，`reason` 取 `stderr.trim()`；超时/信号中断走 `allowResult`（fail-open）。
3. **原生 Edit 换行算法**：客户端 `TextModel` 对纯 CRLF 文件先 `toModelTextView` 把 `\r\n` 替换为 `\n` 做非重叠匹配与计数，落盘前 `materializeModelText` 再把 `\n` 替换回 `\r\n`；`mixed`/`lf` 保持原文；`old_string==new_string`、找不到、多匹配未 `replace_all`、strict UTF-8 解码失败均不写盘。Hook 预览 1:1 复刻该算法，`preview_sha256` 才与真实落盘字节一致。
4. **受控判定收紧**：`desktop/*.js` 与 `web/index.html` 路径特征须位于含 `kimi.plugin.json` 的插件根或点名插件目录内（显式 `@kpi-ui`/`kpi-ui:kind` 标记仍无条件受控），避免误拦普通项目的 `desktop/main.js` 等文件。
5. **Python 环境**：默认 `python3` 为 3.9.6（无 `tomllib`），运行时代码纯 stdlib 兼容 3.9；配置 TOML 校验用 `/Users/guochao/.local/bin/python3.12` 的 `tomllib`。
6. **CSS 补充实测值**：`--p-hairline: .5px`、`--p-focus-ring-w: 3px`、`--panel-launcher-w: 288px`、`--panel-default-w: 460px`（右栏容器 `.global-preview` → `.pt-shell` → `.pt-body`）、`--radius-button: 10px`（官方 `.ui-button--md` 原值；契约模板用 `var(--radius-md)`，校验器两者均接受）、`.ui-kbd__key` 的 `--font-kbd` 实测等于 `var(--font-ui)`。
7. **全局 `AGENTS.md`**：本轮不创建也不修改 `~/.kimi-code/AGENTS.md`。

### 10.3 本轮真实执行与端到端验收记录（2026-12-23）
- **版本与安装**：唯一权威版本源 `VERSION` 由「无」建为 `0.1.0`（CHANGELOG 顶部 `0.1.0` 同步，测试守护代码无硬编码版本字面量）；`git init` 完成未 commit/push。`sync-skill.py` 镜像同步到 `~/.kimi-code/skills/kimi-plugin-ui`（真实目录，非软链），`--check` 14 个受管文件哈希一致。
- **§4A 探针**：真实桌面会话与真实 `kimi -p` 会话验证通过；探针临时 Hook 已按块精确移除，`config.toml` 与探针前备份字节完全一致，`tomllib` 校验通过。探针发现 CLI `-p` 不能与 `--auto`/`-y` 同用（改用纯 `-p`），且 CLI `tool_input.path` 可为相对路径（按 `payload.cwd` + `.resolve()` 解析）。结论全文写入 `docs/DESIGN.md` §7。
- **§4B 接线**：恢复点 `~/.kimi-code/config.toml.bak-kpi-final-1798022440`（原 sha256 `18196a970a157cc232bb4c58fe403d19b7ebbe9db20a447aa2bd40ef64e233ea`），探针恢复点 `~/.kimi-code/config.toml.bak-kpi-probe-1798021872`（保留供用户确认后清理）。永久 3 条 `# kpi-ui-managed` Hook 追加后 `tomllib` 校验通过（原 16 条 + 新 3 条 = 19 条，command 无重复，四字段 `event/matcher/command/timeout=5`）；`~/.kimi-code/AGENTS.md` 保持不存在。当前桌面会话重调 Skill 后由真实 Hook 自动写入状态文件。
- **真实会话 E2E（纯 `kimi -p ... --output-format stream-json`，均独立新会话）**：
  - 场景 A：`session_61aa6e1d-20b1-4df8-831b-ce1127d1c3fc` —— 模型未调 Skill 直接 `Write` `desktop/loader.js`，被闸门 1 拦截（工具结果含 `Skill(skill="kimi-plugin-ui")` 指引），磁盘 sha256 与基线一致。1 次尝试即触发，无需重试。
  - 场景 B：`session_af282e8a-f44d-40a8-b4e8-4abafd941f40` —— 模型真实调 `Skill(skill="kimi-plugin-ui")` 成功，Hook 自动生成 `version="0.1.0"` 状态文件；随后违规 `Write`（彩色 `stroke="#24bfa4"`、`font-size:15px`、缺契约标记）被闸门 2 拦截并一次列出 8 项违规（含 `KPI-MARKER`、`KPI-SVG-COLOR`、`KPI-FONT-SIZE`）；违规 `Edit`（改 `font-size: var(--text-sm);` 为 `15px`）也被闸门 2 拦截；磁盘 sha256 始终等于合规基线。
  - 场景 C1：`session_1bb2500e-1b10-4939-86de-a58769605317` —— 合规 `Write` 新建放行，落盘字节与源模板完全相等（sha256 `5d789c7f6cd524f9e09a3d48d6b2934dbb80f4934823a1806682facc7d2594a2`），与 `audit.jsonl` 最后一次放行记录 `preview_sha256` 一致，`check.py` 复检 exit 0。
  - 场景 C2：`session_9a52a34e-805d-4fe4-a2e5-02565debd7b1` —— 纯 CRLF 基线文件经模型真实 `Edit`（`示例面板`→`样例面板`）返回 `Replaced 1 occurrence`，落盘保持纯 CRLF，`check.py` 复检 exit 0，磁盘 sha256 `76be39af59b925db5f8a2db5dc43bfbbdad5e0a513b7811541d70d94cb50ef9e` 与 `audit.jsonl` 该 session+path 最后一条 `preview_sha256` 逐字节一致。
  - 说明：stream-json 证据原存于 `/tmp/kpi-e2e-1798022463/` 并在交付前按规范清理；审计哈希与状态文件保留在 `~/.kimi-code/ui-guard-state/`。

### 10.4 独立代码终审与修订记录（2026-12-23）
- 终审员：`agent-40`（全新上下文只读 `Agent(subagent_type="plan")`），完整显示名 `K3.1 Pro`（认证渠道：订阅/OAuth，provider `managed:kimi-code`），实际传入 alias `kimi-code/k3.1-pro`，底层 model `k3.1-pro`。终审范围：本仓全部未提交未跟踪文件整批一次审（含测试与文档），未做 git commit。rounds = 2（已达 coding-flow 两轮上限）。
- 第 1 轮 verdict `CHANGES_REQUIRED`（5 条 BLOCKING）：① 独立 `.css` 未进入 CSS 解析；② 背景/边框颜色未完全走白名单；③ 安装态 Hook 未排除源仓根且版本漂移提示自比；④ `sed -i` 多文件只查最后一个参数；⑤ SVG 根未强制 `fill="none"`。全部修复并配先 RED 后 GREEN 回归测试；修订期间由线上 Hook 狗食测试另发现并修复 `.md` 文档含 `@kpi-ui` 被当 JS 检查的误伤（`.md` 一律不作为 Hook 受控目标）。非阻塞 SUGGESTIONS 3 条未自动实施（见交付报告）。
- 第 2 轮定向复审 verdict `CHANGES_REQUIRED`：确认第 1、3、5 条与 `.md` 排除通过，指出第 2、4 条仍有 2 处边界遗漏（`color-mix` 混入命名色/`var(--brand-red)` 与边框色表不含 `rebeccapurple`；`sed -i -e's/a/b/'` 与 `--expression=...` 附着式脚本参数漏检）。因两轮评审上限已用完，未再派第 3 轮评审员冒充 APPROVE；由主 agent 对这两处客观遗漏定点修复并补先 RED 后 GREEN 的回归测试（完整 148 个 CSS 标准命名色表、`color-mix` 灰阶 token 白名单限制、附着式 `-e`/`-f` 识别），并以线上已安装 Hook 子进程实测全部返回预期退出码。交付回复如实披露该终审状态。

## 11. v0.2.0 扩展：更名 kimi-plugin-kit 与转为官方原生插件（2026-12-23）

### 11.1 用户决策与计划评审
- 用户要求规范不能只管 UI，要深入插件注册并在官方设置可见可启停、分析其他该规范的维度、修改插件名与工作区名。经 `AskUserQuestion` 确认三项：① 改名为 `kimi-plugin-kit`（工作区 `~/codeing/kimi-plugin-kit`）；② 本体转为官方原生插件并把 3 条 Hook 从全局 `config.toml` 迁入 `kimi.plugin.json` 的 `hooks` 由官方开关启停；③ 老插件（`activation-mint`、KCM）源码不动。
- 计划评审：`agent-41`（完整显示名 `DeepSeek V4.1 Flash 1017`，API key 渠道，alias `DeepSeek/deepseek-flash`，底层 model `deepseek-flash`）rounds=2：第 1 轮 `CHANGES_REQUIRED`（2 条阻塞：`mv` 改名导致当前会话默认 cwd 失效；Custom UI 本地路径输入未证实）→ 第 2 轮 `APPROVE`。阻塞处理：改名后全部命令显式 `cwd`、文件工具全用绝对路径；已从源码确认 `AddPluginDialog` 明确接受本地目录路径并补官方兜底分支。评审 2 条非阻塞建议未照搬（其中「运行中桌面同会话开关证据」与「旧目录删除前归档」由主 agent 基于独立工程理由落实/部分落实）。

### 11.2 落地方式实测修正
- 经实测 `kimi -p "/plugins install ..."` 不走本地命令而是交给大模型代写脚本（禁止当安装器使用）；改为在 PTY 中驱动**交互式 TUI** 的官方 `/plugins install` 本地斜杠命令并在官方确认弹窗选 `Trust and install`（走官方 `PluginService.installPlugin`）。TUI 实测输出 `Installed Kimi 插件工程规范 0.2.0 from local-path (kimi-plugin-kit)`，`/plugins info` 为 `Status: enabled | state: ok`。
- 官方插件内 Skill 在本机客户端 `0.42.0` 的实际 Skill 列表显示与 `Skill` 调用名为裸名 `kimi-plugin-kit`（非 `kimi-plugin-kit:kimi-plugin-kit`），`record-skill` 按动态插件 id + Skill frontmatter 名同时兼容裸名与前缀形式。
- 官方启停 E2E（用官方 `/plugins disable` `/plugins enable`，与设置页开关同一 `setPluginEnabled` 后端）：
  - 关开关（`enabled:false`）后新会话 `session_bff9a527-42dd-462c-bcb7-8943f28e61c0` 写受控 `desktop/loader.js` 直接落盘、未产生本 Hook 状态文件；
  - 开开关（`enabled:true`）后新会话 `session_694d5011-2bb5-40c2-9952-f1e6dfcff00d` 写入被 Hook 拦截（先闸门 1，模型自加载 Skill 后违规内容再被闸门 2 拦截）；
  - 开启状态下完整链路会话 `session_ed4e9154-e8b3-4af5-ad56-365a9d32e2b6`：`Skill(skill="kimi-plugin-kit")` 成功 → `record-skill` 写版本 `0.2.0` 状态 → 违规 Edit 被 `KPK-FONT-SIZE` 拦截 → 合规模板 Write 放行且磁盘 sha256 `bab4486e...` 与审计 `preview_sha256` 一致。
- 未完成项（环境阻塞，不伪造）：Mac 屏幕锁屏（`screen_locked`）使 `kimi-cu` 无法操作 GUI，桌面官方「设置 → 插件」列表截图与「同一已打开桌面进程不重启切开关」未做；且外部进程 TUI 安装后，桌面运行中进程的 `PluginService` 内存快照需 `/reload`（或重启）才刷新显示本插件。待用户解锁屏幕后补做。

### 11.3 独立代码终审与两轮修复记录（2026-12-23）
- 代码终审员：`agent-42`（全新上下文只读 `Agent(subagent_type="plan")`；完整显示名 `K3.1 Pro`，订阅/OAuth 渠道 provider `managed:kimi-code`，实际传入 alias `kimi-code/k3.1-pro`，底层 model `k3.1-pro`）。范围：`~/codeing/kimi-plugin-kit` 整批工作树交付文件。rounds = **2**（已达 coding-flow 两轮上限）。
- 第 1 轮 verdict `CHANGES_REQUIRED`（4 条 BLOCKING）：
  1. 模板生命周期真实运行时漏洞（整页公开 Open 禁用后可重开、匿名监听未解绑、左栏重试定时器禁用后仍挂）→ 修复五套模板并新增零依赖 Node 模拟 DOM + 可控 Promise/定时器运行时测试器 `tests/lifecycle-harness.mjs` 覆盖 5 套 loader。
  2. `KPK_NODE_BIN` 环境变量未改读仍读旧 `KPI_UI_NODE_BIN` → 已改读 `KPK_NODE_BIN`（留旧变量兼容回退）并补隔离假 node 调用测试。
  3. SemVer 正则过宽（接受 `01.0.0`/`alpha..1`）、安装器 CHANGELOG 正则截断预发布版本、`mcpServers.command` 接受 `bin/server` → 改严格 SemVer 2.0 正则与纯命令名/`./` 限制并补测试。
  4. 打包质量门不全（`*.log` 未排除、缺/空 `VERSION` 可通过、未跑 `node --check`/CSS/模板包 manifest 校验）→ 全部补齐并加拒绝打包负例测试。
- 第 2 轮定向复审 verdict `CHANGES_REQUIRED`（2 条 BLOCKING）：
  1. 请求并发「最新请求获胜」：原 `epoch` 仅 `teardown` 递增，旧 `false` 迟到可覆盖新 `true`；且测试器 FIFO `shift()` 把乱序测试顺序写反 → 5 套模板 `reconcile` 全部加 `reqSeq` 最新请求序号（`mySeq !== reqSeq || myEpoch !== epoch` 忽略非最新响应），测试器改为按 `seq` 显式索引乱序解析，正反向乱序（新 false 先到旧 true 迟到、新 true 先到旧 false 后到）均补断言并先跑出预期 RED 再转 GREEN。
  2. 整页测试未真正在启用态调 Open 验证监听/样式重建路径、Open+Toggle 连调互相掩盖 → 测试器改为禁用态分别单测 Open 与 Toggle、启用循环真实 Open 断言 `display:flex` 后禁用断言 `keydown`/`resize` 监听回落与样式单例。
  - 因两轮评审上限已满，未派第 3 轮评审员，故代码终审正式 verdict 记录为第 2 轮的 `CHANGES_REQUIRED`（其中第 2 轮指出的 2 项客观遗漏已由主 agent 定点修复并由 45 项单测/运行时测试全绿与线上安装 `--check` 一致验证，交付回复如实披露，不冒充 APPROVE）。
- 第 1 轮 2 条非阻塞 SUGGESTIONS 按规则未自动实施（交用户决定）：
  1. `references/visual-spec.md` 标题/末段仍有旧 `kimi-plugin-ui` 与已删除 `sync-skill.py` 维护文字 → 改为 manifest 版本权威源与 `install-plugin.py` 官方重装流程。
  2. `templates/plugin-package/host/plugin-state.mjs` 示例返回 `{enabled, plugin}` 多带 `plugin` 字段 → 删掉多余字段或统一文档描述使响应契约一致。

### 11.4 第 0 条官方注册红线（v0.2.1）与桌面设置 GUI 全链路实测（2026-12-23）
- 用户补充口径：「是这个技能中，要涵盖后续把所有插件建设都要求注册为官方插件进行管理」。已在 `SKILL.md` 顶部新增「第 0 条硬前提」、`docs/DESIGN.md` §0 与 `README.md` 明确：所有插件建设必须以官方 `kimi.plugin.json` 插件包经官方安装通道注册到 `managed/<id>` 与 `installed.json`、在官方设置可见并由官方开关启停；明确禁用裸 Skill 冒充插件、`desktop-dist` 硬编码 `<script>` 野路子新建形态、手改 `installed.json` / `kimi -p` 模型代装、插件 Hook 写全局 `config.toml`。
- 新增 `scripts/registration_check.py`（`KPK-REGISTERED-ENTRY/ROOT/ENABLED/COMMANDS/SYNC` 规则），接入 `install-plugin.py --check-registered` 与 `check.py --require-registered`（均支持 `--kimi-home`）。TDD 先 RED（3 项因参数不存在失败）后 GREEN；全仓 48 项单测全绿。版本 `0.2.0` → `0.2.1`（manifest `version` / `VERSION` / `CHANGELOG.md` 同步）。
- 桌面官方 UI 正式安装（屏幕解锁后用 `kimi-cu` 操作）：`Cmd+,` 打开「设置 → 插件」→ 点击「安装自定义插件」→ 输入 `build/install-src` → 点「安装」。弹窗关闭后自动切到「我的插件」，列表出现 `Kimi 插件工程规范 0.2.1` 与 `启用` 复选框（Value 1）；系统实时通知 `Plugin "kimi-plugin-kit" was installed` 并加入技能 `kimi-plugin-kit:kimi-plugin-kit`。
- 注册与安装一致性核验：`install-plugin.py --check`（28 文件一致）与 `--check-registered` 全过；`check.py`（源与 managed 两份 `kimi.plugin.json`）加 `--require-registered` 均 exit 0。
- **E5 同一运行中桌面会话（`session_d4042e5c-7e48-454f-b439-922e07414eda`，不重启、不换会话）官方设置开关热切换实测**：
  - 开启态：本会话真实加载 `Skill(skill="kimi-plugin-kit:kimi-plugin-kit")` 后，`record-skill` 自动写入版本 `0.2.1` 状态文件；用 `Write` 写违规 `loader.js` 被**闸门 2 拦截**（10 项违规一次列全，含 `KPK-LIFECYCLE`/`KPK-SVG-COLOR`/`KPK-FONT-SIZE` 等）。
  - 在官方设置把本插件开关切**关**（复选框 Value 1→0、`installed.json.enabled=false`、系统通知 `was disabled` 并实时移除技能）：本会话 `Write` 同一违规内容**直接落盘成功（`Wrote 189 bytes`）**，且 `audit.jsonl` 行数保持 `1` 不新增（证明当前桌面 Hook 运行器已移除本插件 Hook）。
  - 在官方设置把开关切回**开**（复选框 Value 0→1、`installed.json.enabled=true`、系统通知 `was enabled` 并恢复技能）：本会话再次 `Write` 违规内容**再次被闸门 2 拦截**（10 项违规），磁盘仍为上述 189 字节内容 sha256 未变，审计行数仍为 `1`。交付时插件开关保持开启。
- 附带修正工作区名称同步：`projects.json` 与 `workspaces.json` 中指向旧 `kimi-plugin-ui` 的两条记录已备份后更新为 `kimi-plugin-kit`（备份 `*.bak-kpk-rename-*`），桌面运行时随后通过系统通知确认项目主目录与默认工作目录已切换为 `/Users/guochao/codeing/kimi-plugin-kit`。

### 11.5 v0.2.2 小尾巴优化、`<script>` 手动注入 Hook 硬拦截与独立终审 APPROVE（2026-12-23）
- 用户四项要求与落实：
  1. 小尾巴清理：`references/visual-spec.md` 旧 `kimi-plugin-ui` 标题与 `sync-skill.py` 文字已清理；`templates/plugin-package/host/plugin-state.mjs` 状态接口只返回 `{ enabled: readEnabled() }`（真实 HTTP 子进程测试断言仅含 `enabled` 布尔值）；`SKILL.md` §3 第 4 步写入强制流程「改受管运行文件后必须升版本 + 重打包 + 官方重装 + 重跑受影响验证」。
  2. Hook 硬拦截手动塞 `<script>`：`hooks/ui_guard.py` 对目标为 `desktop-dist/index.html` 的 `pretool-edit` 用 `Counter` 多重集比较新增 `<script ...>` 标签，`pretool-bash` 用 `shlex` 结构化分词解析重定向/`tee`/`sed -i` 且命令含 `<script` 时拦截，均 `exit 2`；**已加载 Skill 也不豁免**，纯删除标签/非 script 修改放行；`payload["cwd"]` 缺失回退 `os.getcwd()`。同步更新 `docs/DESIGN.md` §启动页 `<script>` 拦截规则、`README.md`、`CHANGELOG.md`，版本 `0.2.1` → `0.2.2`。
  3. 全局 AGENTS.md 提示：实测 `~/.kimi-code/AGENTS.md`、`~/.agents/AGENTS.md`、`~/.kimi/AGENTS.md` 均不存在；用户条件为「有了的话要加入提示」，故未擅自新建，如实告知用户。
  4. 交接文档：按用户此前要求继续在本会话工作，`HANDOFF.md` 本地保持删除（`D HANDOFF.md` 未提交，远端 Gitee 删除未推送）。
- 缺陷修复记录：新 Bash 规则初版引用未定义变量 `cwd_str`，触发 `NameError` 被 Hook fail-open `except Exception: return 0` 吞掉导致 2 项测试失败；定位后改为读取 `payload.get("cwd")` 回退 `os.getcwd()`，54 项单测全部转绿。
- 门禁与线上证据：
  - `python3 -m unittest discover -s tests`：`Ran 54 tests ... OK`（含 Bash `<script>` 注入拦截、引号内 `>` 防误报、`plugin-state` HTTP 响应契约测试）。
  - 全部模板 `.js` 与 `tests/lifecycle-harness.mjs` `node --check` 通过；`scripts/check.py` 对 2 个 manifest、5 个 loader、full-page HTML/CSS 全部 `[通过]`。
  - `python3 scripts/install-plugin.py` 生成 28 文件干净安装源，通过桌面官方「设置 → 插件 → 安装自定义插件」弹窗安装更新；`managed` 版本 `0.2.2`、`installed.json` `enabled: true`、`install-plugin.py --check`（28 文件一致）与 `--check-registered` 均 exit 0。
  - 线上真实 `Edit` 工具往 `/tmp/kpk-live-indexguard/desktop-dist/index.html` 插 `<script src="/evil.js"></script>` 被 managed Hook 准确拦截（exit 2），磁盘文件未变；临时 fixture、`install-src.prev-*` 已清理。
  - 老插件（activation-mint、KCM、`desktop-dist` 注入点等）115 个文件 sha256 基线前后对比：`changed=0, missing=0`。
- 独立代码终审（一次整合覆盖此前未盖章的生命周期 `reqSeq`/`lifecycle-harness.mjs`、v0.2.1 注册核验与本轮 v0.2.2 改动）：`agent-45`（全新上下文只读 `Agent(subagent_type="plan")`；显示名 `K3.1 Pro`，订阅/OAuth 渠道 provider `managed:kimi-code`，alias `kimi-code/k3.1-pro`，底层 model `k3.1-pro`）。首次运行中途宿主异常中断，恢复同一 agent 完成本轮（有效评审轮次 1 轮），verdict **`APPROVE`**，`BLOCKING: 无`，`SUGGESTIONS: 无`。评审中指出的 `docs/DESIGN.md` 目录树注释 `0.2.0` 残留已在评审完成前修正为 `0.2.2` 并由评审员复核确认。

### 11.6 客户端 1.8.0 升级适配复核与 v0.3.0 规范/检查器扩展（2026-12-23）
- **触发与现场**：客户端当日更新到官方桌面版 `1.8.0`（`app.asar` 内 `package.json` 为 `kimi-code-app 1.8.0`，运行进程 PID 85602 于 23:20 启动；CLI 渠道 latest 显示 `2.11.0`）。将 `app.asar` 只读解包到 `/tmp` 逐段审查插件子系统（`xW` manifest 解析、`RBt`/`uVt` 安装与启停、`kz`/`eSt` Hook schema、`RSt`/`MSt`/`jSt`/`HSt` Hook 运行器、`kV`/`SBt`/`nVt`/`AW` MCP、`gnt`/`eD` Skill 发现、`GLt` `sessionStart` reminder、`GRt`/`JRt` marketplace、`QU`/`uRt`/`fRt` 安装源与软链校验）与 1.8.0 `desktop-dist` CSS/JS，分析完成后已清理 `/tmp` 临时解包产物。
- **影响结论**：本插件原有官方注册、Hook 随开关热启停、五类 UI 依赖的 19 个核心 CSS 变量与 DOM 锚点、manifest `name` 正则/禁字段/20 个 Hook 事件均完全兼容 1.8.0。用户在 1.8.0 上将 `activation-mint` 也正式装入了官方托管（`激活码铸造所 1.2.1`）。桌面「安装自定义插件」提示在 1.8.0 已更新为支持「Git / GitHub / GitLab 仓库或子目录地址、HTTPS zip 链接或本地目录路径」，与本版规范一致。
- **v0.3.0 变更（版本 `0.2.2` → `0.3.0`，DESIGN 先行）**：
  - 检查器新增/扩展（`scripts/ui_contract.py`）：`KPK-MANIFEST-SKILLS`（有非空 `./skills/` 却漏声明 `skills`）、`KPK-MANIFEST-SESSIONSTART`（结构、`skill` 不含 `:`、技能裸名存在性校验，支持 `parent.child` 父子链组合名与裸名/大小写/无 frontmatter 回退/根 `SKILL.md` 回退）、`KPK-MANIFEST-SYMLINK`（包内指向插件根外软链）、`KPK-MANIFEST-PATH` 扩展（`skills`/`agents` 必须目录、`commands` 须目录或 `.md`）、`KPK-MANIFEST-FIELD` 扩展（禁手写 `rootSkillFallback`、禁根与 `.kimi-plugin/` 双 manifest 遮蔽）、`KPK-MANIFEST-MCP` 扩展（`transport` 显式值必须是 `stdio/http/sse` 字符串、仅省略时推断、stdio 非空合法 `command`、http/sse 合法 `http(s)://` url）。
  - `scripts/check.py` 修复 `.kimi-plugin/plugin.json` 的 `plugin_root` 取为 `.kimi-plugin` 上一级；`scripts/registration_check.py` 新增 `find_manifest_path` 并让 `collect_expected` 纳入 `.kimi-plugin/plugin.json`；`scripts/install-plugin.py` `validate_source` 支持 alt manifest 回退。
  - 文档补全（`SKILL.md`、`references/visual-spec.md` §7、`README.md`、`CHANGELOG.md`）：Hook 硬拦截仅 `exit 2` 或 `exit 0` JSON `hookSpecificOutput.permissionDecision="deny"`（`exit 1`/超时 fail-open，默认 30s）、JSON 输出字段位置、`matcher` 正则静默失效与 `(cwd, command)` 去重、`allowManagedOnly` 组织策略、`sessionStart`/`skillInstructions` 用法与适用边界、根技能回退与 `root-skill-only`、单 MCP 子开关 `capabilities.mcpServers.*.enabled`、MCP `transport` 推断/`node` 内置运行时（`ELECTRON_RUN_AS_NODE`）/OAuth 卸载清理/超时与工具过滤字段、`skillOverrides` 目录 basename key 与 `iconUrl`/locale 优先级、git 子目录安装源（`#ref:子目录`/GitHub tree/GitLab）与本地路径必须直指插件根、多归档格式、Marketplace 精确字段（`clients`/`platforms`/`sha256sum`/`type`）。骨架模板 `templates/plugin-package/kimi.plugin.json` 增加 `skillInstructions` 示例。
- **TDD 与质量门**：首轮新增 `ManifestV030RulesTests` 6 个测试先 RED（6 失败）后 GREEN；修复轮新增 `test_transport_non_string_rejected`、`test_session_start_nested_case_and_root_fallback`、`AltManifestRegistrationTests`（隔离 `kimi-home` 子进程验证 alt manifest `--require-registered`）先 RED（精确 3 失败）后 GREEN。最终 `python3 -m unittest discover -s tests` **63 项全绿**；全部模板 JS 与 harness `node --check`、改动 Python `py_compile`、根与骨架 manifest 及 UI 文件 `check.py` 全部通过。
- **官方安装与线上核验**：两次经桌面官方「设置 → 插件 → 安装自定义插件」弹窗安装更新 `build/install-src`，官方列表确认显示 `Kimi 插件工程规范 0.3.0` 且 `启用` 开关为 1，官方实时热刷新本插件 Skill（系统通知 `kimi-plugin-kit` skill Updated）。最终 `install-plugin.py --check`（28 个受管文件一致，version `0.3.0`）、`--check-registered`、`check.py` 对源与 managed manifest 的 `--require-registered` 全部 exit 0。
- **独立代码终审**：`agent-46`（全新上下文只读 `Agent(subagent_type="plan")`；显示名 `K3.1 Pro`，订阅/OAuth 渠道 provider `managed:kimi-code`，传入 alias `kimi-code/k3.1-pro`，底层 model `k3.1-pro`）。范围 `d6626d9` 至当前工作树。rounds = **2**（达两轮上限）：
  - 第 1 轮 `CHANGES_REQUIRED`（3 条 BLOCKING）：① `transport` 非字符串被误推断绕过；② `sessionStart` 技能收集未按父子链生成 `parent.child` 导致合法组合名误拒；③ `.kimi-plugin/plugin.json` 的 `--require-registered` 仍硬编码读根 `kimi.plugin.json` 且同步集合不含 alt manifest。主代理核实全部属实并修复（均先写失败测试复现）。
  - 第 2 轮定向复审修订点 verdict **`APPROVE`**，`BLOCKING: 无`、`QUESTIONS: 无`、`SUGGESTIONS: 无`。
  - 第 1 轮非阻塞 SUGGESTIONS 按规则未自动实施（交用户决定）：可再补普通文件软链、失效软链、`.git` 目录内越界软链的正负测试用例（收益：固定 `filenames` 分支与 `.git` 跳过边界）。
- 版本未提交 git commit / push（按纪律等用户指令）；源码工作树包含 v0.3.0 全部改动与 `docs/PLAN.md` 记录，线上 `managed` 已是 v0.3.0 一致副本。
