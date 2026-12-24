# kimi-plugin-kit 官方视觉规格与五类契约参考

> 基准来源：本机 `/Applications/Kimi Code.app/Contents/Resources/desktop-dist/assets/*.css` 与 `main-*.js` 实测提取（2026-12-23 提取、2026-12-24 编译 vnode 与 CSS 层级复核）。规则中的 CSS 变量名在宿主 DOM 内直接引用；跨文档的 `web/` iframe 页面引用 `templates/full-page/web/tokens-bridge.css` 落同一组精确值。

## 1. 通用官方 token 实测值

### 间距与圆角
- `--space-05: 2px`、`--space-1: 4px`、`--space-1-5: 6px`、`--space-2: 8px`、`--space-3: 12px`、`--space-4: 16px`、`--space-5: 20px`、`--space-6: 24px`
- `--radius-xs: 4px`、`--radius-sm: 6px`、`--radius-md: 8px`、`--radius-button: 10px`（官方 `.ui-button--md` 原值；本契约行按钮模板写 `var(--radius-md)`，校验器两者均接受）

### 字号、字体、字重与行高
- `--base-font`（默认 14px）→ `--ui-shift: calc(var(--base-font, 14px) - 14px)`
- `--ui-c1: calc(12px + var(--ui-shift))`、`--text-xs: var(--ui-c1)`（默认 12px）
- `--ui-b2: calc(14px + var(--ui-shift))`、`--text-base: var(--ui-b2)`（默认 14px）
- `--text-sm: calc(var(--ui-b2) - 1px)`（默认 13px）
- `--weight-regular: 400`、`--weight-medium: 500`、`--leading-tight: 1.25`
- `--font-ui: var(--user-font-ui, -apple-system), var(--font-ui-system)`；`--font-ui-system` 完整栈（桥接 CSS 已原样收录）：`-apple-system, BlinkMacSystemFont, "Segoe UI Variable Text", "Segoe UI", system-ui, "Ubuntu Sans", Ubuntu, "Adwaita Sans", Cantarell, "Noto Sans", "PingFang SC", "Hiragino Sans GB", "Microsoft YaHei UI", "Microsoft YaHei", "Noto Sans CJK SC", "Source Han Sans SC", "WenQuanYi Micro Hei", sans-serif`（官方另有 emoji 后备字体，系统默认回退已覆盖）。

### 图标与线条尺寸
- `--p-ic-md: 16px`、`--p-ic-sm: 14px`、`--icon-button-sm: 26px`
- `--p-hairline: .5px`（分割线/细边框宽度）
- `--p-focus-ring-w: 3px`、`--p-focus-ring: 0 0 0 var(--p-focus-ring-w) var(--color-accent-soft)`

### 颜色（浅 / 暗）
| 变量 | 浅色 | 深色 | 典型用途 |
|---|---|---|---|
| `--color-text` | `rgba(0,0,0,.9)` | `rgba(255,255,255,.84)` | 主文字、左栏一级入口文字与图标 |
| `--color-text-muted` | `rgba(0,0,0,.6)` | `rgba(255,255,255,.56)` | 列表入口文字色（`.sit-link` 文字） |
| `--color-text-faint` | `rgba(0,0,0,.45)` | `rgba(255,255,255,.42)` | 次级图标色（`.sit-link` 图标）、辅助说明、disabled |
| `--color-hover` | `rgba(0,0,0,.03)` | `rgba(255,255,255,.05)` | hover 背景（与 `--color-fill-1` 同值） |
| `--color-selected` | `rgba(0,0,0,.05)` | `rgba(255,255,255,.1)` | 选中背景 |
| `--color-fill-1` | `rgba(0,0,0,.03)` | `rgba(255,255,255,.05)` | 次级按钮/选中填充 |
| `--color-line` | `rgba(0,0,0,.2)` | `rgba(255,255,255,.18)` | 分隔线/细边框色 |
| `--color-bg` | `#ffffff` | `#121212` | 主背景（overlay / 面板 / `web/` 底色） |
| `--color-sidebar-bg` | `#f9fbfc` | `#0d0d0d` | 左侧栏背景 |
| `--color-accent-soft` | `#e8f3ff` | `rgba(26,136,255,.1)` | 焦点环颜色（封装在 `--p-focus-ring` 内，勿直接拿去做背景） |

### 左侧栏局部变量与动效
- `--sb-gap: var(--space-2)`（8px）、`--sb-pad-x: var(--space-4)`（16px）、`--sb-inset: var(--space-2)`（8px）
- `--sb-hover: var(--color-hover)`、`--sb-selected: color-mix(in srgb, var(--color-selected) 75%, transparent)`
- `--duration-fast: .12s`、`--duration-base: .16s`

### 官方键帽 `.ui-kbd` / `.ui-kbd__key`
- `.ui-kbd`：`display:inline-flex; align-items:center; gap:3px; flex:none`（在左栏入口里另有 `margin-left:auto`，默认 `opacity:0`，hover/focus-visible 时 `opacity:1`）。
- `.ui-kbd__key`：`min-width:18px; height:18px; padding:0 5px; border:var(--p-hairline) solid var(--color-line); border-radius:var(--radius-xs); background:transparent; color:inherit; font-family:var(--font-kbd)`（`--font-kbd` 实测等于 `var(--font-ui)`）`font-size` 官方 `--kbd-font-size` 为 `12px`（模板写 `font-size: var(--text-xs)`，值同为 12px 且符合字号白名单）。

## 2. 宿主 DOM 选择器锚点（实测）

- **左侧栏精确层级（已从 1.8.0 `main-*.js` Sidebar 编译 render 函数与 scoped CSS 复核）**：
  ```text
  aside.side
  └── div.col                        （flex 纵向容器，width=colWidth）
      ├── div.ch                     （顶部标题栏）
      ├── div.sidebar-actions        （CSS grid：grid-template-columns:minmax(0,1fr) auto; gap:0 var(--space-2); padding:0 var(--sb-inset) var(--space-1)）
      │   ├── button.btn-new-chat     （grid-column: 1 / -1）
      │   └── button.search           （grid-column: 1 / -1）
      ├── （可选 status-tabs）/ 会话列表面板组件
      └── div.side-footer            （在 .col 内，不在 aside.side 直属层）
  ```
  - 注意 `.col` 存在、`.side-footer` 也在 `.col` 内，但 `button.search` 的直接父节点是 `.sidebar-actions` 而非 `.col`。
  - `left-entry` 挂载：直接把 `<button>` 本体插到 `searchBtn.parentNode`（即 `.sidebar-actions`）内 `button.search` 紧后方（**不要判断 `searchBtn.parentNode === col`**），按钮 CSS 带 `grid-column: 1 / -1`（不套无跨列声明的外层 div）；无 `button.search` 时插 `.side-footer.parentNode` 内 `.side-footer` 正前方。固定位置避免多插件乱序。
- **右侧栏**：外层 `.global-preview`（`grid-column:4`，宽度变量 `--preview-w: var(--panel-default-w)`，`--panel-default-w: 460px`，打开态加 `.open`；宽度随拖拽改变）→ `.pt-shell`（`border-left: var(--p-hairline) solid var(--color-line)`）→ `.pt-body`（`flex:1; min-height:0`）。`PanelLauncher` 组件（源码 `__name:"PanelLauncher"`，编译变量 `jOe`）在右侧无激活面板 tab 时渲染在 `.pt-body` 内，其根为 `<div class="pl" role="group">`，内部按钮为官方 `mt` 按钮组件（`size="md"`，紧凑高 `lg`）。
  - 注意：官方 `PanelLauncher` 只在无打开 tab 的空面板态显示；插件自建右侧入口列表若注入 `.pt-body` 需自行处理与官方 tab 的显隐关系，或采用自建右侧浮层容器（宽 `--preview-w` 或自适应 `100%`）并在 `full-page` 规范下走内置浏览器面板。
- **会话详情**：`<aside class="session-info">`，侧栏模式类 `.is-sidebar`（`width:280px; border-left:var(--p-hairline) solid var(--color-line); background:var(--color-bg); color:var(--color-text)`；浮动模式另有 `.is-floating`）。分组 `.sit-section`、标题 `.sit-label`、入口 `button.sit-link`（图标带官方 `.kw-icon` 类，CSS `.sit-link` 行内图标规则 `color:var(--color-text-faint)`）。向 `aside.session-info` 内追加自建分组时不重复加外层 `280px` 外框/分隔线，直接追加 `sit-section` 语义的分组节点。

## 3. 五类契约规则表（含静态检查规则 id 与人工真机核对项）

凡 loader JS 通用静态规则：
- `KPK-MARKER`：契约标记存在且 kind 合法。
- `KPK-IDEMPOTENT`：`if (window.__xxxBoot)`（或 `__xxxLoaded`）提前 return 并赋值置 true 的脚本幂等守卫。
- `KPK-CLICK`：有点击/开关绑定——普通 loader 为 `addEventListener('click', ...)` 或 `.onclick`；无顶栏 `full-page` overlay 额外接受监听左栏切换事件 `addEventListener('kpi-left-entry:toggle', ...)`。
- `KPK-JS-SYNTAX` / `KPK-JS-RUNTIME`（由 `check.py` 与 Hook 闸门 2 调用，纯 `check_text` 不含子进程）：stdin 方式 `node --check -`（ESM `.mjs` 用 `--input-type=module`），找不到 node 时用客户端 Electron 内置运行时（`ELECTRON_RUN_AS_NODE=1`）回退；完全无运行时且未显式设 `KPK_ALLOW_NO_NODE=1` 时报 `KPK-JS-RUNTIME`，绝不静默假绿。
- `KPK-SVG-COLOR` / `KPK-SVG-ICON`：见第 4 节单色图标规则（根 `<svg>` 强制 `fill="none"`、`stroke="currentColor"`、`stroke-width="1.5"`、round 线帽线角、宽高 14/16px；内层 `stroke`/`fill` 仅 `none`/`currentColor`）。
- `KPK-COLOR-TOKEN` 额外要求：`background`/`background-color` 只能用 `transparent`/`none`/`inherit`/`currentColor` 或灰阶背景变量（`--color-bg`、`--color-hover`、`--color-selected`、`--color-fill-1`、`--color-sidebar-bg`、`--color-surface-raised`、`--color-line`、`--sb-hover`、`--sb-selected`）及不含 accent/hex 的 `color-mix(...)`，禁命名颜色与品牌 `var(--brand-*)`；`border`/`border-color` 禁命名颜色与 hex/rgb，用 `var(--color-line)`。独立 `.css` 文件同样全量解析这些规则。
- `KPK-FONT-SIZE` / `KPK-FONT-WEIGHT` / `KPK-FONT-FAMILY` / `KPK-COLOR-TOKEN`：扫描全部 CSS 规则（含模板字符串与 `<style>`、行内 `style`），非 `--*` 声明必须过字号/字重/字体/颜色白名单；因此 `side-widget` 的子项类同样被覆盖。

### 3.1 `left-entry`（图 1：`.btn-new-chat` / `.search`）

官方原规则（已从 CSS 提取）：
```css
.btn-new-chat { display:flex; align-items:center; gap:var(--sb-gap); width:100%; min-width:0;
  background:transparent; color:var(--color-text); font-family:var(--font-ui);
  font-size:var(--text-sm); font-weight:var(--weight-medium); line-height:var(--leading-tight);
  cursor:pointer; text-align:left; padding:8px calc(var(--sb-pad-x) - var(--sb-inset));
  border:none; border-radius:var(--radius-sm); }
.btn-new-chat:hover { background: var(--sb-hover); }
.btn-new-chat:focus-visible { outline:none; box-shadow:var(--p-focus-ring); }
/* 官方 .search 的 focus-visible 另为 outline:2px solid var(--color-accent-bd); outline-offset:-2px，本契约统一跟 .btn-new-chat */
```
契约硬检查（`KPK-LEFT-STRUCT` / `KPK-LEFT-STYLE` / `KPK-LEFT-STATE`，另有 style 级建议 `KPK-STYLE-LABEL`）：
- 挂载（模板实现）：`aside.side` 下直接插 `searchBtn.parentNode`（`.sidebar-actions`）内 `search` 紧后，CSS 含 `grid-column: 1 / -1`；无 `search` 回退 `.side-footer` 前。静态文本检查要求 `aside.side`、`button.search` 或 `.side-footer` 字样；`<button type="button">` 且 class 含 `side-entry`；含 SVG 与非空 label span。
- 中文纯汉字 label 长度 2–6 字为 `KPK-STYLE-LABEL`（`level="style"` 建议级，`check.py` 报告，Hook 不硬拦）。
- 基础规则精确匹配第 1 节与上表变量（`gap:var(--sb-gap)` 或 `var(--space-2)`，`font-weight` `var(--weight-medium)`/`500`，`line-height` `var(--leading-tight)`/`1.25`）。
- label 省略号截断三件套；hover 背景 `var(--sb-hover)` 或 `var(--color-hover)`；focus-visible `outline:none` + `box-shadow:var(--p-focus-ring)`。
- 模板含 `.kpi-side-entry.is-open { background: var(--sb-selected); color: var(--color-text); }` 激活态与 `aria-pressed`（初始 `"false"`）：点击按钮切换并派发 `CustomEvent('kpi-left-entry:toggle', { detail: { open, plugin: PLUGIN_ID } })`；监听 `kpi-fullpage:state`（同 `plugin` 过滤）幂等同步当前按钮 `.is-open` 与 `aria-pressed`，实现左栏点击直接进入/退出对应 `full-page` 整页。

### 3.2 `right-entry`（图 2：`PanelLauncher`）

官方原值：
- `.pl`：`display:flex; flex-direction:column; justify-content:center; gap:var(--space-3); height:100%; box-sizing:border-box; width:min(var(--panel-launcher-w),100%); margin-inline:auto; padding:var(--space-2) 0`（`--panel-launcher-w:288px`）；`.pl-kbd` `margin-left:auto`。
- `.ui-button--md`：`height:32px; min-width:62px; padding:0 10px; gap:var(--space-1); font-size:var(--text-base); line-height:20px; border-radius:var(--radius-button)`；`.has-icon` `padding-left:var(--space-2); padding-right:10px`；图标 `Icon size="sm"`（14px）；禁用项官方以 `disabled` 属性表达。

契约硬检查（`KPK-RIGHT-STRUCT` / `KPK-RIGHT-STYLE` / `KPK-RIGHT-STATE`）：
- 容器 class 含 `right-list`：`display:flex; flex-direction:column`；行 `<button type="button">` class 含 `right-entry`（模板加 `has-icon` 左内边距）+ 14px（或 16px）SVG + 文字 span + 可选 `.ui-kbd`。
- 行基础样式：`height:32px; width:100%; min-width:0; gap:var(--space-1); font-family:var(--font-ui); font-size:var(--text-base); line-height:20px; border-radius:var(--radius-md)`（也接受 `var(--radius-button)`）、背景 `transparent`（或 `var(--color-fill-1)`）、文字 `var(--color-text-muted)`（激活 `.is-active` 为 `var(--color-text)` + `background:var(--color-fill-1)`）。
- 状态：`:hover`（模板用 `:hover:not(:disabled)`）背景 `var(--color-hover)`；`:focus-visible` 焦点环；`:disabled` 文字 `var(--color-text-faint)`。
- 人工核对：挂载后点击确实触发面板切换动作；窄轨宽度不足时文字省略号截断不撑爆。

### 3.3 `session-info-entry`（图 3：`SessionInfoTabs`）

官方原值：
- `aside.session-info.is-sidebar`：`width:280px; border-left:var(--p-hairline) solid var(--color-line); background:var(--color-bg); color:var(--color-text)`。
- `.sit-section`：`position:relative; display:grid; gap:0; padding:var(--space-3) var(--space-4) var(--space-4)`；相邻 `:before` 分隔线 `right:var(--space-4); left:var(--space-4); height:var(--p-hairline); background:var(--color-line)`。
- `.sit-label`：`min-height:32px; display:flex; align-items:center; gap:var(--space-2); color:var(--color-text); font-size:var(--text-xs); font-weight:var(--weight-regular)`。
- `.sit-link`：`width:calc(100% + var(--space-4)); min-width:0; min-height:28px; display:flex; align-items:center; gap:var(--space-2); margin:var(--space-05) calc(-1 * var(--space-2)); padding:0 var(--space-2); border:0; border-radius:var(--radius-md); background:transparent; color:var(--color-text-muted); text-align:left; font-size:var(--text-xs); cursor:pointer`；`:focus-visible` `outline:none; box-shadow:var(--p-focus-ring)`；`:disabled` `color:var(--color-text-faint); cursor:default`；图标 `color:var(--color-text-faint)`。

契约硬检查（`KPK-SIT-STRUCT` / `KPK-SIT-STYLE` / `KPK-SIT-STATE`）：逐条对应上述数值与类名后缀（`sit-section`、`sit-label`、`sit-link`、`sit-text`），图标非 disabled 基础色必须为 `var(--color-text-faint)`。

会话详情面板内其他通用信息元素（如「非 Git 目录」行、「上下文」说明）：人工按 `color:var(--color-text-muted)`、辅助图标 `var(--color-text-faint)`、字号 `var(--text-xs)`、行高/最小高 28–32px、间距 `var(--space-2)` 对齐官方 `.sif-line` / `.sif-ico`（具体自建类不强制 `sit-*` 前缀时可放入带 `sit-section` 的区块中）。

### 3.4 `side-widget`（侧栏常驻小面板）

- 挂载：挂在 `aside.side` 内 `.col` 的 `.side-footer` 之前（`KPK-WIDGET-ROOT` 检查文本含 `aside.side` 与 `side-footer`，根类以 `side-widget` 结尾且 `font-family:var(--font-ui)`）。
- 字号字重颜色：面板内所有文本元素与 CSS 子规则一律走通用白名单（`--text-xs`/`--text-sm`/`--text-base`、400/500、`var(--color-text*)`/`inherit`/`currentColor`），数字密集区可在业务 CSS 加 `font-variant-numeric: tabular-nums`（不属于受控禁项），但 `font-size` 仍必须用官方变量。
- 圆角：面板内 `border-radius` 只用 `var(--radius-xs)`/`var(--radius-sm)`/`var(--radius-md)`/`0`。
- 交互子项（`KPK-WIDGET-CHILD` / `KPK-WIDGET-STATE`）：所有 `<button>` 必须有 `type="button"`；面板至少有灰阶 `:hover` 背景（`var(--color-hover)`/`var(--sb-hover)`/`var(--color-fill-1)`）与 `:focus-visible` 焦点环规则；图标按钮容器可对齐 26px（`--icon-button-sm`）内嵌 14/16px 图标。非 `<button>` 的自建可点击元素在真机验收中人工核对 `role="button" tabindex="0"` 与 Enter/Space 触发。
- 业务数据可视化色（KCM 图表色、上下文进度条色等）不强制改灰阶；入口/按钮/图标/模块标题文字必须灰阶。

### 3.5 `full-page`（无顶栏整页插件：左栏固定露出 + 宿主 overlay 占满右侧 + `web/` 页面）

> 0.5.0 起契约更新：左侧栏固定露出，用户直接点击左栏插件入口即可进入/退出，因此 overlay **不留顶部栏**，并**占满左栏右侧全部空间**。

宿主 overlay 硬检查（`KPK-PAGE-OVERLAY` / `KPK-PAGE-IFRAME`）：
- 根节点 `role="region"`、非空 `aria-label`；`getSidebarRight()` 计算左栏右缘偏移并赋给 `style.left`（模板监听 `resize` 并在每次打开时同步）。
- 几何占满右侧：overlay 根 CSS 必须含 `position: fixed; top: 0; right: 0; bottom: 0`（左缘由 `style.left` 动态设置），主体容器（选择器含 `overlay` 与 `body`）必须含 `flex: 1; min-height: 0`。
- 背景 `background: var(--color-bg)`；`z-index` 用 CSS 变量（如 `z-index: var(--kpi-overlay-z)`）。
- **无顶部栏硬约束**：loader 内不得出现 `overlay-header`、`overlay-title`、`overlay-status` 类名/选择器，不得出现「返回对话」「在独立窗口打开」顶栏文案与按钮骨架（有即报 `KPK-PAGE-OVERLAY`）。
- Esc 退出：`keydown` 监听且含 `'Escape'` 判断调关闭；单例 `<iframe>`：全文件 `createElement('iframe')` 恰好 1 处，元素缓存在闭包变量中，收起只改 `style.display` 不销毁，重开恢复显示保留页面状态。
- 点击进出（toggle）：`KPK-CLICK` 对 `full-page` 接受 `click`/`.onclick` 或监听 `addEventListener('kpi-left-entry:toggle', ...)`。模板协议：
  - 入口 → overlay：`kpi-left-entry:toggle` `{ detail: { open: boolean, plugin } }`；overlay 仅处理 `detail.plugin === PLUGIN_ID` 的事件，且打开受 `enabledNow` 门禁保护（禁用态拒绝打开并回传 `open:false`）。
  - overlay → 入口：`kpi-fullpage:state` `{ detail: { open: boolean, plugin } }`；打开、关闭（含 Esc、关闭接口、teardown）与禁用拒绝打开时发出，供入口同步 `.is-open` 与 `aria-pressed`。
  - `kpi-left-entry:toggle` 监听在脚本初始化注册一次、常驻不在 `teardown` 移除（防 `teardown` 后重启用漏监听），`teardown` 照常清理 overlay DOM/style、单例 iframe、定时器与 `keydown`/`resize`/`focus`/`visibilitychange` 监听并复位 `mounted = false`。
- 人工核对：点击左栏入口一次进入、再点一次退出（高亮同步亮/灭）；按 Esc 退出且左栏高亮同步灭；不同分辨率与左栏宽度下 overlay 左边缘紧贴左栏右缘、上右下贴满窗口；切换后 iframe 内滚动位置与表单状态保留。

`web/` 页面检查（拆分为 error 级 `KPK-PAGE-HTML` 与 style 级 `KPK-PAGE-STYLE`）：
- **error 级 `KPK-PAGE-HTML`**：`<meta name="viewport" ...>` 非空、非空 `<title>`（建议与入口名称一致，人工比对）、`<meta name="kpk-ui:kind" content="full-page">` 正确。
- **style 级 `KPK-PAGE-STYLE`（`check.py` 报告，Hook 不硬拦）**：`<meta name="color-scheme" content="light dark">`、引入 `tokens-bridge.css`（部署时把桥接 CSS 一并拷入页面目录；浅/暗切换支持 `data-theme="light|dark"` 与 `prefers-color-scheme: dark`）、`max-width` ≤ `560px` 的窄宽 `@media` 规则、无 >560px 固定 `min-width`、有 `min-width:0`。
- 没有 `kpk-ui:kind` meta 的普通 Web 页（例如直接在内置浏览器标签 `http://127.0.0.1:端口/` 打开的页面）走 `check_html` 普通页面检查：只硬查 `viewport`、非空 `<title>` 与通用 CSS token 白名单，不强制 full-page kind meta 或桥接 CSS。

## 4. 单色线性 SVG 模板与反例

### 正确（模板同款）
```html
<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor"
     stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
  <path d="M4 5.5h16M4 12h16M4 18.5h10"></path>
</svg>
```
配套 CSS（颜色由外层灰阶决定）：
```css
.my-side-entry { color: var(--color-text); }
.my-side-entry > svg { flex: none; color: inherit; }
.my-sit-link > svg { flex: none; color: var(--color-text-faint); }
```

### 错误（都会被拦截或判违规）
- `<svg stroke="#24bfa4" ...>`：彩色 hex 描边 → `KPK-SVG-COLOR` + `KPK-SVG-ICON`。
- `<path fill="#3b82f6" d="..."/>` 或 `fill="red"`：彩色填充 → `KPK-SVG-COLOR`（装饰性小圆点应去掉或用 `fill="currentColor"` + 文字说明）。
- `<svg width="24" height="24" ...>`：图标显示尺寸 24px → `KPK-SVG-ICON`（`viewBox="0 0 24 24"` 是坐标系不受影响）。
- `<button class="x" style="background:#24bfa4; font-size:15px">`：品牌彩色按钮底 + 脱轨 15px 字号 → `KPK-COLOR-TOKEN` + `KPK-FONT-SIZE`。

## 5. 客户端升级后的复核清单

1. 列出当前 `desktop-dist/assets/*.css` 文件（文件名 hash 可能随版本变化，按修改时间/内容定位）：
   - 核对 `:root`（及 dark 选择器/`light-dark()`）下 `--color-text`、`--color-text-muted`、`--color-text-faint`、`--color-hover`、`--color-selected`、`--color-fill-1`、`--color-line`、`--color-bg`、`--color-sidebar-bg`、`--color-accent-soft`、`--p-hairline`、`--p-focus-ring`、`--p-focus-ring-w` 的值；若变化，更新 `templates/full-page/web/tokens-bridge.css` 与本文件表格，并在 `docs/DESIGN.md` 记录复核日期。
2. 用正则（允许带 `[data-v-xxxx]` 属性）检索 `.btn-new-chat`、`.search`、`.ui-button--md`、`.pl`、`.sit-section`、`.sit-label`、`.sit-link`、`.session-info` 的最新 CSS 规则，与 §3 各节原值对比；若官方改了 padding/gap/高度/变量名，同步修改模板、`scripts/ui_contract.py` 对应规则与测试。
3. 在 `main-*.js` 编译 vnode render 中确认 `PanelLauncher`、`.global-preview`、`.pt-body`、`aside.side > .col`、`.sidebar-actions` 内 `button.btn-new-chat`/`button.search`、`.col` 内 `.side-footer`、`aside.session-info` 的**父子层级**一致（不只看类名是否存在），并用随包 `testing/lifecycle-harness.mjs` 跑五套 loader 运行时测试。
4. 同一迭代升一次版本号（唯一权威源为 `kimi.plugin.json.version`，同步 `VERSION` 与 `CHANGELOG.md` 顶部条目并跑版本测试），用 `python3 scripts/install-plugin.py --source-dir <源根> --install`（或手动官方桌面 Custom 安装 / TUI `/plugins install`）更新到 `managed`，随后跑 `python3 scripts/install-plugin.py --source-dir <源根> --check`、`--check-registered` 与 `python3 scripts/check.py <源目录> --require-registered` 确认全部 exit 0，重跑全套 unittest 与受影响验收。


## 6. 官方插件注册与设置启停速查（v0.2.0 新增）

- 清单文件：插件根 `kimi.plugin.json`（优先于 `.kimi-plugin/plugin.json`）。
- 官方支持字段与禁字段、路径约束详见 `skills/kimi-plugin-kit/SKILL.md` 第 1.1 节与 `scripts/ui_contract.py` 的 `check_manifest`（`KPK-MANIFEST-*`）。
- 官方安装副本：`~/.kimi-code/plugins/managed/<id>/`，安装登记：`~/.kimi-code/plugins/installed.json`（每项 `id`、`root`、`enabled`、`source`、`origin` 等）。运行只认 managed 副本；官方设置或 TUI `/plugins` 负责官方安装/更新与开关切换，脚本不手改 `installed.json` 冒充热加载。
- 桌面官方安装界面路径：「设置 → 插件 → 自定义（Custom）→ 安装自定义插件」（组件 `AddPluginDialog`，输入提示明确支持 `https://…` zip URL、GitHub 仓库 URL 或本地目录路径 `/path/to/plugin`）。
- 官方开关天然管控：`mcpServers`、`skills`、`commands`（形如 `/<插件id>:<命令>`）、`agents`、`systemPrompt`，以及 **manifest `hooks`**（`enabledHooks()` 仅返回 `enabled == true` 且 `state === "ok"` 的插件 Hook，Hook 进程 `cwd` 为插件根并注入 `KIMI_PLUGIN_ROOT`、`KIMI_CODE_HOME`；插件重载时 `ExternalHooksRunnerService` 自动 `reloadSafe`）。
- 官方开关**不直接控制**写进 `desktop-dist/index.html` 的 `<script src="...">` 引导标签；路线 B 的 loader 必须实现 `KPK-LIFECYCLE`（`isPluginEnabled` 查本地只读 `/plugin-state` 且带 1.5s 超时、`plugin` 字段防串台、`teardown` 只移除自身 DOM 不碰原生父容器、清 `clearInterval`/`clearTimeout`、复位 `mounted = false` 支持重挂、4s 轮询 + `visibilitychange`/`focus` 触发、500ms 挂载重试 ≤20 次），并提供官方 `commands` 斜杠命令兜底入口。生命周期工具同时接受箭头函数与 `setTimeout`/`clearTimeout` 轮询写法。
- DOM 注入 loader 的幂等标记改为两级：`window.__<ns>Boot`（防脚本重复执行）与 `window.__<ns>Mounted` / `mounted`（当前挂载态，可在 `teardown` 后复位再挂）。

## 7. 客户端 1.8.0 插件机制速查（2026-12-24 源码复核）

以下结论来自 `kimi-code-app 1.8.0` 包内 `app.asar` 主进程源码、`kimi` CLI 内嵌源码与 `desktop-dist` 编译产物及当前运行进程实测。本文件 §1–§3 的 19 个核心 CSS 变量与五类挂载类名在 1.8.0 中存在，左栏内部精确层级见 §2（`.sidebar-actions` 包裹 `button.search`）。

### 7.1 Manifest 新字段与路径约束对照表

| 项 | 官方 1.8.0 行为 | 本检查器规则 |
|---|---|---|
| 清单文件 | 根 `kimi.plugin.json` 优先；`.kimi-plugin/plugin.json` 次之；两者同存时后者被遮蔽（`shadowedManifestPath`） | 同时存在报 `KPK-MANIFEST-FIELD`；`check.py` 支持直接检查 `.kimi-plugin/plugin.json`（自动以插件根解析路径） |
| `skills` | 只认 `./` 根内**目录**（非目录 warn 并跳过）；未声明时只回退根 `SKILL.md`（派生 `root-skill-only`），**不自动扫描 `./skills/`** | 非目录报 `KPK-MANIFEST-PATH`；有非空 `skills/` 未声明报 `KPK-MANIFEST-SKILLS` |
| `rootSkillFallback` | 官方内部派生字段（`skills` 未声明且根有 `SKILL.md` 时为 true），手写会被覆盖 | 手写报 `KPK-MANIFEST-FIELD` |
| `agents` | 只认 `./` 根内**目录**；未声明时若存在 `./agents/` 自动采用 | 非目录报 `KPK-MANIFEST-PATH` |
| `commands` | `./` 目录（递归 `.md`，子目录命令名为 `a/b`）或单个 `.md` 文件（支持数组）；`$ARGUMENTS` 占位（无占位有参数自动追加 `ARGUMENTS: ...`）；frontmatter `name`/`description` | 非目录且非 `.md` 结尾报 `KPK-MANIFEST-PATH` |
| `skillInstructions` | 字符串；调用本插件任意 Skill 时以 `<plugin-instructions>` 拼在技能正文前，随开关启停 | 允许字段，按需精简 |
| `sessionStart` | `{"skill": "<技能裸名>"}`；经 reminder 注入 `<plugin_session_start>` 块并在插件变更/技能目录变化时重算；找不到技能仅记 warn 日志不注入 | 非对象、空 skill、含 `:`、在 `plugin_root` 找不到对应技能均报 `KPK-MANIFEST-SESSIONSTART` |
| `systemPrompt` / `systemPromptPath` | 各 ≤32768 字节，同时存在会拼接后注入；`systemPromptPath` 须 `./` 根内文件 | `KPK-MANIFEST-PROMPT` / `KPK-MANIFEST-PATH` |
| `interface.skillOverrides` | key = 技能目录 basename（`skills/foo/SKILL.md` → `"foo"`），支持 `displayName`/`description` | 不改变调用名，文档规范约束 |
| locale 匹配 | 精确 locale → 语言前缀 → `defaultLocale` 同语言前缀 → 同语言前缀字典序首个；每个 locale json 至少含一个受支持展示字段 | 文档规范约束 |
| 符号链接 | 越出插件根/源根的软链在子目录安装被拒；路径 realpath 越界：`skills`/`agents` 报 error，`commands`/`systemPromptPath`/`interface.locales`/`cwd` 报 warn 忽略 | 包内越界软链报 `KPK-MANIFEST-SYMLINK`（跳过 `.git`） |

### 7.2 Hook 运行器 IO 与退出码契约（1.8.0 `RSt`/`MSt`/`jSt`/`HSt`）

| 进程结果 | 官方处理结果 |
|---|---|
| `exit 2` | `action: block`，取 stderr（trim 后非空则用之，否则默认 `Blocked by <event> hook`）作为拦截原因 |
| `exit 0` 且 stdout JSON 含 `hookSpecificOutput.permissionDecision === "deny"` | `action: block`，原因取 `permissionDecisionReason`（回退 `message` 等） |
| `exit 0` 且 stdout 为其他合法 JSON | 放行，并解析 `additionalContext` / `updatedInput` / `updatedToolOutput` / `message`（均在 `hookSpecificOutput` 内，`message` 顶层或内层皆可） |
| `exit 0` stdout 非合法 JSON 或 schema 不符 | 放行（无附加输出） |
| **`exit 1` 或任何其他非 0 非 2 退出码** | **放行（fail-open）**，只记 Hook 错误 `exited with exit code N` |
| 超时（默认 30s，`timeout` 1–600 秒） | **放行（fail-open）**，先 SIGTERM 后 100ms SIGKILL，记 `timed out after Ns` |

补充细则：
- `additionalContext` 只有 `exitCode` 为 0/缺省、未超时、未出错且未 block 才拼进 `<hook_result hook_event="...">` 注入模型上下文；`updatedInput` 必须是非数组对象、`updatedToolOutput` 是字符串或数组才生效。
- stdin 传入对象经 camelCase→snake_case 转换并附 `hook_event_name`、`session_id`、`cwd`、`tool_input` 等。
- 同一次执行内按 `(cwd, command)` 去重；`matcher` 经 `new RegExp(matcher).test(...)`，非法正则 catch 后返回 false（永不触发）。
- 组织托管 Hook（`enabledManagedHooks`）与用户插件 Hook（`enabledHooks`）分池；`policy.hooks.allowManagedOnly: true` 会屏蔽用户与全局配置 Hook，`policy.hooks.disabled` 可按事件名禁用。

### 7.3 MCP 配置与运行时规则（`kV`/`SBt`/`nVt`/`AW`）

- 配置 `kV` 支持 `stdio`、`http`、`sse` 三种 transport；未写 `transport` 时：`typeof command === "string"` → `stdio`，否则 `typeof url === "string"` → `http`。
- 通用字段：`enabled`（默认 true）、`deferred`、`startupTimeoutMs`、`toolTimeoutMs`、`enabledTools`、`disabledTools`。
- `stdio`：`command` 必须非空（`./` 或纯 PATH 名，禁裸相对子路径和绝对路径——带 `/` 的非 `./` 路径会被 `warn` 并跳过），`args`、`env`、`cwd`（`./` 开头根内）。`command === "node"` 在 Electron 桌面下改写成 `process.execPath` + `ELECTRON_RUN_AS_NODE=1`；默认 `cwd` 为插件根，`env` 自动合入 `KIMI_CODE_HOME`、`KIMI_PLUGIN_ROOT` 及受管 OAuth/baseUrl 身份变量。
- `http`/`sse`：`url` 须为合法 URL，支持 `headers`、`auth: "oauth"`、`bearerTokenEnvVar`；卸载插件时官方对每个 url 调 `cancelAuthorizationFromConfiguration` 与 `invalidateFromConfiguration` 清理 OAuth。
- 单服务开关：用户在设置里可单独启停某个 MCP server，持久化在 `installed.json` 的 `capabilities.mcpServers.<server>.enabled`；生效判断 `AW` 为 `capabilities.mcpServers[t]?.enabled ?? (manifestCfg.enabled !== false)`。插件级 `enabled` 仍为 loader 总启停依据；MCP 排查需两级都看。更新安装期间官方 `withMcpServersSuspended` 临时挂起本插件 MCP。

### 7.4 安装源与 Marketplace 精确字段（`QU`/`GRt`/`JRt`）

- 本地目录（`local-path`）：必须是绝对路径、存在且是目录；插件根就是该目录本身（不支持子目录后缀）。根找不到 manifest 时，官方在报错中列出最多两层内找到的 `kimi.plugin.json` 或 `.kimi-plugin/plugin.json` 子目录并给出安装地址建议（跳过 `.git`/`.kimi-plugin`/`node_modules`/`dist`/`build`/`out`/`target`/`coverage` 等目录名）。
- git 子目录：`#<ref>:<子目录>`（`:` 分隔 ref 与 subpath，ref 不得含非法字符如 `..`/`~`/`^`/`:` 等）、GitHub `/tree/<ref>/<子目录>`、GitLab `/-/tree/...`。
- 压缩包：`gRt` 识别 `.zip|.tar|.tgz|.gz|.bz2|.xz|.7z`；zip URL 也可走 `sha256sum` 校验（64 位 hex）。
- Marketplace 条目 `JRt` 字段：
  - 必需：`id`（字符串）、`source`（兼容 `url`/`downloadUrl`）。`type` 若存在必须为 `"plugin"`（兼容 `"managed"`/`"guide"`）。
  - 可选：`displayName`（兼容 `name`，默认 `id`）、`version`（缺省尝试从源读取）、`sha256sum`（64 hex）、`clients`（过滤后仅保留 `desktop`/`cli`）、`platforms`（非空数组，`macos`/`darwin`→`darwin`、`windows`/`win32`→`win32`、`linux`、`cloud`）、`tier`（`official`/`curated`/`third-party`）、`distribution`（`category` 限 `official`/`third_party`）、`homepage`（兼容 `websiteURL`）、`iconUrl`、`filename`。
  - `platforms` 含 `cloud` 且有匹配其他平台时按 `nW`/`RRt` 规则处理：`platforms` 全为 `cloud` 时 `RRt` 对所有桌面平台可用。


### 7.5 安装复制、`/plugins` TUI 与 Skill 激活 Hook 可见性（2026-12-24 源码核实）

- **官方复制与安装记录**：`copyPluginToManagedRoot` 直接 `fs.cp(sourceRoot, stagingRoot, { recursive: true })`（无目录白名单），暂存目录重命名原子交换，失败回滚旧副本；`recordFrom` 每次安装 `updatedAt: now` 更新、`enabled: existing?.enabled ?? true` 与 `capabilities` 保留。干净安装源目录由调用方或 `install-plugin.py` 保证（排除 `.git`/`tests`/`build`/`docs`/秘密与本地数据，但保留 `host`/`web`/`package.json`/`LICENSE*` 等合法文件）。
- **交互式 TUI `/plugins` 子命令**（`src/tui/commands/plugins.ts`，shell 下无 `kimi plugins` 子命令）：
  - `install`：`rawArgs.trim().split(/\s+/)` 后 `rest.join(" ")` 作为源路径——**路径含空格不加引号**传入，加引号会把引号字符带进路径；`isOfficialPluginSource` 仅认官方 CDN `https` 路径，本地目录一律弹第三方确认框 `PluginInstallTrustConfirmComponent`（options 第 0 项 `Exit`、第 1 项 `Trust and install`，默认光标在 `Exit`）。
  - 子命令全集：`list`、`install`、`marketplace`、`info <id>`、`mcp enable|disable <id> <server>`、`enable <id>`、`disable <id>`、`remove <id>`（有确认框，子命令名是 `remove` 不是 `uninstall`）、`reload`。`mcp` 子开关修改后官方状态提示 `Run /reload or /new to apply.`。
  - 工作区信任弹窗 `TrustPromptComponent`（标题 `Trust this folder?`）：options 第 0 项 `Trust this folder`（默认光标即此项，按回车即信任）、第 1 项 `Don't trust`（Esc 等同 Don't trust 并退出 TUI）。
- **Hook 可见性与 `skill_activation`**：
  - 用户斜杠/提及激活 Skill 时 `origin.kind == "skill_activation"`，不经 `Skill` 工具（无 `PostToolUse`）；官方 `UserPromptSubmit` 过滤条件为 `origin.kind === 'user'` 且 pending `kind === 'normal'`，因此 **`skill_activation` 不触发 `UserPromptSubmit`**。20 个 Hook 事件中没有任何事件在用户 slash 激活 Skill 时触发——闸门 1 需配合 `check.py --session-id` 自证或 `Skill` 工具调用记录。
  - 工具失败触发 `PostToolUseFailure`（`error` 字段带信息、`tool_output` 为空），成功才触发 `PostToolUse`（`tool_output` 字符串截断 2000 字符）。stdin 顶层键统一 camelCase→snake_case（含 `hook_event_name`、`session_id`、`client_type`）。
  - Skill/命令 markdown 支持 `${KIMI_SESSION_ID}` 与 `${KIMI_SKILL_DIR}` 占位替换；`$ARGUMENTS` 会被实参替换（无实参替换为空串），因此在 Skill 正文里向读者展示字面 `$ARGUMENTS` 时应写 HTML 实体 `&#36;ARGUMENTS` 防止被自身替换吃掉。
