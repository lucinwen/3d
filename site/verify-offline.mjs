import assert from 'node:assert/strict';
import { readFile, readdir } from 'node:fs/promises';
import path from 'node:path';
import { pathToFileURL } from 'node:url';
import { launchBrowser } from './browser.mjs';

const [directory, ...extra] = process.argv.slice(2);
assert.ok(directory && extra.length === 0, 'Usage: node verify-offline.mjs <extracted reader directory>');
const root = path.resolve(directory);
const data = JSON.parse(await readFile(path.join(root, 'web-archive-report.json'), 'utf8'));
const files = await readdir(root);
assert.equal(files.filter((file) => /^lesson-\d{2}\.html$/.test(file)).length, 51);
const browser = await launchBrowser();
try {
  const context = await browser.newContext({ offline: true, viewport: { width: 1310, height: 850 } });
  const requests = [];
  const failed = [];
  const errors = [];
  context.on('request', (request) => {
    if (/^https?:\/\//i.test(request.url())) requests.push(request.url());
  });
  const page = await context.newPage();
  page.on('requestfailed', (request) => failed.push(request.url()));
  page.on('pageerror', (error) => errors.push(error.message));
  const start = pathToFileURL(path.join(root, 'index.html')).href;
  const samples = [];
  for (const lesson of [12, 24, 25, 26, 51]) {
    await page.goto(start);
    const destination = 'lesson-' + String(lesson).padStart(2, '0') + '.html';
    await page.locator('a[href="' + destination + '"]').first().click();
    const math = await page.locator('.lesson-body .katex').count();
    assert.ok(math > 0, destination);
    const original = data.originalLessons.find((item) => item.lesson === lesson);
    let images = 0;
    if (original) {
      const reply = page.locator('[data-message-id="' + original.reply.id + '"]');
      assert.equal(await reply.getAttribute('data-source-sha256'), original.reply.sha256);
      images = await reply.locator('img[src^="assets/media/"]').evaluateAll(async (items) => {
        await Promise.all(items.map((item) => {
          item.loading = 'eager';
          return item.decode();
        }));
        return items.filter((item) => item.naturalWidth > 0 && item.naturalHeight > 0).length;
      });
      assert.equal(images, original.reply.imageFiles);
      if (lesson === 24) assert.match(await page.locator('main').innerText(), /2\.9 节开始，开头缺失/);
    } else {
      assert.equal(await page.locator('[data-message-id]').count(), 0);
      assert.ok(await page.locator('a[href$=".zip"]').count());
    }
    samples.push({ lesson, math, images });
  }
  assert.deepEqual(requests, []);
  assert.deepEqual(failed, []);
  assert.deepEqual(errors, []);
  console.log(JSON.stringify({ browser: browser.version(), offline: true, protocol: 'file:', lessonPages: 51, samples, requests, failed, errors }, null, 2));
} finally {
  await browser.close();
}
