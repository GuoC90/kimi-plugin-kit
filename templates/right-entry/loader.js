/* @kpk-ui kind=right-entry */
(function () {
  'use strict';
  if (window.__kpiRightEntryBoot) { return; }
  window.__kpiRightEntryBoot = true;

  var PLUGIN_ID = 'my-plugin';
  var STATE_URL = 'http://127.0.0.1:17890/plugin-state';
  var POLL_MS = 4000;
  var STATE_TIMEOUT_MS = 1500;
  var MOUNT_RETRY_MS = 500;
  var MAX_MOUNT_RETRIES = 20;
  var LIST_ID = 'kpi-right-entry-list';
  var STYLE_ID = 'kpi-right-entry-style';

  var mounted = false;
  var pollTimer = null;
  var mountRetryTimer = null;
  var mountAttempts = 0;
  var epoch = 0;
  var reqSeq = 0;

  var CSS = `
.kpi-right-list {
  display: flex;
  flex-direction: column;
  justify-content: center;
  gap: var(--space-3);
  width: min(288px, 100%);
  margin-inline: auto;
  padding: var(--space-2) 0;
}
.kpi-right-entry {
  height: 32px;
  min-width: 0;
  width: 100%;
  display: flex;
  align-items: center;
  gap: var(--space-1);
  padding: 0 10px;
  border: none;
  border-radius: var(--radius-md);
  background: transparent;
  color: var(--color-text-muted);
  font-family: var(--font-ui);
  font-size: var(--text-base);
  line-height: 20px;
  text-align: left;
  cursor: pointer;
}
.kpi-right-entry.has-icon {
  padding-left: var(--space-2);
  padding-right: 10px;
}
.kpi-right-entry > svg {
  flex: none;
  color: inherit;
}
.kpi-right-text {
  flex: 1;
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.kpi-right-entry .ui-kbd {
  margin-left: auto;
  flex: none;
  display: inline-flex;
  align-items: center;
  gap: 3px;
  color: inherit;
}
.kpi-right-entry .ui-kbd__key {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-width: 18px;
  height: 18px;
  padding: 0 5px;
  border: var(--p-hairline) solid var(--color-line);
  border-radius: var(--radius-xs);
  background: transparent;
  color: inherit;
  font-family: var(--font-ui);
  font-size: var(--text-xs);
}
.kpi-right-entry.is-active {
  background: var(--color-fill-1);
  color: var(--color-text);
}
.kpi-right-entry:hover:not(:disabled) {
  background: var(--color-hover);
}
.kpi-right-entry:focus-visible {
  outline: none;
  box-shadow: var(--p-focus-ring);
}
.kpi-right-entry:disabled {
  color: var(--color-text-faint);
  cursor: default;
}
`;

  var ITEMS = [
    { id: 'preview', label: '页面预览', action: 'preview' },
    { id: 'files', label: '文件浏览', action: 'files', active: true }
  ];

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

  function createRow(item) {
    var wrap = document.createElement('div');
    wrap.innerHTML = '<button type="button" class="kpi-right-entry has-icon" data-action="' + item.action + '">' +
      '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">' +
      '<rect x="4" y="4" width="16" height="16" rx="2"></rect><path d="M9 4v16"></path></svg>' +
      '<span class="kpi-right-text">' + item.label + '</span>' +
      '</button>';
    var btn = wrap.firstChild;
    btn.disabled = Boolean(item.disabled);
    if (item.active) { btn.classList.add('is-active'); }
    btn.addEventListener('click', function () {
      window.dispatchEvent(new CustomEvent('kpi-right-entry:select', { detail: { action: item.action, plugin: PLUGIN_ID } }));
    });
    return btn;
  }

  function mount() {
    if (mounted && document.getElementById(LIST_ID)) { return true; }
    var host = document.querySelector('.global-preview .pt-body');
    if (!host) { return false; }
    if (!document.getElementById(STYLE_ID)) {
      var st = document.createElement('style');
      st.id = STYLE_ID;
      st.textContent = CSS;
      document.head.appendChild(st);
    }
    var list = document.createElement('div');
    list.className = 'kpi-right-list';
    list.id = LIST_ID;
    list.setAttribute('role', 'group');
    ITEMS.forEach(function (item) { list.appendChild(createRow(item)); });
    host.appendChild(list);
    mounted = true;
    window.__kpiRightEntryMounted = true;
    return true;
  }

  function clearAllTimers() {
    if (pollTimer) { clearInterval(pollTimer); pollTimer = null; }
    if (mountRetryTimer) { clearTimeout(mountRetryTimer); mountRetryTimer = null; }
  }

  function teardown() {
    epoch += 1;
    var domNode = document.getElementById(LIST_ID);
    if (domNode) { domNode.remove(); }
    var st = document.getElementById(STYLE_ID);
    if (st) { st.remove(); }
    clearAllTimers();
    window.removeEventListener('focus', onForeground);
    document.removeEventListener('visibilitychange', onForeground);
    mounted = false;
    window.__kpiRightEntryMounted = false;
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
        if (!mounted || !document.getElementById(LIST_ID)) {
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

  reconcile();
  startPolling();
  window.__kpiRightEntryTeardown = teardown;
})();
