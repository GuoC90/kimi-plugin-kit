/* @kpk-ui kind=full-page */
(function () {
  'use strict';
  if (window.__kpiFullPageBoot) { return; }
  window.__kpiFullPageBoot = true;

  var PAGE_URL = 'http://127.0.0.1:17890/';
  var OVERLAY_ID = 'kpi-fullpage-overlay';
  var STYLE_ID = 'kpi-fullpage-style';
  var PLUGIN_ID = 'my-plugin';
  var STATE_URL = 'http://127.0.0.1:17890/plugin-state';
  var POLL_MS = 4000;
  var STATE_TIMEOUT_MS = 1500;
  var iframeEl = null;
  var overlayEl = null;
  var isOpen = false;
  var enabledNow = false;
  var pollTimer = null;
  var mounted = false;
  var epoch = 0;
  var reqSeq = 0;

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
.kpi-overlay-body {
  flex: 1;
  min-height: 0;
  width: 100%;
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

  function emitState(open) {
    window.dispatchEvent(new CustomEvent('kpi-fullpage:state', { detail: { open: Boolean(open), plugin: PLUGIN_ID } }));
  }

  function ensureOverlay() {
    var existing = document.getElementById(OVERLAY_ID);
    if (existing) {
      overlayEl = existing;
      iframeEl = existing.querySelector('iframe');
      return overlayEl;
    }
    if (!document.getElementById(STYLE_ID)) {
      var st = document.createElement('style');
      st.id = STYLE_ID;
      st.textContent = CSS;
      document.head.appendChild(st);
    }

    var host = document.createElement('div');
    host.innerHTML =
      '<div class="kpi-overlay" id="kpi-fullpage-overlay" role="region" aria-label="插件整页面板">' +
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

  function showOverlayInternal() {
    ensureOverlay();
    syncLeftOffset();
    isOpen = true;
    overlayEl.style.display = 'flex';
    emitState(true);
  }

  function openOverlay() {
    if (!enabledNow) {
      emitState(false);
      return false;
    }
    showOverlayInternal();
    return true;
  }

  function closeOverlay() {
    isOpen = false;
    if (overlayEl) {
      overlayEl.style.display = 'none';
    }
    emitState(false);
  }

  function onEntryToggle(ev) {
    var d = ev && ev.detail;
    if (!d || d.plugin !== PLUGIN_ID) { return; }
    if (d.open) { openOverlay(); } else { closeOverlay(); }
  }

  function clearAllTimers() {
    if (pollTimer) { clearInterval(pollTimer); pollTimer = null; }
  }

  function teardown() {
    epoch += 1;
    enabledNow = false;
    closeOverlay();
    var node = document.getElementById(OVERLAY_ID);
    if (node) { node.remove(); }
    var st = document.getElementById(STYLE_ID);
    if (st) { st.remove(); }
    overlayEl = null;
    iframeEl = null;
    clearAllTimers();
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
        startPolling();
      }
    });
  }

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
    if (!document.hidden) { reconcile(); }
  }

  window.__kpiFullPageToggle = function () {
    if (isOpen) { closeOverlay(); } else { openOverlay(); }
  };
  window.__kpiFullPageOpen = openOverlay;
  window.__kpiFullPageClose = closeOverlay;
  window.__kpiFullPageTeardown = teardown;

  window.addEventListener('kpi-left-entry:toggle', onEntryToggle);
  reconcile();
  startPolling();
})();
