// 只读官方插件启用状态接口示例：绑定 127.0.0.1，仅返回 {"enabled": boolean}，不含任何秘密
// 启动方式示例：PORT=17890 PLUGIN_ID=my-plugin node ./host/plugin-state.mjs
import http from 'node:http';
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { homedir } from 'node:os';

const PORT = Number(process.env.PORT || 17890);
const PLUGIN_ID = process.env.PLUGIN_ID || 'my-plugin';
const HOME_DIR = process.env.KIMI_CODE_HOME || join(homedir(), '.kimi-code');
const INSTALLED_FILE = join(HOME_DIR, 'plugins', 'installed.json');

function readEnabled() {
  try {
    const data = JSON.parse(readFileSync(INSTALLED_FILE, 'utf8'));
    const entry = (data.plugins || []).find((p) => p && p.id === PLUGIN_ID);
    // 未安装视为未启用；已安装则以官方 enabled 字段为准（缺省视为 true 与官方 install 默认一致）
    return Boolean(entry && entry.enabled !== false);
  } catch {
    return false;
  }
}

const server = http.createServer((req, res) => {
  // 只读非敏感布尔值，允许页面跨源读取（不设置 CORS 凭据，不暴露其他接口）
  res.setHeader('Access-Control-Allow-Origin', '*');
  res.setHeader('Cache-Control', 'no-store');
  if (req.method !== 'GET' || req.url !== '/plugin-state') {
    res.writeHead(404, { 'Content-Type': 'application/json; charset=utf-8' });
    res.end(JSON.stringify({ error: 'not found' }));
    return;
  }
  res.writeHead(200, { 'Content-Type': 'application/json; charset=utf-8' });
  res.end(JSON.stringify({ enabled: readEnabled(), plugin: PLUGIN_ID }));
});

// 安全红线：只绑回环地址 127.0.0.1，绝不绑 0.0.0.0
server.listen(PORT, '127.0.0.1');
