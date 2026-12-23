/* @kpk-ui kind=left-entry */
(function () {
  'use strict';
  if (window.__kpiLeftEntryBoot) { return; }
  window.__kpiLeftEntryBoot = true;

  // 使用前把 PLUGIN_ID 改为本插件在 kimi.plugin.json 里的 name，把 STATE_URL 改为本地只读状态接口
  var PLUGIN_ID = 'my-plugin';
  var STATE_URL = 'http://127.0.0.1:17890/plugin-state';
  var POLL_MS = 4000;
  var STYLE_ID = 'kpi-left-entry-style';
  var ROOT_ID = 'kpi-left-entry-root';

  var mounted = false;
  var pollTimer = null;
  var mountRetryTimer = null;
  var timers = [];
  var epoch = 0;
  var reqSeq = 0;

  var CSS = `
.kpi-side-entry {
  display: flex;
  align-items: center;
  gap: var(--sb-gap);
  width: 100%;
  min-width: 0;
  padding: 8px calc(var(--sb-pad-x) - var(--sb-inset));
  border: none;
  border-radius: var(--radius-sm);
  background: transparent;
  color: var(--color-text);
  font-family: var(--font-ui);
  font-size: var(--text-sm);
  font-weight: var(--weight-medium);
  line-height: var(--leading-tight);
  text-align: left;
  cursor: pointer;
}
.kpi-side-entry > svg {
  flex: none;
  color: inherit;
}
.kpi-side-label {
  flex: 1;
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.kpi-side-entry:hover {
  background: var(--sb-hover);
}
.kpi-side-entry:focus-visible {
  outline: none;
  box-shadow: var(--p-focus-ring);
}
.kpi-side-entry.is-open {
  background: var(--sb-selected);
  color: var(--color-text);
}
`;

  function isPluginEnabled() {
    if (typeof fetch !== 'function') { return Promise.resolve(false); }
    return fetch(STATE_URL, { method: 'GET', credentials: 'omit' })
      .then(function (res) { return res.ok ? res.json() : { enabled: false }; })
      .then(function (data) { return Boolean(data && data.enabled === true); })
      .catch(function () { return false; });
  }

  function ensureStyles() {
    if (!document.getElementById(STYLE_ID)) {
      var st = document.createElement('style');
      st.id = STYLE_ID;
      st.textContent = CSS;
      document.head.appendChild(st);
    }
  }

  function findMount() {
    var side = document.querySelector('aside.side');
    if (!side) { return null; }
    var col = side.querySelector('.col') || side;
    return { col: col, footer: col.querySelector('.side-footer'), searchBtn: col.querySelector('button.search') };
  }

  function mount() {
    if (mounted && document.getElementById(ROOT_ID)) { return true; }
    var anchor = findMount();
    if (!anchor) { return false; }
    ensureStyles();
    var wrap = document.createElement('div');
    wrap.id = ROOT_ID;
    wrap.innerHTML = '<button type="button" class="kpi-side-entry">' +
      '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">' +
      '<path d="M4 5.5h16M4 12h16M4 18.5h10"></path></svg>' +
      '<span class="kpi-side-label">示例面板</span>' +
      '</button>';
    var btn = wrap.querySelector('.kpi-side-entry');
    var labelEl = btn.querySelector('.kpi-side-label');
    if (labelEl) { btn.title = labelEl.textContent; }

    if (anchor.searchBtn && anchor.searchBtn.parentNode === anchor.col) {
      anchor.col.insertBefore(wrap, anchor.searchBtn.nextSibling);
    } else if (anchor.footer && anchor.footer.parentNode === anchor.col) {
      anchor.col.insertBefore(wrap, anchor.footer);
    } else {
      anchor.col.appendChild(wrap);
    }

    btn.addEventListener('click', function () {
      var isOpen = btn.classList.toggle('is-open');
      btn.setAttribute('aria-pressed', isOpen ? 'true' : 'false');
      window.dispatchEvent(new CustomEvent('kpi-left-entry:toggle', { detail: { open: isOpen, plugin: PLUGIN_ID } }));
    });
    mounted = true;
    window.__kpiLeftEntryMounted = true;
    return true;
  }

  function clearAllTimers() {
    if (pollTimer) { clearInterval(pollTimer); pollTimer = null; }
    if (mountRetryTimer) { clearTimeout(mountRetryTimer); mountRetryTimer = null; }
    while (timers.length) { clearInterval(timers.pop()); }
  }

  function teardown() {
    epoch += 1;
    var node = document.getElementById(ROOT_ID);
    if (node && node.parentNode) { node.remove(); }
    window.removeEventListener('focus', onForeground);
    document.removeEventListener('visibilitychange', onForeground);
    clearAllTimers();
    mounted = false;
    window.__kpiLeftEntryMounted = false;
  }

  function reconcile() {
    var myEpoch = epoch;
    var mySeq = ++reqSeq;
    isPluginEnabled().then(function (enabledState) {
      if (mySeq !== reqSeq || myEpoch !== epoch) { return; }
      if (!enabledState) {
        teardown();
        startPolling();
      } else if (!mounted) {
        if (!mount() && !mountRetryTimer) {
          mountRetryTimer = setTimeout(function () {
            mountRetryTimer = null;
            if (myEpoch !== epoch) { return; }
            reconcile();
          }, 500);
        }
      }
    });
  }

  function startPolling() {
    if (pollTimer) { return; }
    pollTimer = setInterval(function () {
      if (!document.hidden) { reconcile(); }
    }, POLL_MS);
    window.removeEventListener('focus', onForeground);
    document.removeEventListener('visibilitychange', onForeground);
    window.addEventListener('focus', onForeground);
    document.addEventListener('visibilitychange', onForeground);
  }

  function onForeground() {
    if (!document.hidden) { reconcile(); }
  }

  reconcile();
  startPolling();
  window.__kpiLeftEntryTeardown = teardown;
})();
