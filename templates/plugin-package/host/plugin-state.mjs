// 只读官方插件启用状态接口示例：绑定 127.0.0.1，仅返回 {"plugin": "<id>", "enabled": boolean}，不含任何秘密
// 启动方式示例：PORT=17890 node ./host/plugin-state.mjs（PLUGIN_ID 缺省自动向上读取最近的 kimi.plugin.json name）
import http from 'node:http';
import { readFileSync, existsSync } from 'node:fs';
import { join, dirname } from 'node:path';
import { homedir } from 'node:os';
import { fileURLToPath } from 'node:url';

const HERE = dirname(fileURLToPath(import.meta.url));

function detectPluginId() {
  if (process.env.PLUGIN_ID && process.env.PLUGIN_ID.trim()) return process.env.PLUGIN_ID.trim();
  let cur = HERE;
  for (let i = 0; i < 8; i++) {
    const mf = join(cur, 'kimi.plugin.json');
    if (existsSync(mf)) {
      try {
        const name = JSON.parse(readFileSync(mf, 'utf8')).name;
        if (typeof name === 'string' && name.trim()) return name.trim();
      } catch {}
    }
    const parent = dirname(cur);
    if (parent === cur) break;
    cur = parent;
  }
  return 'my-plugin';
}

const PORT = Number(process.env.PORT || 17890);
const PLUGIN_ID = detectPluginId();
const HOME_DIR = process.env.KIMI_CODE_HOME || join(homedir(), '.kimi-code');
const INSTALLED_FILE = join(HOME_DIR, 'plugins', 'installed.json');

function readEnabled() {
  try {
    const data = JSON.parse(readFileSync(INSTALLED_FILE, 'utf8'));
    const entry = (data.plugins || []).find((p) => p && p.id === PLUGIN_ID);
    return Boolean(entry && entry.enabled !== false);
  } catch {
    return false;
  }
}

const server = http.createServer((req, res) => {
  res.setHeader('Access-Control-Allow-Origin', '*');
  res.setHeader('Cache-Control', 'no-store');
  if (req.method !== 'GET' || req.url !== '/plugin-state') {
    res.writeHead(404, { 'Content-Type': 'application/json; charset=utf-8' });
    res.end(JSON.stringify({ error: 'not found' }));
    return;
  }
  res.writeHead(200, { 'Content-Type': 'application/json; charset=utf-8' });
  res.end(JSON.stringify({ plugin: PLUGIN_ID, enabled: readEnabled() }));
});

server.on('error', (err) => {
  console.error(`[plugin-state] 监听失败（端口 ${PORT} 可能被占用）: ${err && err.message ? err.message : err}`);
  process.exit(1);
});

server.listen(PORT, '127.0.0.1');
