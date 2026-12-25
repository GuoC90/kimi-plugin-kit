# kimi-plugin-kit

[![CI](https://github.com/GuoC90/kimi-plugin-kit/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/GuoC90/kimi-plugin-kit/actions/workflows/ci.yml)
[![Python 3.9+](https://img.shields.io/badge/Python-3.9%2B-blue)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

An official-native plugin and engineering toolkit for **Kimi Code** plugin development: official plugin registration and lifecycle, five UI-aligned entry contracts, deterministic packaging, and rule-guardrail hooks controlled by the official plugin toggle.

> **中文简介**：`kimi-plugin-kit`（设置中显示为「Kimi 插件工程规范」）是面向 Kimi Code 插件开发与交付的官方原生插件。它规范插件在官方托管目录中的注册与启停，提供左栏、右栏、会话详情、侧栏小面板与无顶栏整页五类官方对齐 UI 模板，附带对称打包/秘密扫描/官方注册核验脚本，以及由官方插件开关统一启停的防呆检查 Hook。所有插件均通过官方通道安装，绝不手写 `installed.json`。

The authoritative version is `kimi.plugin.json` → `version`. Full rule reference: [`skills/kimi-plugin-kit/SKILL.md`](skills/kimi-plugin-kit/SKILL.md). Design notes: [`docs/DESIGN.md`](docs/DESIGN.md). Exact UI metrics and selectors: [`references/visual-spec.md`](references/visual-spec.md).

## Highlights

- **Official registration first**: every plugin ships with `kimi.plugin.json`, installs into `~/.kimi-code/plugins/managed/<id>/` through an official install path, and is visible and toggleable under **Settings → Plugins**. Plugin hooks live in manifest `hooks`, never in global `config.toml`.
- **Five official-aligned UI templates**: `left-entry`, `right-entry`, `session-info-entry`, `side-widget`, and `full-page` (headerless overlay covering everything right of the sidebar, entered and exited by clicking the left-entry button). Loaders implement the official `enabled` toggle lifecycle against a local read-only `/plugin-state` endpoint.
- **Deterministic packaging & checks**: symmetric denylist packaging, secret scanning, symlink rejection, `VERSION`/`CHANGELOG.md` consistency checks, and optional `entryPayload` verification against the host `desktop-dist` payload.
- **Dual-gate guardrail hooks**: four manifest-declared hooks (`timeout: 5`, started/stopped by the official plugin switch) guard `Edit`/`Write` previews, narrow Bash redirect bypasses, and skill-activation state, with cleanup on session end.
- **Zero-dependency runtime & tests**: Python 3.9+ standard library only; Node.js is used for `--check` syntax validation and the zero-dependency DOM lifecycle test harness.

## Two Entry Routes (Official Facts)

Kimi Code's official `kimi.plugin.json` (verified against 1.8.0) has **no field** that auto-injects a loader `.js` into the main renderer (`inject` and similar fields are ignored). This kit therefore distinguishes two honest routes:

- **Route A — pure official capabilities (preferred for new plugins)**: `commands`, `mcpServers`, `skills`, `hooks`, `agents`, etc. Pages open in the built-in browser or an external browser. Zero DOM injection, no `/plugin-state` needed, 100% controlled by the official plugin switch.
- **Route B — official hosting + DOM enhancement**: the package is officially installed into `managed` so official capabilities follow the switch. DOM loaders rely on a host `<script>` bootstrap tag and poll a local read-only `/plugin-state` endpoint for official `enabled`, calling `teardown()` and cleaning up DOM, timers, listeners, and observers when disabled. Every DOM loader plugin must also provide `commands` as a fallback entry. Bootstrap tags can be wiped by client upgrades or redeployment; restore them with the plugin's explicit maintenance flag and ask the user to press `Cmd+R` themselves at a convenient time.

**Respect existing product design**: when adapting an existing plugin, keep its current entry points and interactions by default. Never remove entry points or switch routes just to pass checks without the user's explicit consent.

## Five UI Templates

| Kind | Where it lives | Template | Notes |
|---|---|---|---|
| `left-entry` | Left sidebar primary button | [`templates/left-entry/`](templates/left-entry/) | Directly after `button.search` in `aside.side > div.col > .sidebar-actions`, `grid-column: 1 / -1`, dispatches `kpi-left-entry:toggle` |
| `right-entry` | Right panel launcher list | [`templates/right-entry/`](templates/right-entry/) | Aligned with `PanelLauncher` `.ui-button--md` |
| `session-info-entry` | Session info panel sections | [`templates/session-info-entry/`](templates/session-info-entry/) | Aligned with `.sit-section` / `.sit-link` |
| `side-widget` | Persistent side widget | [`templates/side-widget/`](templates/side-widget/) | Mounted before `.side-footer` inside `.col` |
| `full-page` | Headerless full overlay | [`templates/full-page/`](templates/full-page/) | Covers `top/right/bottom: 0` and left edge at `getSidebarRight()`, Esc to close, singleton iframe keeps page state |

`left-entry` and `full-page` sync open state over two window events: `kpi-left-entry:toggle` and `kpi-fullpage:state` (`.is-open` and `aria-pressed` stay consistent whether toggled from the button or closed with Esc). Set the same `PLUGIN_ID` and `STATE_URL` in both loaders when combining them.

Starter package skeleton: [`templates/plugin-package/`](templates/plugin-package/) (manifest, locales, `commands`, and a hook-launched `host/plugin-state.mjs` status server).

## Installation

Requirements: Kimi Code client, Python 3.9+ (stdlib only), and Node.js for JS syntax checks (found via `KPK_NODE_BIN` → PATH → fallback locations).

Clone or download this repository, then install through an official path (none of these write `installed.json` directly):

```bash
# Option 1 (recommended for development): official TUI installer wrapped by this kit
# Packages a clean staging source (denylist applied), drives `kimi` TUI `/plugins install` via pty,
# handles workspace/plugin trust prompts, and verifies managed version and preserved `enabled`.
python3 /absolute/path/to/kimi-plugin-kit/scripts/install-plugin.py \
  --source-dir /absolute/path/to/kimi-plugin-kit \
  --install
```

Or use official manual routes:

- **Desktop**: **Settings → Plugins → Custom**, point to a clean source directory. To generate one with the denylist applied (`build/install-src/` plus a versioned zip), run `python3 scripts/install-plugin.py` inside the kit root.
- **Interactive TUI**: run `/plugins install /absolute/path/to/kimi-plugin-kit` (or a supported Git/GitHub source such as `https://github.com/GuoC90/kimi-plugin-kit`) and choose **Trust and install**. To uninstall in the TUI, use `/plugins remove <id>` (not `uninstall`).

To install your **own** plugin using this kit, pass your plugin's source root to `--source-dir`. Installing or updating is also available from the desktop **Settings → Plugins** toggle; updates preserve the existing `enabled` choice.

## Commands, Skill, and Checker CLI

Slash commands registered by this plugin:

- `/kimi-plugin-kit:check-ui <path>` — check a target plugin directory, manifest, or file against kit engineering and UI rules.
- `/kimi-plugin-kit:doctor` — read-only self-check of kit version consistency, rule checks, hooks, and official installation state.

The bundled skill is loaded via the `Skill` tool using its full listed name (locally `kimi-plugin-kit:kimi-plugin-kit`). When a user invokes a skill via slash/mention, the official client fires no Hook event for it; if Gate 1 blocks a write even though the skill text is already in context, self-prove with `--session-id`:

```bash
python3 <kit-root>/scripts/check.py <target-dir-or-file> --require-registered
python3 <kit-root>/scripts/check.py <target-file> --session-id "${KIMI_SESSION_ID}"

# Packaging and official installation consistency checks
python3 <kit-root>/scripts/install-plugin.py --source-dir <plugin-src> --check
python3 <kit-root>/scripts/install-plugin.py --source-dir <plugin-src> --check-registered
```

### Packaging and Guardrail Rules Worth Knowing

- **Symmetric denylist**: excludes `.git`, `.gitignore`, `.kpkignore`, `__pycache__`, `*.pyc`, `.DS_Store`, `*.log`, top-level `build/`/`tests/`/`docs/`, `.env` / `.env.*` (except `.env.example`), and private key patterns. Keeps legitimate runtime files (`host/`, `web/`, `desktop/`, `mcp/`, `assets/`, `package.json`, `LICENSE*`, etc.). Extra project-specific exclusions go in `.kpkignore` (applied symmetrically to source and `managed` comparisons).
- **No package symlinks / secrets**: symlinks are rejected (`KPK-PACK-SYMLINK`); PEM private key headers and common cloud key IDs are rejected without printing the secret (`KPK-PACK-SECRET`).
- **Optional `entryPayload`**: in a plugin's `kpk.config.json`, setting `entryPayload` (`source`, `payloadFile`, `tagSrcIncludes`) makes `--require-registered` verify that source loader bytes match the host `desktop-dist` payload and the bootstrap tag in `index.html` points to that local payload.
- **Hook boundaries**: PreToolUse blocks (exit `2` or JSON `permissionDecision: "deny"`) apply to `Edit`/`Write` previews and narrow Bash redirect patterns; non-zero exit codes other than `2` and timeouts fail open. Hooks are guardrails against accidental edits, **not** a security sandbox against arbitrary subprocess writes (`node script.mjs`, etc.).
- **Rule levels and exemptions**: core SVG/icon, official token, lifecycle, and structure rules are `error` level. Only `KPK-STYLE-LABEL` (2–6 Chinese chars label suggestion) and `KPK-PAGE-STYLE` (bridge CSS / narrow breakpoint suggestions) are `style` level (reported by `check.py`, filtered with `--no-style`, never blocked by the hook). Business status colors can be exempted locally with `/* @kpk-style-exempt: RULE_ID specific reason */` (check view: `check.py --respect-exemptions`).

## Lifecycle Test Harness

`testing/lifecycle-harness.mjs` is distributed inside the official package and can be used against any plugin's loader:

```bash
node testing/lifecycle-harness.mjs <loader.js> <left|right|sit|widget|page>
# End-to-end left-entry + full-page combo:
node testing/lifecycle-harness.mjs <left-loader.js> combo <full-page-loader.js>
```

## Development and CI

Repository root is both the git repo and the plugin package root. Development-only paths (`tests/`, `docs/`, `.github/`) are excluded from the runtime install package (`.github/` via `.kpkignore`).

Run from the repository root (Python 3.9+ and Node):

```bash
python3 -m unittest discover -s tests -v
for f in templates/*/loader.js testing/lifecycle-harness.mjs; do node --check "$f"; done
node --check templates/plugin-package/host/plugin-state.mjs
python3 scripts/check.py .
python3 scripts/check.py templates/plugin-package
```

GitHub Actions (`.github/workflows/ci.yml`) runs on pushes to `main`, pull requests, and manual dispatch across Python 3.9 / 3.12 on `ubuntu-22.04` with Node 20, executing the checks above plus package zip and denylist assertions. CI intentionally never runs real `--install` or `git push`.

## Documentation and License

- Engineering rule reference (distributed with the plugin): [`skills/kimi-plugin-kit/SKILL.md`](skills/kimi-plugin-kit/SKILL.md)
- UI visual specification: [`references/visual-spec.md`](references/visual-spec.md)
- Architecture and design decisions: [`docs/DESIGN.md`](docs/DESIGN.md)
- Release history: [`CHANGELOG.md`](CHANGELOG.md)

Licensed under the [MIT License](LICENSE).
