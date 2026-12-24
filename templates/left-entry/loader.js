/* @kpk-ui kind=left-entry */
(function () {
  'use strict';
  if (window.__kpiLeftEntryBoot) { return; }
  window.__kpiLeftEntryBoot = true;

  // 使用前把 PLUGIN_ID 改为本插件在 kimi.plugin.json 里的 name，把 STATE_URL 改为本地只读状态接口
  var PLUGIN_ID = 'my-plugin';
  var STATE_URL = 'http://127.0.0.1:17890/plugin-state';
  var POLL_MS = 4000;
  var STATE_TIMEOUT_MS = 1500;
  var MOUNT_RETRY_MS = 500;
  var MAX_MOUNT_RETRIES = 20;
  var STYLE_ID = 'kpi-left-entry-style';
  var ROOT_ID = 'kpi-left-entry-root';

  var mounted = false;
  var pollTimer = null;
  var mountRetryTimer = null;
  var mountAttempts = 0;
  var epoch = 0;
  var reqSeq = 0;

  var CSS = `
.kpi-side-entry {
  display: flex;
  align-items: center;
  gap: var(--sb-gap);
  width: 100%;
  min-width: 0;
  grid-column: 1 / -1;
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
    var ctrl = (typeof AbortController === 'function') ? new AbortController() : null;
    var timer = null;
    var opts = { method: 'GET', credentials: 'omit' };
    if (ctrl) { opts.signal = ctrl.signal; }
    var timeoutPromise = new Promise(function (_, reject) {
      timer = setTimeout(function () {
        if (ctrl) { try { ctrl.abort(); } catch (e) {} }
        reject(new Error('plugin-state timeout'));
      }, STATE_TIMEOUT_MS);
    });
    var req = fetch(STATE_URL, opts)
      .then(function (res) { return res.ok ? res.json() : { enabled: false }; })
      .then(function (data) {
        return Boolean(data && data.enabled === true && (!data.plugin || data.plugin === PLUGIN_ID));
      });
    return Promise.race([req, timeoutPromise])
      .then(function (ok) { if (timer) { clearTimeout(timer); timer = null; } return ok; })
      .catch(function () { if (timer) { clearTimeout(timer); timer = null; } return false; });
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
    var searchBtn = side.querySelector('button.search') || document.querySelector('button.search');
    var footer = side.querySelector('.side-footer');
    return { side: side, footer: footer, searchBtn: searchBtn };
  }

  function mount() {
    if (mounted && document.getElementById(ROOT_ID)) { return true; }
    var anchor = findMount();
    if (!anchor || (!anchor.searchBtn && !anchor.footer)) { return false; }
    ensureStyles();
    var tmp = document.createElement('div');
    tmp.innerHTML = '<button type="button" class="kpi-side-entry" aria-pressed="false">' +
      '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">' +
      '<path d="M4 5.5h16M4 12h16M4 18.5h10"></path></svg>' +
      '<span class="kpi-side-label">示例面板</span>' +
      '</button>';
    var btn = tmp.firstChild;
    if (!btn) { return false; }
    btn.id = ROOT_ID;

    if (anchor.searchBtn && anchor.searchBtn.parentNode) {
      anchor.searchBtn.parentNode.insertBefore(btn, anchor.searchBtn.nextSibling);
    } else if (anchor.footer && anchor.footer.parentNode) {
      anchor.footer.parentNode.insertBefore(btn, anchor.footer);
    } else {
      return false;
    }

    btn.addEventListener('click', function () {
      var cur = document.getElementById(ROOT_ID) || btn;
      var isOpen = !cur.classList.contains('is-open');
      applyOpenState(cur, isOpen);
      window.dispatchEvent(new CustomEvent('kpi-left-entry:toggle', { detail: { open: isOpen, plugin: PLUGIN_ID } }));
    });
    mounted = true;
    window.__kpiLeftEntryMounted = true;
    return true;
  }

  function applyOpenState(btn, isOpen) {
    if (!btn) { return; }
    btn.classList.toggle('is-open', isOpen);
    btn.setAttribute('aria-pressed', isOpen ? 'true' : 'false');
  }

  function onOverlayState(ev) {
    var d = ev && ev.detail;
    if (!d || d.plugin !== PLUGIN_ID) { return; }
    applyOpenState(document.getElementById(ROOT_ID), Boolean(d.open));
  }

  function clearAllTimers() {
    if (pollTimer) { clearInterval(pollTimer); pollTimer = null; }
    if (mountRetryTimer) { clearTimeout(mountRetryTimer); mountRetryTimer = null; }
  }

  function teardown() {
    epoch += 1;
    var node = document.getElementById(ROOT_ID);
    if (node) { node.remove(); }
    var st = document.getElementById(STYLE_ID);
    if (st) { st.remove(); }
    clearAllTimers();
    window.removeEventListener('focus', onForeground);
    document.removeEventListener('visibilitychange', onForeground);
    mounted = false;
    window.__kpiLeftEntryMounted = false;
  }

  function scheduleMountRetry(myEpoch) {
    if (mountRetryTimer || mountAttempts >= MAX_MOUNT_RETRIES) { return; }
    mountAttempts += 1;
    mountRetryTimer = setTimeout(function () {
      mountRetryTimer = null;
      if (myEpoch !== epoch) { return; }
      reconcile();
    }, MOUNT_RETRY_MS);
  }

  function reconcile() {
    var myEpoch = epoch;
    var mySeq = ++reqSeq;
    isPluginEnabled().then(function (enabledState) {
      if (mySeq !== reqSeq || myEpoch !== epoch) { return; }
      if (!enabledState) {
        teardown();
        startPolling();
      } else {
        startPolling();
        if (!mounted || !document.getElementById(ROOT_ID)) {
          if (!mount()) { scheduleMountRetry(myEpoch); }
        }
      }
    });
  }

  function startPolling() {
    if (!pollTimer) {
      pollTimer = setInterval(function () {
        if (!document.hidden) { reconcile(); }
      }, POLL_MS);
    }
    window.removeEventListener('focus', onForeground);
    document.removeEventListener('visibilitychange', onForeground);
    window.addEventListener('focus', onForeground);
    document.addEventListener('visibilitychange', onForeground);
  }

  function onForeground() {
    if (document.hidden) { return; }
    mountAttempts = 0;
    reconcile();
  }

  window.addEventListener('kpi-fullpage:state', onOverlayState);
  reconcile();
  startPolling();
  window.__kpiLeftEntryTeardown = teardown;
})();
