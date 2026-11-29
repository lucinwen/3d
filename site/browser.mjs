import { existsSync } from 'node:fs';
import { readFile } from 'node:fs/promises';
import http from 'node:http';
import path from 'node:path';
import { chromium } from 'playwright-core';

const mime = new Map([
  ['.mjs', 'text/javascript'], ['.js', 'text/javascript'], ['.html', 'text/html'],
  ['.css', 'text/css'], ['.svg', 'image/svg+xml'], ['.json', 'application/json'],
  ['.woff2', 'font/woff2'], ['.woff', 'font/woff'], ['.png', 'image/png'], ['.jpg', 'image/jpeg'],
  ['.zip', 'application/zip']
]);

export async function localServer(directory, { fallback } = {}) {
  const root = path.resolve(directory);
  const server = http.createServer(async (request, response) => {
    try {
      const url = new URL(request.url, 'http://localhost');
      const file = path.resolve(root, '.' + decodeURIComponent(url.pathname === '/' ? '/index.html' : url.pathname));
      if (!file.startsWith(root + path.sep)) throw new Error('Path escapes root');
      const result = await readFile(file);
      response.writeHead(200, { 'content-type': (mime.get(path.extname(file)) ?? 'text/plain') });
      response.end(result);
    } catch {
      response.writeHead(fallback ? 200 : 404, { 'content-type': 'text/html' });
      response.end(fallback ?? 'Not found');
    }
  });
  await new Promise((resolve, reject) => {
    server.on('error', reject);
    server.listen(0, '127.0.0.1', resolve);
  });
  return {
    url: 'http://127.0.0.1:' + server.address().port,
    close: () => new Promise((resolve) => server.close(resolve))
  };
}

export async function launchBrowser() {
  const app = process.env.ProgramFiles ?? 'C:\\Program Files';
  const appX86 = process.env['ProgramFiles(x86)'] ?? 'C:\\Program Files (x86)';
  const executablePath = [
    process.env.ACADEMY_BROWSER_PATH,
    path.join(app, 'Google', 'Chrome', 'Application', 'chrome.exe'),
    path.join(appX86, 'Microsoft', 'Edge', 'Application', 'msedge.exe'),
    '/usr/bin/google-chrome', '/usr/bin/chromium'
  ].find((file) => file && existsSync(file));
  return chromium.launch({
    executablePath, headless: true,
    args: ['--disable-background-networking', '--disable-component-update']
  });
}
