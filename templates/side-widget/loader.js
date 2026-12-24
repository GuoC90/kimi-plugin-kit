/* @kpk-ui kind=side-widget */
(function () {
  'use strict';
  if (window.__kpiSideWidgetBoot) { return; }
  window.__kpiSideWidgetBoot = true;

  var PLUGIN_ID = 'my-plugin';
  var STATE_URL = 'http://127.0.0.1:17890/plugin-state';
  var POLL_MS = 4000;
  var STATE_TIMEOUT_MS = 1500;
  var MOUNT_RETRY_MS = 500;
  var MAX_MOUNT_RETRIES = 20;
  var ROOT_CLASS = 'kpi-side-widget';
  var STYLE_ID = 'kpi-side-widget-style';

  var mounted = false;
  var pollTimer = null;
  var mountRetryTimer = null;
  var mountAttempts = 0;
  var epoch = 0;
  var reqSeq = 0;

  var CSS = `
.kpi-side-widget {
  font-family: var(--font-ui);
  font-size: var(--text-xs);
  font-weight: var(--weight-regular);
  color: var(--color-text);
  background: var(--color-bg);
  border-radius: var(--radius-sm);
  padding: var(--space-2);
  margin: var(--space-1) var(--space-2);
  min-width: 0;
}
.kpiw-header {
  min-height: 28px;
  display: flex;
  align-items: center;
  gap: var(--space-2);
  color: var(--color-text);
  font-size: var(--text-xs);
  font-weight: var(--weight-medium);
}
.kpiw-header > svg {
  flex: none;
  color: var(--color-text-faint);
}
.kpiw-title {
  flex: 1;
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  color: var(--color-text);
}
.kpiw-badge {
  height: 22px;
  min-width: 0;
  padding: 0 var(--space-2);
  border: var(--p-hairline) solid var(--color-line);
  border-radius: var(--radius-xs);
  background: transparent;
  color: var(--color-text-muted);
  font-family: var(--font-ui);
  font-size: var(--text-xs);
  font-weight: var(--weight-regular);
  cursor: pointer;
}
.kpiw-row {
  width: 100%;
  min-height: 28px;
  display: flex;
  align-items: center;
  gap: var(--space-2);
  padding: 0 var(--space-2);
  border: 0;
  border-radius: var(--radius-xs);
  background: transparent;
  color: var(--color-text-muted);
  font-family: var(--font-ui);
  font-size: var(--text-xs);
  text-align: left;
  cursor: pointer;
}
.kpiw-badge:hover,
.kpiw-row:hover {
  background: var(--color-hover);
}
.kpiw-badge:focus-visible,
.kpiw-row:focus-visible {
  outline: none;
  box-shadow: var(--p-focus-ring);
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

  function mountWidget() {
    if (mounted && document.querySelector('.' + ROOT_CLASS)) { return true; }
    var side = document.querySelector('aside.side');
    if (!side) { return false; }
    var col = side.querySelector('.col') || side;
    var footer = col.querySelector('.side-footer');
    if (!footer) { return false; }
    if (!document.getElementById(STYLE_ID)) {
      var st = document.createElement('style');
      st.id = STYLE_ID;
      st.textContent = CSS;
      document.head.appendChild(st);
    }

    var root = document.createElement('div');
    root.className = ROOT_CLASS;
    root.innerHTML =
      '<div class="kpiw-header">' +
        '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">' +
        '<path d="M4 12a8 8 0 1 0 16 0 8 8 0 1 0-16 0"></path><path d="M12 8v4l2 2"></path></svg>' +
        '<span class="kpiw-title">用量概览</span>' +
        '<button type="button" class="kpiw-badge">详情</button>' +
      '</div>' +
      '<button type="button" class="kpiw-row">查看完整统计</button>';

    root.querySelector('.kpiw-badge').addEventListener('click', function (ev) {
      ev.stopPropagation();
      window.dispatchEvent(new CustomEvent('kpi-side-widget:open-detail', { detail: { plugin: PLUGIN_ID } }));
    });
    root.querySelector('.kpiw-row').addEventListener('click', function () {
      window.dispatchEvent(new CustomEvent('kpi-side-widget:open-stats', { detail: { plugin: PLUGIN_ID } }));
    });

    if (footer && footer.parentNode === col) {
      col.insertBefore(root, footer);
    } else if (footer && footer.parentNode) {
      footer.parentNode.insertBefore(root, footer);
    } else {
      return false;
    }
    mounted = true;
    window.__kpiSideWidgetMounted = true;
    return true;
  }

  function clearAllTimers() {
    if (pollTimer) { clearInterval(pollTimer); pollTimer = null; }
    if (mountRetryTimer) { clearTimeout(mountRetryTimer); mountRetryTimer = null; }
  }

  function teardown() {
    epoch += 1;
    var domNode = document.querySelector('.' + ROOT_CLASS);
    if (domNode) { domNode.remove(); }
    var st = document.getElementById(STYLE_ID);
    if (st) { st.remove(); }
    clearAllTimers();
    window.removeEventListener('focus', onForeground);
    document.removeEventListener('visibilitychange', onForeground);
    mounted = false;
    window.__kpiSideWidgetMounted = false;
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
        if (!mounted || !document.querySelector('.' + ROOT_CLASS)) {
          if (!mountWidget()) { scheduleMountRetry(myEpoch); }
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
  window.__kpiSideWidgetTeardown = teardown;
})();
