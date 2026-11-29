import assert from 'node:assert/strict';
import { access, readFile, readdir } from 'node:fs/promises';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { launchBrowser, localServer } from './browser.mjs';

const site = path.dirname(fileURLToPath(import.meta.url));
const build = path.join(site, 'dist');
const report = JSON.parse(await readFile(path.join(build, 'build-report.json'), 'utf8'));
assert.equal(report.curriculum, 51);
assert.deepEqual(report.diagramErrors, []);
assert.equal(report.mathErrors, 0);
const pages = (await readdir(build)).filter((file) => file.endsWith('.html'));
assert.equal(pages.filter((file) => /^lesson-\d{2}\.html$/.test(file)).length, report.rendered);
const targets = new Set();
for (const file of pages) {
  const html = await readFile(path.join(build, file), 'utf8');
  for (const [, encoded] of html.matchAll(/\b(?:src|href)="([^"#]+)(?:#[^"]*)?"/g)) {
    if (/^(?:[a-z][a-z\d+.-]*:|\/\/)/i.test(encoded)) continue;
    targets.add(path.resolve(build, decodeURIComponent(encoded.replaceAll('&amp;', '&'))));
  }
}
await Promise.all([...targets].map((target) => access(target)));
const server = await localServer(build);
let browser;
try {
  browser = await launchBrowser();
  const version = browser.version();
  const context = await browser.newContext({ viewport: { width: 1370, height: 900 }, permissions: ['clipboard-read', 'clipboard-write'] });
  const blocked = [];
  await context.route('**/*', (route) => {
    if (route.request().url().startsWith(server.url + '/')) return route.continue();
    blocked.push(route.request().url());
    return route.abort();
  });
  const page = await context.newPage();
  const errors = [];
  page.on('pageerror', (error) => errors.push(error.message));
  page.on('response', (response) => { if (response.status() >= 400) errors.push(response.url() + ' HTTP ' + response.status()); });
  await page.goto(server.url);
  assert.equal(await page.locator('.lesson-row').count(), 51);
  assert.equal(await page.locator('.lesson-row > a').count(), report.rendered);
  await page.locator('#lesson-search').fill('第 26 讲');
  assert.equal(await page.locator('.lesson-row:not([hidden])').count(), 1);
  await page.locator('#lesson-search').clear();
  assert.equal(await page.locator('.lesson-row:not([hidden])').count(), 51);

  const samples = [25, 26, 27, 34, 43, 51].filter((item) => report.lessons.some((record) => record.lesson === item));
  for (const lesson of samples) {
    await page.goto(server.url + '/lesson-' + String(lesson).padStart(2, '0') + '.html');
    assert.equal(await page.locator('main').getAttribute('data-lesson'), String(lesson));
    assert.ok(await page.locator('article h2').count() >= 9);
    const badTargets = await page.locator('.lesson-outline a').evaluateAll((links) => links.filter((link) => !document.getElementById(link.hash.slice(1))).length);
    assert.equal(badTargets, 0);
    assert.equal(await page.locator('article .katex').count(), report.lessons.find((record) => record.lesson === lesson).formulas);
    if ([26, 27].includes(lesson)) assert.ok(await page.locator('article .math-inline .katex').count() > 0);
    const inlineDiagrams = page.locator('.lesson-diagram img');
    if (await inlineDiagrams.count()) {
      const image = inlineDiagrams.first();
      const extra = page.locator('.extra-diagram').first();
      if (await extra.count() && await image.evaluate((element) => Boolean(element.closest('details')))) {
        await extra.locator('summary').click();
      }
      await image.scrollIntoViewIfNeeded({ timeout: 15000 });
      await image.evaluate((element) => Promise.race([
        element.decode(),
        new Promise((resolve, reject) => setTimeout(() => reject(new Error('Diagram decoding timed out')), 12000))
      ]));
      assert.ok(await image.evaluate((element) => element.naturalWidth > 10));
    }
    if (lesson === 25) {
      const code = page.locator('.copy-code').first();
      assert.ok(await code.count());
      await code.click();
      await page.waitForFunction(() => ['已复制', '代码已选中'].includes(document.querySelector('.copy-code').textContent));
      if ((await code.textContent()).includes('已复制')) {
        assert.ok((await page.evaluate(() => navigator.clipboard.readText())).trim().length > 10);
      } else {
        assert.ok((await page.evaluate(() => window.getSelection().toString())).trim().length > 10);
      }
    }
    await page.setViewportSize({ width: 390, height: 830 });
    assert.equal(await page.evaluate(() => document.documentElement.scrollWidth), 390);
    const toc = page.locator('.mobile-toc');
    await toc.locator('summary').click();
    await toc.locator('a').first().click();
    assert.equal(await toc.getAttribute('open'), null);
    await page.setViewportSize({ width: 1370, height: 900 });
  }
  await page.goto(server.url);
  assert.match(await page.locator('#resume').textContent(), /继续阅读第/);
  assert.deepEqual(blocked, []);
  assert.deepEqual(errors, []);
  console.log(JSON.stringify({ browser: version, catalog: 51, rendered: report.rendered,
    localTargets: targets.size, samples, blocked, errors }, null, 2));
} finally {
  await browser?.close();
  await server.close();
}
