/* @kpk-ui kind=full-page */
(function () {
  'use strict';
  if (window.__kpiFullPageBoot) { return; }
  window.__kpiFullPageBoot = true;

  var PAGE_URL = 'http://127.0.0.1:17890/';
  var PAGE_TITLE = '示例面板';
  var OVERLAY_ID = 'kpi-fullpage-overlay';
  var iframeEl = null;
  var overlayEl = null;
  var isOpen = false;

  var CSS = `
.kpi-overlay {
  position: fixed;
  top: 0;
  right: 0;
  bottom: 0;
  --kpi-overlay-z: 900;
  z-index: var(--kpi-overlay-z);
  display: flex;
  flex-direction: column;
  background: var(--color-bg);
  color: var(--color-text);
  font-family: var(--font-ui);
  min-width: 0;
}
.kpi-overlay-header {
  display: flex;
  align-items: center;
  gap: var(--space-2);
  height: 44px;
  padding: 0 var(--space-3);
  border-bottom: var(--p-hairline) solid var(--color-line);
  background: var(--color-bg);
  flex: none;
}
.kpi-overlay-title {
  font-family: var(--font-ui);
  font-size: var(--text-sm);
  font-weight: var(--weight-medium);
  color: var(--color-text);
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.kpi-overlay-status {
  flex: 1;
  min-width: 0;
  font-family: var(--font-ui);
  font-size: var(--text-xs);
  color: var(--color-text-muted);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.kpi-overlay-btn {
  height: 30px;
  display: inline-flex;
  align-items: center;
  gap: var(--space-1);
  padding: 0 var(--space-2);
  border: 0;
  border-radius: var(--radius-md);
  background: transparent;
  color: var(--color-text);
  font-family: var(--font-ui);
  font-size: var(--text-xs);
  cursor: pointer;
  flex: none;
}
.kpi-overlay-btn:hover {
  background: var(--color-hover);
}
.kpi-overlay-btn:focus-visible {
  outline: none;
  box-shadow: var(--p-focus-ring);
}
.kpi-overlay-body {
  flex: 1;
  min-height: 0;
  position: relative;
  background: var(--color-bg);
}
.kpi-overlay-body iframe {
  width: 100%;
  height: 100%;
  border: 0;
  background: var(--color-bg);
}
`;

  function getSidebarRight() {
    var side = document.querySelector('aside.side');
    if (side) {
      var rect = side.getBoundingClientRect();
      if (rect.width > 0) { return Math.round(rect.right); }
    }
    return 0;
  }

  function syncLeftOffset() {
    if (overlayEl) {
      overlayEl.style.left = getSidebarRight() + 'px';
    }
  }

  function ensureOverlay() {
    var existing = document.getElementById(OVERLAY_ID);
    if (existing) {
      overlayEl = existing;
      iframeEl = existing.querySelector('iframe');
      return overlayEl;
    }
    if (!document.getElementById('kpi-fullpage-style')) {
      var st = document.createElement('style');
      st.id = 'kpi-fullpage-style';
      st.textContent = CSS;
      document.head.appendChild(st);
    }

    var host = document.createElement('div');
    host.innerHTML =
      '<div class="kpi-overlay" id="kpi-fullpage-overlay" role="region" aria-label="示例面板">' +
        '<div class="kpi-overlay-header">' +
          '<span class="kpi-overlay-title">示例面板</span>' +
          '<span class="kpi-overlay-status">页面已就绪</span>' +
          '<button type="button" class="kpi-overlay-btn kpi-overlay-external">' +
            '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">' +
            '<path d="M14 4h6v6M20 4l-9 9"></path><path d="M18 13v6a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V7a1 1 0 0 1 1-1h6"></path></svg>' +
            '<span>在独立窗口打开</span>' +
          '</button>' +
          '<button type="button" class="kpi-overlay-btn kpi-overlay-close">返回对话 (Esc)</button>' +
        '</div>' +
        '<div class="kpi-overlay-body"></div>' +
      '</div>';
    overlayEl = host.firstChild;
    overlayEl.style.display = 'none';
    document.body.appendChild(overlayEl);

    var body = overlayEl.querySelector('.kpi-overlay-body');
    iframeEl = document.createElement('iframe');
    iframeEl.src = PAGE_URL;
    iframeEl.setAttribute('loading', 'eager');
    body.appendChild(iframeEl);

    overlayEl.querySelector('.kpi-overlay-external').addEventListener('click', function () {
      window.open(PAGE_URL, '_blank', 'noopener');
    });
    overlayEl.querySelector('.kpi-overlay-close').addEventListener('click', function () {
      closeOverlay();
    });
    window.addEventListener('keydown', onKeydown);
    window.addEventListener('resize', onResize);
    return overlayEl;
  }

  function onKeydown(ev) {
    if (!isOpen) { return; }
    if (ev.key === 'Escape') {
      ev.preventDefault();
      closeOverlay();
    }
  }

  function onResize() {
    syncLeftOffset();
  }

  var enabledNow = false;

  function showOverlayInternal() {
    ensureOverlay();
    syncLeftOffset();
    isOpen = true;
    overlayEl.style.display = 'flex';
  }

  function openOverlay() {
    if (!enabledNow) { return false; }
    showOverlayInternal();
    return true;
  }

  function closeOverlay() {
    if (overlayEl) {
      isOpen = false;
      overlayEl.style.display = 'none';
    }
  }

  var PLUGIN_ID = 'my-plugin';
  var STATE_URL = 'http://127.0.0.1:17890/plugin-state';
  var POLL_MS = 4000;
  var pollTimer = null;
  var timers = [];
  var mounted = false;
  var epoch = 0;
  var reqSeq = 0;

  function isPluginEnabled() {
    if (typeof fetch !== 'function') { return Promise.resolve(false); }
    return fetch(STATE_URL, { method: 'GET', credentials: 'omit' })
      .then(function (res) { return res.ok ? res.json() : { enabled: false }; })
      .then(function (data) { return Boolean(data && data.enabled === true); })
      .catch(function () { return false; });
  }

  function teardown() {
    epoch += 1;
    enabledNow = false;
    if (isOpen) { closeOverlay(); }
    var node = document.getElementById(OVERLAY_ID);
    if (node && node.parentNode) { node.remove(); }
    overlayEl = null;
    iframeEl = null;
    if (pollTimer) { clearInterval(pollTimer); pollTimer = null; }
    while (timers.length) { clearInterval(timers.pop()); }
    window.removeEventListener('keydown', onKeydown);
    window.removeEventListener('resize', onResize);
    window.removeEventListener('focus', onForeground);
    document.removeEventListener('visibilitychange', onForeground);
    mounted = false;
    window.__kpiFullPageMounted = false;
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
        enabledNow = true;
        mounted = true;
        window.__kpiFullPageMounted = true;
      }
    });
  }

  function startPolling() {
    if (pollTimer) { return; }
    pollTimer = setInterval(function () {
      if (!document.hidden) { reconcile(); }
    }, POLL_MS);
    window.addEventListener('focus', onForeground);
    document.addEventListener('visibilitychange', onForeground);
  }

  function onForeground() {
    if (!document.hidden) { reconcile(); }
  }

  window.__kpiFullPageToggle = function () {
    if (isOpen) { closeOverlay(); } else { openOverlay(); }
  };
  window.__kpiFullPageOpen = openOverlay;
  window.__kpiFullPageClose = closeOverlay;
  window.__kpiFullPageTeardown = teardown;

  reconcile();
  startPolling();
})();
