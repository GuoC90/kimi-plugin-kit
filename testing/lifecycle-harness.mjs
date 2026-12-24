// 随包分发的零依赖 loader 生命周期与挂载位置运行时测试（模拟 DOM + 可控 Promise/定时器 + AbortController）
import fs from 'node:fs';
import vm from 'node:vm';

const loaderPath = process.argv[2];
const kindName = process.argv[3];
const code = fs.readFileSync(loaderPath, 'utf8');

function matchesCompound(el, part) {
  if (!el || el.nodeType !== 1) return false;
  let rest = part;
  if (part.startsWith('#')) {
    return el.id === part.slice(1);
  }
  const tagMatch = part.match(/^[a-zA-Z][\w-]*/);
  if (tagMatch) {
    if (el.tagName !== tagMatch[0].toLowerCase()) return false;
    rest = rest.slice(tagMatch[0].length);
  }
  const classes = [...rest.matchAll(/\.([\w-]+)/g)].map((m) => m[1]);
  for (const c of classes) {
    if (!el._classes.has(c)) return false;
  }
  return true;
}

function matchesSelector(el, selector) {
  for (const single of selector.split(',')) {
    const parts = single.trim().split(/\s+/).filter(Boolean);
    if (!parts.length) continue;
    if (!matchesCompound(el, parts[parts.length - 1])) continue;
    let cur = el.parentNode;
    let ok = true;
    for (let i = parts.length - 2; i >= 0; i--) {
      while (cur && !matchesCompound(cur, parts[i])) cur = cur.parentNode;
      if (!cur) { ok = false; break; }
      cur = cur.parentNode;
    }
    if (ok) return true;
  }
  return false;
}

class El {
  constructor(tag, doc) {
    this.nodeType = 1;
    this.tagName = (tag || 'div').toLowerCase();
    this.ownerDocument = doc;
    this.children = [];
    this.parentNode = null;
    this.attributes = {};
    this._classes = new Set();
    this.style = {};
    this.listeners = {};
    this._innerHTML = '';
    this._text = '';
    this.disabled = false;
    this.id = '';
    const self = this;
    this.classList = {
      add(...cs) { cs.forEach((c) => self._classes.add(c)); },
      remove(...cs) { cs.forEach((c) => self._classes.delete(c)); },
      contains(c) { return self._classes.has(c); },
      toggle(c, force) {
        if (arguments.length >= 2) {
          if (force) { self._classes.add(c); return true; }
          self._classes.delete(c); return false;
        }
        if (self._classes.has(c)) { self._classes.delete(c); return false; }
        self._classes.add(c); return true;
      }
    };
  }

  get className() { return [...this._classes].join(' '); }
  set className(v) { this._classes = new Set(String(v).split(/\s+/).filter(Boolean)); }

  get nextSibling() {
    if (!this.parentNode) return null;
    const i = this.parentNode.children.indexOf(this);
    return i >= 0 && i + 1 < this.parentNode.children.length ? this.parentNode.children[i + 1] : null;
  }

  get previousSibling() {
    if (!this.parentNode) return null;
    const i = this.parentNode.children.indexOf(this);
    return i > 0 ? this.parentNode.children[i - 1] : null;
  }

  get isConnected() {
    let cur = this;
    while (cur) {
      if (cur.nodeType === 9) return true;
      cur = cur.parentNode;
    }
    return false;
  }

  get firstChild() { return this.children[0] || null; }

  get textContent() { return this._text; }
  set textContent(v) {
    this._text = String(v);
    this.children = [];
  }

  get innerHTML() { return this._innerHTML; }
  set innerHTML(html) {
    this._innerHTML = String(html);
    this.children = [];
    this._text = '';
    const stack = [this];
    const tagRe = /<\/?([a-zA-Z][\w-]*)([^>]*)>|([^<]+)/g;
    let m;
    while ((m = tagRe.exec(this._innerHTML))) {
      if (m[3] !== undefined) {
        const t = m[3].trim();
        if (t) stack[stack.length - 1]._text += t;
        continue;
      }
      const full = m[0];
      const tag = m[1].toLowerCase();
      if (full.startsWith('</')) {
        if (stack.length > 1) stack.pop();
        continue;
      }
      const child = new El(tag, this.ownerDocument);
      const attrs = m[2] || '';
      for (const am of attrs.matchAll(/([\w-]+)\s*=\s*"([^"]*)"/g)) {
        child.attributes[am[1]] = am[2];
        if (am[1] === 'id') child.id = am[2];
        if (am[1] === 'class') child.className = am[2];
      }
      stack[stack.length - 1].appendChild(child);
      const selfClosing = full.endsWith('/>') || ['input', 'br', 'meta', 'img', 'link', 'hr'].includes(tag);
      if (!selfClosing) stack.push(child);
    }
  }

  appendChild(c) {
    if (c.parentNode) c.remove();
    c.parentNode = this;
    this.children.push(c);
    return c;
  }

  insertBefore(c, ref) {
    if (!ref) return this.appendChild(c);
    if (c.parentNode) c.remove();
    const i = this.children.indexOf(ref);
    if (i === -1) return this.appendChild(c);
    c.parentNode = this;
    this.children.splice(i, 0, c);
    return c;
  }

  remove() {
    if (this.parentNode) {
      const i = this.parentNode.children.indexOf(this);
      if (i !== -1) this.parentNode.children.splice(i, 1);
      this.parentNode = null;
    }
  }

  setAttribute(k, v) {
    this.attributes[k] = String(v);
    if (k === 'id') this.id = String(v);
    if (k === 'class') this.className = String(v);
  }

  getAttribute(k) { return this.attributes[k]; }

  addEventListener(type, fn) {
    (this.listeners[type] = this.listeners[type] || []).push(fn);
  }

  removeEventListener(type, fn) {
    if (this.listeners[type]) this.listeners[type] = this.listeners[type].filter((f) => f !== fn);
  }

  dispatchEvent(ev) {
    const fns = (this.listeners[ev.type] || []).slice();
    fns.forEach((fn) => fn(ev));
    return true;
  }

  querySelector(sel) { return queryAll(this, sel, false)[0] || null; }
  querySelectorAll(sel) { return queryAll(this, sel, true); }
  getBoundingClientRect() { return { width: 240, right: 240, left: 0, top: 0, bottom: 800 }; }
}

function walk(root, out) {
  out.push(root);
  for (const c of root.children.slice()) walk(c, out);
  return out;
}

function queryAll(root, sel, includeRoot) {
  const all = walk(root, []);
  return all.filter((el, idx) => (includeRoot || idx > 0 || root.tagName === undefined ? true : idx === 0 && includeRoot) && matchesSelector(el, sel));
}

const failures = [];
function assert(cond, msg) { if (!cond) failures.push(msg); }

function tick() { return new Promise((resolve) => setImmediate(resolve)); }
async function flush() { for (let i = 0; i < 8; i++) await tick(); }

function createRuntime({ omitSearch = false, omitFooter = false } = {}) {
  let intervalId = 1;
  let timeoutId = 1;
  const intervals = new Map();
  const timeouts = new Map();
  const deferredQueue = [];
  const abortEvents = [];
  const state = {
    enabled: true,
    mode: 'normal', // normal | deferred | hang | wrong-plugin
    fetchCalls: 0,
    shortTimeoutsScheduled: 0,
    activeHangRequests: 0,
  };

  const docListeners = {};
  const doc = {
    nodeType: 9,
    tagName: undefined,
    children: [],
    hidden: false,
    listeners: docListeners,
    head: null,
    body: null,
    createElement(tag) { return new El(tag, doc); },
    getElementById(id) { return walk(doc, []).find((e) => e.id === id) || null; },
    querySelector(sel) { return queryAll(doc, sel, true)[0] || null; },
    querySelectorAll(sel) { return queryAll(doc, sel, true); },
    addEventListener(type, fn) { (docListeners[type] = docListeners[type] || []).push(fn); },
    removeEventListener(type, fn) {
      if (docListeners[type]) docListeners[type] = docListeners[type].filter((f) => f !== fn);
    },
  };
  doc.head = new El('head', doc);
  doc.body = new El('body', doc);
  doc.children.push(doc.head, doc.body);
  doc.head.parentNode = doc;
  doc.body.parentNode = doc;

  const aside = new El('aside', doc);
  aside.className = 'side';
  const col = new El('div', doc);
  col.className = 'col';
  const ch = new El('div', doc);
  ch.className = 'ch';
  const actionsDiv = new El('div', doc);
  actionsDiv.className = 'sidebar-actions';
  const newChatBtn = new El('button', doc);
  newChatBtn.className = 'btn-new-chat';
  newChatBtn.setAttribute('type', 'button');
  const searchBtn = new El('button', doc);
  searchBtn.className = 'search';
  searchBtn.setAttribute('type', 'button');
  actionsDiv.appendChild(newChatBtn);
  if (!omitSearch) actionsDiv.appendChild(searchBtn);
  const sessionPanel = new El('div', doc);
  sessionPanel.className = 'session-panel';
  const footer = new El('div', doc);
  footer.className = 'side-footer';
  col.appendChild(ch);
  col.appendChild(actionsDiv);
  col.appendChild(sessionPanel);
  if (!omitFooter) col.appendChild(footer);
  aside.appendChild(col);
  doc.body.appendChild(aside);

  const gp = new El('div', doc);
  gp.className = 'global-preview';
  const ptBody = new El('div', doc);
  ptBody.className = 'pt-body';
  gp.appendChild(ptBody);
  doc.body.appendChild(gp);

  const sessionInfo = new El('aside', doc);
  sessionInfo.className = 'session-info';
  doc.body.appendChild(sessionInfo);

  const winListeners = {};
  const win = {
    document: doc,
    addEventListener(type, fn) { (winListeners[type] = winListeners[type] || []).push(fn); },
    removeEventListener(type, fn) {
      if (winListeners[type]) winListeners[type] = winListeners[type].filter((f) => f !== fn);
    },
    dispatchEvent(ev) {
      (winListeners[ev.type] || []).slice().forEach((fn) => fn(ev));
      return true;
    },
    CustomEvent: class { constructor(type, init) { this.type = type; this.detail = init && init.detail; } },
    open() { return null; },
  };

  function mockFetch(url, opts) {
    state.fetchCalls += 1;
    const signal = opts && opts.signal;
    if (state.mode === 'hang') {
      state.activeHangRequests += 1;
      let settled = false;
      return new Promise((resolve, reject) => {
        if (signal) {
          signal.addEventListener('abort', () => {
            if (!settled) {
              settled = true;
              state.activeHangRequests -= 1;
              abortEvents.push(signal);
              reject(new Error('AbortError'));
            }
          });
        }
      });
    }
    if (state.mode === 'deferred') {
      return new Promise((resolve) => {
        deferredQueue.push({ resolve });
      });
    }
    if (state.mode === 'wrong-plugin') {
      return Promise.resolve({ ok: true, json: () => Promise.resolve({ plugin: 'some-other-plugin', enabled: true }) });
    }
    return Promise.resolve({ ok: true, json: () => Promise.resolve({ enabled: state.enabled }) });
  }

  const setTimeoutFn = (fn, ms) => {
    const id = timeoutId++;
    if (typeof ms === 'number' && ms >= 100 && ms <= 1000) state.shortTimeoutsScheduled += 1;
    timeouts.set(id, { fn, ms });
    return id;
  };
  const clearTimeoutFn = (id) => { timeouts.delete(id); };
  const setIntervalFn = (fn, ms) => {
    const id = intervalId++;
    intervals.set(id, { fn, ms });
    return id;
  };
  const clearIntervalFn = (id) => { intervals.delete(id); };

  const sandbox = {
    console,
    document: doc,
    window: win,
    navigator: { platform: 'MacIntel' },
    location: { origin: 'app://renderer' },
    CustomEvent: win.CustomEvent,
    AbortController,
    URL,
    Promise,
    Boolean,
    Math,
    Date,
    setTimeout: setTimeoutFn,
    clearTimeout: clearTimeoutFn,
    setInterval: setIntervalFn,
    clearInterval: clearIntervalFn,
    fetch: mockFetch,
    open: win.open.bind(win),
    addEventListener: win.addEventListener.bind(win),
    removeEventListener: win.removeEventListener.bind(win),
    dispatchEvent: win.dispatchEvent.bind(win),
  };
  win.setTimeout = setTimeoutFn;
  win.clearTimeout = clearTimeoutFn;
  win.setInterval = setIntervalFn;
  win.clearInterval = clearIntervalFn;
  win.fetch = mockFetch;

  return {
    doc, aside, col, actionsDiv, newChatBtn, searchBtn, footer, sessionPanel,
    gp, ptBody, sessionInfo,
    win, winListeners, docListeners, intervals, timeouts, deferredQueue, abortEvents, state,
    run(codeText, filename) { vm.runInNewContext(codeText, sandbox, { filename }); },
    runIntervals() { [...intervals.values()].forEach((rec) => rec.fn()); },
    runTimeoutsWhere(pred) {
      const list = [...timeouts.entries()].filter(([, rec]) => pred(rec.ms));
      list.forEach(([id]) => timeouts.delete(id));
      list.forEach(([, rec]) => rec.fn());
    },
    runAllTimeoutsOnce() {
      const list = [...timeouts.entries()];
      list.forEach(([id]) => timeouts.delete(id));
      list.forEach(([, rec]) => rec.fn());
      return list.length;
    },
    markerCount() {
      const sels = {
        left: '.kpi-side-entry',
        right: '.kpi-right-list',
        sit: '.kpi-sit-section',
        widget: '.kpi-side-widget',
        page: '#kpi-fullpage-overlay',
      };
      return doc.querySelectorAll(sels[kindName]).length;
    },
    isMounted() {
      return this.markerCount() >= 1 || (kindName === 'page' && win.__kpiFullPageMounted === true);
    },
    listenerTotal() {
      return Object.values(winListeners).reduce((a, b) => a + b.length, 0);
    },
  };
}

async function runCoreLifecycle() {
  const rt = createRuntime();
  rt.run(code, loaderPath);
  await flush();
  assert(rt.isMounted(), `${kindName}: 初始开启后未挂载`);

  if (kindName === 'left') {
    const btn = rt.doc.querySelector('.kpi-side-entry');
    assert(Boolean(btn), 'left: 初始入口按钮未找到');
    if (btn) {
      assert(btn.tagName === 'button', 'left: 入口应为 button 本体（不应被外层 div 包裹丢失锚点）');
      assert(btn.parentNode === rt.actionsDiv, 'left: 入口应插入真实 .sidebar-actions 容器内（而非 col 底部或 side-footer 旁）');
      assert(rt.searchBtn.nextSibling === btn, 'left: 入口应紧跟在 button.search 正后方');
    }
    const st = rt.doc.head.children.find((e) => e.tagName === 'style');
    const compact = st ? st.textContent.replace(/\s+/g, '') : '';
    assert(compact.includes('grid-column:1/-1'), 'left: 按钮样式须包含 grid-column: 1 / -1 以在 .sidebar-actions 网格中跨满整行');

    rt.state.enabled = false;
    rt.doc.hidden = true;
    rt.runIntervals();
    await flush();
    assert(rt.isMounted(), 'left: document.hidden=true 时不应执行轮询卸载');
    rt.doc.hidden = false;
    rt.runIntervals();
    await flush();
    assert(!rt.isMounted(), 'left: 回到前台轮询后应按官方 enabled=false 卸载');
    rt.state.enabled = true;
    rt.runIntervals();
    await flush();

    // teardown 不伤害原生父容器和兄弟按钮
    rt.state.enabled = false;
    rt.runIntervals();
    await flush();
    assert(!rt.isMounted(), 'left: 再次禁用后入口应移除');
    assert(rt.newChatBtn.parentNode === rt.actionsDiv, 'left: teardown 不得移除原生 .btn-new-chat');
    assert(rt.searchBtn.parentNode === rt.actionsDiv, 'left: teardown 不得移除原生 button.search');
    assert(rt.actionsDiv.parentNode === rt.col, 'left: teardown 不得移除 .sidebar-actions 父容器');
    assert(rt.footer.parentNode === rt.col, 'left: teardown 不得移除 .side-footer');
  }

  rt.state.enabled = false;
  rt.runIntervals();
  await flush();
  assert(!rt.isMounted(), `${kindName}: 禁用后入口未清除`);

  const baseListeners = rt.listenerTotal();
  let maxListeners = baseListeners;
  for (let i = 0; i < 3; i++) {
    rt.state.enabled = true;
    rt.runIntervals();
    await flush();
    assert(rt.isMounted(), `${kindName}: 第 ${i} 次重新开启未恢复`);
    rt.state.enabled = false;
    rt.runIntervals();
    await flush();
    assert(!rt.isMounted(), `${kindName}: 第 ${i} 次关闭未清除`);
    maxListeners = Math.max(maxListeners, rt.listenerTotal());
  }
  assert(maxListeners <= baseListeners + 2, `${kindName}: 多轮启停 window 监听增长失控 (${baseListeners} -> ${maxListeners})`);

  // 乱序 Promise 竞态：通过 focus 触发并发 reconcile，不依赖 setInterval 重叠
  rt.state.enabled = false;
  rt.runIntervals();
  await flush();
  rt.state.mode = 'deferred';
  rt.state.enabled = true;
  const dBase = rt.deferredQueue.length;
  rt.win.dispatchEvent({ type: 'focus' });
  rt.win.dispatchEvent({ type: 'focus' });
  assert(rt.deferredQueue.length >= dBase + 2, `${kindName}: focus 补查未产生两个并发 deferred 查询`);
  const d1 = rt.deferredQueue[dBase];
  const d2 = rt.deferredQueue[dBase + 1];
  d2.resolve({ ok: true, json: () => Promise.resolve({ enabled: false }) });
  await flush();
  d1.resolve({ ok: true, json: () => Promise.resolve({ enabled: true }) });
  await flush();
  assert(!rt.isMounted(), `${kindName}: 新 false 先到后旧 true 迟到错误挂载了入口`);

  rt.win.dispatchEvent({ type: 'focus' });
  rt.win.dispatchEvent({ type: 'focus' });
  const d3 = rt.deferredQueue[rt.deferredQueue.length - 2];
  const d4 = rt.deferredQueue[rt.deferredQueue.length - 1];
  d4.resolve({ ok: true, json: () => Promise.resolve({ enabled: true }) });
  await flush();
  assert(rt.isMounted(), `${kindName}: 新 true 先返回后未正常挂载`);
  d3.resolve({ ok: true, json: () => Promise.resolve({ enabled: false }) });
  await flush();
  assert(rt.isMounted(), `${kindName}: 旧 false 迟到把新挂载卸掉了`);
  rt.state.mode = 'normal';

  // 接口返回其他插件 id 的 enabled:true 不得当作本插件启用
  rt.state.enabled = false;
  rt.runIntervals();
  await flush();
  rt.state.mode = 'wrong-plugin';
  rt.win.dispatchEvent({ type: 'focus' });
  await flush();
  assert(!rt.isMounted(), `${kindName}: 状态接口返回其他 plugin id 时不得挂载`);
  rt.state.mode = 'normal';

  // 挂起 fetch 超时保护：1.5s 级超时定时器触发后应中止/结束挂起查询，后续启停仍可正常工作
  const abortsBefore = rt.abortEvents.length;
  rt.state.mode = 'hang';
  rt.win.dispatchEvent({ type: 'focus' });
  await flush();
  rt.runTimeoutsWhere((ms) => typeof ms === 'number' && ms >= 1000 && ms <= 2000);
  await flush();
  assert(rt.abortEvents.length > abortsBefore, `${kindName}: 挂起 fetch 应在超时预算内通过 AbortController 中止`);
  assert(rt.state.activeHangRequests === 0, `${kindName}: 超时后仍有未结清的挂起 fetch 请求（${rt.state.activeHangRequests}）`);
  assert([...rt.timeouts.values()].filter((r) => r.ms === 1500).length === 0, `${kindName}: 超时路径后仍残留 1500ms 定时器句柄`);
  rt.state.mode = 'normal';
  rt.state.enabled = true;
  rt.win.dispatchEvent({ type: 'focus' });
  await flush();
  assert(rt.isMounted(), `${kindName}: 挂起查询超时后再次启用应正常恢复挂载`);
  assert([...rt.timeouts.values()].filter((r) => r.ms === 1500).length === 0, `${kindName}: 正常完成路径后仍残留 1500ms 超时定时器`);

  rt.state.enabled = false;
  rt.runIntervals();
  await flush();

  if (kindName === 'left') {
    rt.aside.remove();
    rt.state.enabled = true;
    rt.runIntervals();
    await flush();
    rt.state.enabled = false;
    rt.runIntervals();
    await flush();
    rt.doc.body.appendChild(rt.aside);
    rt.runAllTimeoutsOnce();
    await flush();
    assert(rt.markerCount() === 0, 'left: 禁用后遗留重试 setTimeout 把按钮挂出来了');
  } else if (kindName === 'page') {
    const keydownCount = () => (rt.winListeners['keydown'] || []).length;
    const resizeCount = () => (rt.winListeners['resize'] || []).length;
    const styleCount = () => walk(rt.doc.head, []).filter((el) => el.tagName === 'style' && el.id === 'kpi-fullpage-style').length;

    rt.state.enabled = false;
    rt.runIntervals();
    await flush();
    rt.win.__kpiFullPageOpen();
    await flush();
    let ov = rt.doc.getElementById('kpi-fullpage-overlay');
    assert(!ov || ov.style.display !== 'flex', 'page: 禁用状态单独调用 Open 后 overlay 仍可见');
    rt.win.__kpiFullPageToggle();
    await flush();
    ov = rt.doc.getElementById('kpi-fullpage-overlay');
    assert(!ov || ov.style.display !== 'flex', 'page: 禁用状态单独调用 Toggle 后 overlay 仍可见');

    rt.state.enabled = true;
    rt.runIntervals();
    await flush();
    rt.win.__kpiFullPageOpen();
    await flush();
    const baseKd = keydownCount();
    const baseRs = resizeCount();
    assert(baseKd >= 1 && baseRs >= 1, 'page: 启用并 Open 后应注册 keydown/resize 监听');
    rt.win.__kpiFullPageClose();
    rt.state.enabled = false;
    rt.runIntervals();
    await flush();

    for (let cycle = 0; cycle < 3; cycle++) {
      rt.state.enabled = true;
      rt.runIntervals();
      await flush();
      rt.win.__kpiFullPageOpen();
      await flush();
      const curOv = rt.doc.getElementById('kpi-fullpage-overlay');
      assert(curOv && curOv.style.display === 'flex', `page: 第 ${cycle} 轮启用 Open 后 overlay 未显示`);
      rt.state.enabled = false;
      rt.runIntervals();
      await flush();
      assert(keydownCount() <= baseKd - 1, `page: 第 ${cycle} 轮禁用后 keydown 监听未解绑`);
      assert(resizeCount() <= baseRs - 1, `page: 第 ${cycle} 轮禁用后 resize 监听未解绑`);
      assert(styleCount() <= 1, `page: 多轮重建后样式标签重复插入 (${styleCount()})`);
    }
  }
}

function detachMountAnchor(rt) {
  if (kindName === 'left') {
    rt.actionsDiv.remove();
    rt.footer.remove();
    return () => { rt.col.appendChild(rt.actionsDiv); rt.col.appendChild(rt.footer); };
  }
  if (kindName === 'right') {
    rt.ptBody.remove();
    return () => { rt.gp.appendChild(rt.ptBody); };
  }
  if (kindName === 'sit') {
    rt.sessionInfo.remove();
    return () => { rt.doc.body.appendChild(rt.sessionInfo); };
  }
  if (kindName === 'widget') {
    rt.footer.remove();
    return () => { rt.col.appendChild(rt.footer); };
  }
  return () => {};
}

async function runMountRetryCoverage() {
  if (kindName === 'left') {
    const noSearch = createRuntime({ omitSearch: true });
    noSearch.run(code, loaderPath);
    await flush();
    const btn = noSearch.doc.querySelector('.kpi-side-entry');
    assert(Boolean(btn), 'left(no-search): 无 search 时应回退挂载到 .side-footer 前');
    if (btn) {
      assert(btn.parentNode === noSearch.footer.parentNode && btn.nextSibling === noSearch.footer, 'left(no-search): 应插在 .side-footer 紧前方');
    }
  }

  if (!['left', 'right', 'sit', 'widget'].includes(kindName)) return;

  // 1) 500ms 快速挂载重试 ≤20 次封顶、不堆叠并行句柄
  const rt = createRuntime();
  detachMountAnchor(rt);
  rt.run(code, loaderPath);
  await flush();
  for (let i = 0; i < 40; i++) {
    rt.runTimeoutsWhere((ms) => typeof ms === 'number' && ms >= 100 && ms <= 1000);
    await flush();
  }
  assert(rt.state.shortTimeoutsScheduled > 0, `${kindName}(retry): 缺锚点时应确实触发过重试（否则覆盖为假）`);
  assert(rt.state.shortTimeoutsScheduled <= 20, `${kindName}(retry): 500ms 级挂载重试超过 20 次上限（已调度 ${rt.state.shortTimeoutsScheduled} 次）`);
  assert(rt.timeouts.size <= 1, `${kindName}(retry): 反复挂载失败后堆叠多个并行定时器（剩余 ${rt.timeouts.size}）`);

  // 2) 禁用必须清掉待触发的挂载重试，恢复锚点后也不得因遗留重试挂载
  const rt2 = createRuntime();
  const reattach = detachMountAnchor(rt2);
  rt2.run(code, loaderPath);
  await flush();
  for (let i = 0; i < 2; i++) {
    rt2.runTimeoutsWhere((ms) => typeof ms === 'number' && ms >= 100 && ms <= 1000);
    await flush();
  }
  rt2.state.enabled = false;
  rt2.runIntervals();
  await flush();
  reattach();
  rt2.runAllTimeoutsOnce();
  await flush();
  assert(!rt2.isMounted(), `${kindName}(leftover): 禁用后遗留挂载重试把入口挂出来了`);
}

async function runToggleBridgeCoverage() {
  if (kindName === 'left') {
    const rt = createRuntime();
    rt.run(code, loaderPath);
    await flush();
    const btn = () => rt.doc.querySelector('.kpi-side-entry');
    assert(Boolean(btn()), 'left(toggle): 初始按钮未找到');
    assert(btn() && btn().getAttribute('aria-pressed') !== undefined, 'left(toggle): 初始按钮应有 aria-pressed');

    const seenToggle = [];
    rt.win.addEventListener('kpi-left-entry:toggle', (ev) => {
      if (ev && ev.detail) seenToggle.push(ev.detail);
    });
    btn().dispatchEvent({ type: 'click' });
    assert(seenToggle.length === 1 && seenToggle[0].plugin === 'my-plugin' && seenToggle[0].open === true,
      'left(toggle): 首次点击应派发 plugin=my-plugin, open=true 的 kpi-left-entry:toggle');
    btn().dispatchEvent({ type: 'click' });
    assert(seenToggle.length === 2 && seenToggle[1].open === false,
      'left(toggle): 二次点击应派发 open=false 实现再点退出');

    rt.win.dispatchEvent(new rt.win.CustomEvent('kpi-fullpage:state', { detail: { open: true, plugin: 'my-plugin' } }));
    assert(btn().classList.contains('is-open') && btn().getAttribute('aria-pressed') === 'true',
      'left(toggle): 收到本插件 kpi-fullpage:state open=true 后按钮应进入 .is-open 且 aria-pressed=true');
    rt.win.dispatchEvent(new rt.win.CustomEvent('kpi-fullpage:state', { detail: { open: false, plugin: 'my-plugin' } }));
    assert(!btn().classList.contains('is-open') && btn().getAttribute('aria-pressed') === 'false',
      'left(toggle): 收到本插件 kpi-fullpage:state open=false 后按钮应复位');
    rt.win.dispatchEvent(new rt.win.CustomEvent('kpi-fullpage:state', { detail: { open: true, plugin: 'other-plugin' } }));
    assert(!btn().classList.contains('is-open'), 'left(toggle): 其他插件 state 不得点亮本按钮');

    // 重挂后 state 同步必须作用在新按钮节点而非已卸载的旧闭包按钮
    rt.win.dispatchEvent(new rt.win.CustomEvent('kpi-fullpage:state', { detail: { open: true, plugin: 'my-plugin' } }));
    rt.state.enabled = false;
    rt.runIntervals();
    await flush();
    rt.state.enabled = true;
    rt.runIntervals();
    await flush();
    const freshBtn = btn();
    assert(Boolean(freshBtn), 'left(toggle): 重新启用后按钮未重挂');
    rt.win.dispatchEvent(new rt.win.CustomEvent('kpi-fullpage:state', { detail: { open: false, plugin: 'my-plugin' } }));
    rt.win.dispatchEvent(new rt.win.CustomEvent('kpi-fullpage:state', { detail: { open: true, plugin: 'my-plugin' } }));
    assert(freshBtn.classList.contains('is-open'), 'left(toggle): teardown 重挂后的新按钮应能收到 state 同步');
  } else if (kindName === 'page') {
    const rt = createRuntime();
    const states = [];
    rt.win.addEventListener('kpi-fullpage:state', (ev) => {
      if (ev && ev.detail) states.push(ev.detail);
    });
    rt.run(code, loaderPath);
    await flush();
    rt.win.__kpiFullPageOpen();
    await flush();
    let ov = rt.doc.getElementById('kpi-fullpage-overlay');
    assert(Boolean(ov) && ov.style.display === 'flex', 'page(toggle): Open 后 overlay 应可见');
    assert(ov.querySelector('.kpi-overlay-header') === null, 'page(toggle): overlay 内不得存在顶部栏 .kpi-overlay-header');
    assert(ov.querySelector('.kpi-overlay-btn') === null, 'page(toggle): overlay 内不得存在顶栏按钮 .kpi-overlay-btn');
    const lastState = () => (states.length ? states[states.length - 1] : null);
    assert(lastState() && lastState().open === true && lastState().plugin === 'my-plugin',
      'page(toggle): 正常 Open 后必须回传 kpi-fullpage:state open=true');

    const dispatchToggle = (open, plugin = 'my-plugin') => {
      rt.win.dispatchEvent(new rt.win.CustomEvent('kpi-left-entry:toggle', { detail: { open, plugin } }));
    };
    dispatchToggle(false);
    assert(ov.style.display === 'none', 'page(toggle): kpi-left-entry:toggle open=false 应关闭 overlay');
    assert(lastState() && lastState().open === false, 'page(toggle): toggle 关闭后必须回传 kpi-fullpage:state open=false');
    dispatchToggle(true);
    assert(ov.style.display === 'flex', 'page(toggle): kpi-left-entry:toggle open=true 应打开 overlay');
    assert(lastState() && lastState().open === true, 'page(toggle): toggle 打开后必须回传 kpi-fullpage:state open=true');
    dispatchToggle(true, 'other-plugin');
    dispatchToggle(false, 'other-plugin');
    assert(ov.style.display === 'flex', 'page(toggle): 其他插件 toggle 不得改变本 overlay 开关');

    // Esc 退出
    const kd = (rt.winListeners['keydown'] || [])[0];
    assert(typeof kd === 'function', 'page(toggle): 缺 keydown 监听');
    states.length = 0;
    if (kd) kd({ key: 'Escape', preventDefault() {} });
    assert(ov.style.display === 'none', 'page(toggle): Esc 应关闭 overlay');
    assert(lastState() && lastState().open === false, 'page(toggle): Esc 关闭后必须回传 kpi-fullpage:state open=false');

    // 再次打开后禁用触发 teardown：应关闭并回传 open=false
    dispatchToggle(true);
    states.length = 0;
    rt.state.enabled = false;
    rt.runIntervals();
    await flush();
    assert(states.some((s) => s.plugin === 'my-plugin' && s.open === false),
      'page(toggle): teardown 禁用关闭打开中的 overlay 必须回传 open=false');

    // 禁用态拒绝 toggle 打开并回传 open=false 供入口复位
    states.length = 0;
    dispatchToggle(true);
    ov = rt.doc.getElementById('kpi-fullpage-overlay');
    assert(!ov || ov.style.display !== 'flex', 'page(toggle): 官方开关禁用后 toggle open=true 不得打开 overlay');
    assert(states.some((s) => s.plugin === 'my-plugin' && s.open === false),
      'page(toggle): 禁用态拒绝打开时应回传 kpi-fullpage:state open=false 复位入口');
  }
}

async function runLeftPageIntegration() {
  const peerPath = process.argv[4];
  assert(Boolean(peerPath), 'combo: 需通过 argv[4] 传入 full-page loader 路径');
  const rt = createRuntime();
  rt.run(code, loaderPath);
  rt.run(fs.readFileSync(peerPath, 'utf8'), peerPath);
  await flush();

  const btn = () => rt.doc.querySelector('.kpi-side-entry');
  const ov = () => rt.doc.getElementById('kpi-fullpage-overlay');
  const ovVisible = () => { const el = ov(); return Boolean(el) && el.style.display === 'flex'; };
  assert(Boolean(btn()), 'combo: 初始左栏入口按钮未挂载');
  assert(!ovVisible(), 'combo: 初始 overlay 不应可见');

  btn().dispatchEvent({ type: 'click' });
  await flush();
  assert(ovVisible(), 'combo: 首次点击左栏插件入口后 overlay 应进入（display:flex）');
  assert(btn().classList.contains('is-open') && btn().getAttribute('aria-pressed') === 'true',
    'combo: 进入后左栏入口应高亮且 aria-pressed=true');

  btn().dispatchEvent({ type: 'click' });
  await flush();
  assert(!ovVisible(), 'combo: 再次点击左栏插件入口后 overlay 应退出');
  assert(!btn().classList.contains('is-open') && btn().getAttribute('aria-pressed') === 'false',
    'combo: 再次点击退出后左栏入口高亮与 aria-pressed 应复位');

  // 不经按钮点击的程序化开关也必须通过 state 回传同步左栏按钮状态
  rt.win.__kpiFullPageOpen();
  await flush();
  assert(ovVisible() && btn().classList.contains('is-open') && btn().getAttribute('aria-pressed') === 'true',
    'combo: 程序化 __kpiFullPageOpen 后按钮必须靠 emitState(true) 回传点亮');
  rt.win.__kpiFullPageClose();
  await flush();
  assert(!ovVisible() && !btn().classList.contains('is-open') && btn().getAttribute('aria-pressed') === 'false',
    'combo: 程序化 __kpiFullPageClose 后按钮必须靠 emitState(false) 回传复位');

  btn().dispatchEvent({ type: 'click' });
  await flush();
  assert(ovVisible(), 'combo: 第三次点击进入 overlay 失败');
  const kd = (rt.winListeners['keydown'] || []).slice(-1)[0];
  assert(typeof kd === 'function', 'combo: overlay 未注册 Escape keydown 监听');
  if (kd) kd({ key: 'Escape', preventDefault() {} });
  await flush();
  assert(!ovVisible(), 'combo: Esc 应退出 overlay');
  assert(!btn().classList.contains('is-open') && btn().getAttribute('aria-pressed') === 'false',
    'combo: Esc 退出后左栏入口高亮必须通过 state 回传自动复位');

  btn().dispatchEvent({ type: 'click' });
  await flush();
  assert(ovVisible(), 'combo: 禁用前重新打开 overlay 失败');
  rt.state.enabled = false;
  rt.runIntervals();
  await flush();
  assert(!btn(), 'combo: 官方开关禁用后左栏入口应移除');
  assert(!ovVisible() && ov() === null, 'combo: 官方开关禁用后 overlay 应关闭并销毁');

  rt.state.enabled = true;
  rt.runIntervals();
  await flush();
  assert(Boolean(btn()) && !btn().classList.contains('is-open'), 'combo: 重新启用后左栏入口应以未激活态恢复');
}

if (kindName === 'combo') {
  await runLeftPageIntegration();
} else {
  await runCoreLifecycle();
  await runMountRetryCoverage();
  await runToggleBridgeCoverage();
}

if (failures.length) {
  console.error('RUNTIME_FAIL:\n' + failures.join('\n'));
  process.exit(1);
}
console.log('RUNTIME_OK ' + kindName);
