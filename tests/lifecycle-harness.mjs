// 零外部依赖的 loader 生命周期运行时测试：模拟 DOM + 可控 fetch Promise + 手动定时器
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
    rest = part.slice(tagMatch[0].length);
  }
  const classes = [...rest.matchAll(/\.([\w-]+)/g)].map((m) => m[1]);
  for (const c of classes) {
    if (!el._classes.has(c)) return false;
  }
  return true;
}

function matchesSelector(el, selector) {
  // 支持后代选择器与逗号分隔（取第一段/逐段匹配）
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
      toggle(c) {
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

  querySelector(sel) {
    return queryAll(this, sel, false)[0] || null;
  }

  querySelectorAll(sel) {
    return queryAll(this, sel, true);
  }

  getBoundingClientRect() { return { width: 240, right: 240, left: 0, top: 0, bottom: 800 }; }
}

function walk(root, out) {
  out.push(root);
  for (const c of root.children) walk(c, out);
  return out;
}

function queryAll(root, sel, includeRoot) {
  const all = walk(root, []);
  return all.filter((el, idx) => (includeRoot || idx > 0 || root.tagName === undefined ? true : idx === 0 && includeRoot) && matchesSelector(el, sel));
}

function createWorld() {
  const docListeners = {};
  const doc = {
    nodeType: 9,
    tagName: undefined,
    children: [],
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
    }
  };
  doc.head = new El('head', doc);
  doc.body = new El('body', doc);
  doc.children.push(doc.head, doc.body);
  doc.head.parentNode = doc;
  doc.body.parentNode = doc;

  // 宿主锚点搭建
  const aside = new El('aside', doc);
  aside.className = 'side';
  const col = new El('div', doc);
  col.className = 'col';
  const searchBtn = new El('button', doc);
  searchBtn.className = 'search';
  const footer = new El('div', doc);
  footer.className = 'side-footer';
  col.appendChild(searchBtn);
  col.appendChild(footer);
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

  return { doc, aside, docListeners };
}

let intervalId = 1;
let timeoutId = 1;
const intervals = new Map();
const timeouts = new Map();
let enabled = true;
const deferredQueue = [];
let deferredSeq = 0;
let useDeferred = false;

function tick() {
  return new Promise((resolve) => setImmediate(resolve));
}
async function flush() {
  for (let i = 0; i < 5; i++) await tick();
}

const { doc, aside, docListeners } = createWorld();
const winListeners = {};
const win = {
  setInterval(fn) { const id = intervalId++; intervals.set(id, fn); return id; },
  clearInterval(id) { intervals.delete(id); },
  setTimeout(fn) { const id = timeoutId++; timeouts.set(id, fn); return id; },
  clearTimeout(id) { timeouts.delete(id); },
  addEventListener(type, fn) { (winListeners[type] = winListeners[type] || []).push(fn); },
  removeEventListener(type, fn) {
    if (winListeners[type]) winListeners[type] = winListeners[type].filter((f) => f !== fn);
  },
  dispatchEvent(ev) {
    (winListeners[ev.type] || []).slice().forEach((fn) => fn(ev));
    return true;
  },
  CustomEvent: class { constructor(type, init) { this.type = type; this.detail = init && init.detail; } },
  document: doc,
  fetch() {
    if (useDeferred) {
      return new Promise((resolve) => deferredQueue.push({ seq: ++deferredSeq, resolve }));
    }
    return Promise.resolve({ ok: true, json: () => Promise.resolve({ enabled }) });
  },
  open() { return null; },
  console,
  Promise,
  Boolean,
  Math,
  Date,
  setInterval: null,
  clearInterval: null,
  setTimeout: null,
  clearTimeout: null,
};
win.window = win;
win.setInterval = win.setInterval || global.setInterval;
// 用 win 自己的定时器绑定
win.setInterval = (fn) => { const id = intervalId++; intervals.set(id, fn); return id; };
win.clearInterval = (id) => intervals.delete(id);
win.setTimeout = (fn) => { const id = timeoutId++; timeouts.set(id, fn); return id; };
win.clearTimeout = (id) => timeouts.delete(id);

const sandbox = Object.assign({}, win);
sandbox.window = win;
sandbox.document = doc;
sandbox.fetch = win.fetch;
sandbox.CustomEvent = win.CustomEvent;
sandbox.addEventListener = win.addEventListener.bind(win);
sandbox.removeEventListener = win.removeEventListener.bind(win);
sandbox.dispatchEvent = win.dispatchEvent.bind(win);
sandbox.setInterval = win.setInterval;
sandbox.clearInterval = win.clearInterval;
sandbox.setTimeout = win.setTimeout;
sandbox.clearTimeout = win.clearTimeout;
sandbox.open = win.open;

const failures = [];
function assert(cond, msg) { if (!cond) failures.push(msg); }

function runIntervals() {
  [...intervals.values()].forEach((fn) => fn());
}
function runTimeouts() {
  const list = [...timeouts.entries()];
  timeouts.clear();
  list.forEach(([, fn]) => fn());
}
function resolveDeferredSeq(seq, val) {
  const idx = deferredQueue.findIndex((item) => item.seq === seq);
  if (idx === -1) throw new Error('deferred seq not found: ' + seq);
  const item = deferredQueue.splice(idx, 1)[0];
  item.resolve({ ok: true, json: () => Promise.resolve({ enabled: val }) });
}

function markerCount() {
  const sels = {
    left: '.kpi-side-entry',
    right: '.kpi-right-list',
    sit: '.kpi-sit-section',
    widget: '.kpi-side-widget',
    page: '#kpi-fullpage-overlay',
  };
  return doc.querySelectorAll(sels[kindName]).length;
}

vm.runInNewContext(code, sandbox, { filename: loaderPath });

// 1) 初始开启：应完成首次挂载（或 full-page 进入可用状态）
await flush();
const initialCount = markerCount();
assert(initialCount >= 1 || (kindName === 'page' && win.__kpiFullPageMounted === true), `${kindName}: 初始开启后未挂载`);

// 2) 禁用后定时轮询：入口 DOM 移除 / 标记复位
enabled = false;
runIntervals();
await flush();
assert(markerCount() === 0, `${kindName}: 禁用后入口 DOM 未清除 (count=${markerCount()})`);

// 3) 多轮开关：不重复叠加 DOM，window 监听不无限增长
let baseWinListenerTotal = Object.values(winListeners).reduce((a, b) => a + b.length, 0);
let maxWinListenerTotal = baseWinListenerTotal;
for (let i = 0; i < 3; i++) {
  enabled = true;
  runIntervals();
  await flush();
  assert(markerCount() >= 1 || (kindName === 'page' && win.__kpiFullPageMounted === true), `${kindName}: 第 ${i} 次重新开启未恢复`);
  enabled = false;
  runIntervals();
  await flush();
  assert(markerCount() === 0, `${kindName}: 第 ${i} 次关闭未清除`);
  const curWin = Object.values(winListeners).reduce((a, b) => a + b.length, 0);
  if (curWin > maxWinListenerTotal) maxWinListenerTotal = curWin;
}
assert(maxWinListenerTotal <= baseWinListenerTotal + 2, `${kindName}: 多轮启停 window 监听增长失控 (${baseWinListenerTotal} -> ${maxWinListenerTotal})`);

// 4) 请求顺序乱序竞态（显式按 seq 索引乱序解析，而非 FIFO）：
// 4a) 旧 D1、新 D2 都 pending → 新 D2(false) 先返回 → 旧 D1(true) 后返回：最终必须保持未挂载
enabled = false;
runIntervals();
await flush();
useDeferred = true;
enabled = true;
const beforeD1 = deferredQueue.length ? deferredQueue[deferredQueue.length - 1].seq : deferredSeq;
runIntervals(); // D1
const seqD1 = deferredQueue[deferredQueue.length - 1].seq;
runIntervals(); // D2（更新）
const seqD2 = deferredQueue[deferredQueue.length - 1].seq;
if (seqD2 === seqD1) throw new Error('未产生两个并发 deferred 请求');
resolveDeferredSeq(seqD2, false); // 新 false 先回
await flush();
resolveDeferredSeq(seqD1, true);  // 旧 true 迟到
await flush();
assert(markerCount() === 0 && !(kindName === 'page' && win.__kpiFullPageMounted), `${kindName}: 新 false 先到后，旧 true 迟到错误挂载了入口`);

// 4b) 反向：旧 D3、新 D4 pending → 新 D4(true) 先返回挂载 → 旧 D3(false) 后返回不得把新挂载卸掉
enabled = false;
runIntervals();
await flush();
const seqD3_next = (deferredQueue.length ? deferredQueue[deferredQueue.length - 1].seq : deferredSeq);
void seqD3_next;
runIntervals(); // D3（较旧）
const seqD3 = deferredQueue[deferredQueue.length - 1].seq;
runIntervals(); // D4（较新）
const seqD4 = deferredQueue[deferredQueue.length - 1].seq;
resolveDeferredSeq(seqD4, true);  // 新 true 先回
await flush();
const mountedAfterNewTrue = markerCount() >= 1 || (kindName === 'page' && win.__kpiFullPageMounted === true);
assert(mountedAfterNewTrue, `${kindName}: 新 true 先返回后未正常挂载`);
resolveDeferredSeq(seqD3, false); // 旧 false 后到
await flush();
const stillMountedAfterOldFalse = markerCount() >= 1 || (kindName === 'page' && win.__kpiFullPageMounted === true);
assert(stillMountedAfterOldFalse, `${kindName}: 旧 false 迟到把新 true 刚挂载的入口错误卸掉了`);
useDeferred = false;
enabled = false;
runIntervals();
await flush();

// 5) 类别特定测试
if (kindName === 'left') {
  aside.remove();
  enabled = true;
  runIntervals();
  await flush();
  enabled = false;
  runIntervals();
  await flush();
  doc.body.appendChild(aside);
  runTimeouts();
  await flush();
  assert(markerCount() === 0, `${kindName}: 禁用后遗留的重试 setTimeout 把按钮挂出来了`);
} else if (kindName === 'page') {
  const keydownCount = () => (winListeners['keydown'] || []).length;
  const resizeCount = () => (winListeners['resize'] || []).length;
  const styleCount = () => walk(doc.head, []).filter((el) => el.tagName === 'style' && el.id === 'kpi-fullpage-style').length;

  // 禁用时单独测 Open 与 Toggle（互不连调以免一开一关互相掩盖）
  enabled = false;
  runIntervals();
  await flush();
  win.__kpiFullPageOpen();
  await flush();
  let ov = doc.getElementById('kpi-fullpage-overlay');
  assert(!ov || ov.style.display !== 'flex', 'page: 禁用状态单独调用 Open 后 overlay 仍可见');
  win.__kpiFullPageToggle();
  await flush();
  ov = doc.getElementById('kpi-fullpage-overlay');
  assert(!ov || ov.style.display !== 'flex', 'page: 禁用状态单独调用 Toggle 后 overlay 仍可见');

  // 启用态真实 Open → 确认可见 → 禁用 teardown → 再启用 Open 的多轮循环：监听与 style 不增长
  enabled = true;
  runIntervals();
  await flush();
  win.__kpiFullPageOpen();
  await flush();
  const baseKd = keydownCount();
  const baseRs = resizeCount();
  assert(baseKd >= 1 && baseRs >= 1, 'page: 启用并 Open 后应注册 keydown/resize 监听（确认测试确实覆盖监听路径）');
  win.__kpiFullPageClose();
  enabled = false;
  runIntervals();
  await flush();

  for (let cycle = 0; cycle < 3; cycle++) {
    enabled = true;
    runIntervals();
    await flush();
    const opened = win.__kpiFullPageOpen();
    void opened;
    await flush();
    const curOv = doc.getElementById('kpi-fullpage-overlay');
    assert(curOv && curOv.style.display === 'flex', `page: 第 ${cycle} 轮启用 Open 后 overlay 未显示`);
    enabled = false;
    runIntervals();
    await flush();
    assert(keydownCount() === 0 || keydownCount() <= baseKd - 1, `page: 第 ${cycle} 轮禁用后 keydown 监听未解绑 (${keydownCount()} vs base ${baseKd})`);
    assert(resizeCount() === 0 || resizeCount() <= baseRs - 1, `page: 第 ${cycle} 轮禁用后 resize 监听未解绑 (${resizeCount()} vs base ${baseRs})`);
    assert(styleCount() <= 1, `page: 多轮重建后样式标签重复插入 (${styleCount()})`);
  }
}

if (failures.length) {
  console.error('RUNTIME_FAIL:\n' + failures.join('\n'));
  process.exit(1);
}
console.log('RUNTIME_OK ' + kindName);
