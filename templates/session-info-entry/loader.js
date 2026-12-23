/* @kpk-ui kind=session-info-entry */
(function () {
  'use strict';
  if (window.__kpiSitEntryBoot) { return; }
  window.__kpiSitEntryBoot = true;

  var PLUGIN_ID = 'my-plugin';
  var STATE_URL = 'http://127.0.0.1:17890/plugin-state';
  var POLL_MS = 4000;
  var SECTION_ID = 'kpi-sit-entry-section';
  var STYLE_ID = 'kpi-sit-entry-style';

  var mounted = false;
  var pollTimer = null;
  var timers = [];
  var epoch = 0;
  var reqSeq = 0;

  var CSS = `
.kpi-sit-section {
  position: relative;
  display: grid;
  gap: 0;
  padding: var(--space-3) var(--space-4) var(--space-4);
}
.kpi-sit-section + .kpi-sit-section:before {
  content: "";
  position: absolute;
  top: 0;
  right: var(--space-4);
  left: var(--space-4);
  height: var(--p-hairline);
  background: var(--color-line);
}
.kpi-sit-label {
  min-height: 32px;
  display: flex;
  align-items: center;
  gap: var(--space-2);
  color: var(--color-text);
  font-family: var(--font-ui);
  font-size: var(--text-xs);
  font-weight: var(--weight-regular);
}
.kpi-sit-link {
  width: calc(100% + var(--space-4));
  min-width: 0;
  min-height: 28px;
  display: flex;
  align-items: center;
  gap: var(--space-2);
  margin: var(--space-05) calc(-1 * var(--space-2));
  padding: 0 var(--space-2);
  border: 0;
  border-radius: var(--radius-md);
  background: transparent;
  color: var(--color-text-muted);
  text-align: left;
  font-family: var(--font-ui);
  font-size: var(--text-xs);
  cursor: pointer;
}
.kpi-sit-link > svg {
  flex: none;
  color: var(--color-text-faint);
}
.kpi-sit-text {
  flex: 1;
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.kpi-sit-link:hover:not(:disabled) {
  background: var(--color-hover);
}
.kpi-sit-link:focus-visible {
  outline: none;
  box-shadow: var(--p-focus-ring);
}
.kpi-sit-link:disabled {
  color: var(--color-text-faint);
  cursor: default;
}
.kpi-sit-link:disabled > svg {
  color: var(--color-text-faint);
}
`;

  function isPluginEnabled() {
    if (typeof fetch !== 'function') { return Promise.resolve(false); }
    return fetch(STATE_URL, { method: 'GET', credentials: 'omit' })
      .then(function (res) { return res.ok ? res.json() : { enabled: false }; })
      .then(function (data) { return Boolean(data && data.enabled === true); })
      .catch(function () { return false; });
  }

  function mount(links) {
    if (mounted && document.getElementById(SECTION_ID)) { return true; }
    var info = document.querySelector('aside.session-info');
    if (!info) { return false; }
    if (!document.getElementById(STYLE_ID)) {
      var st = document.createElement('style');
      st.id = STYLE_ID;
      st.textContent = CSS;
      document.head.appendChild(st);
    }
    var section = document.createElement('section');
    section.className = 'kpi-sit-section';
    section.id = SECTION_ID;
    section.innerHTML = '<div class="kpi-sit-label">可打开</div>' +
      '<button type="button" class="kpi-sit-link">' +
      '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">' +
      '<path d="M14 4h6v6M20 4l-9 9"></path><path d="M18 13v6a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V7a1 1 0 0 1 1-1h6"></path></svg>' +
      '<span class="kpi-sit-text"></span>' +
      '</button>';
    section.querySelector('.kpi-sit-text').textContent = (links && links[0] && links[0].label) || '打开工作台页面';
    section.querySelector('.kpi-sit-link').addEventListener('click', function () {
      window.dispatchEvent(new CustomEvent('kpi-sit:open', { detail: { plugin: PLUGIN_ID } }));
    });
    info.appendChild(section);
    mounted = true;
    window.__kpiSitMounted = true;
    return true;
  }

  function teardown() {
    epoch += 1;
    var domNode = document.getElementById(SECTION_ID);
    if (domNode && domNode.parentNode) { domNode.remove(); }
    if (pollTimer) { clearInterval(pollTimer); pollTimer = null; }
    while (timers.length) { clearInterval(timers.pop()); }
    if (typeof mountRetryTimer !== 'undefined' && mountRetryTimer) { clearTimeout(mountRetryTimer); mountRetryTimer = null; }
    window.removeEventListener('focus', onForeground);
    document.removeEventListener('visibilitychange', onForeground);
    mounted = false;
    window.__kpiSitMounted = false;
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
        mount();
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
  window.__kpiSitTeardown = teardown;
})();
