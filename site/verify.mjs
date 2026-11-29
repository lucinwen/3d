import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { access, readFile, readdir } from 'node:fs/promises';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { unzipSync } from 'fflate';
import { launchBrowser, localServer } from './browser.mjs';

const site = path.dirname(fileURLToPath(import.meta.url));
const build = path.join(site, 'dist');
const report = JSON.parse(await readFile(path.join(build, 'build-report.json'), 'utf8'));
const digest = (bytes) => createHash('sha256').update(bytes).digest('hex');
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
let originals;
if (report.originalLessons) {
  originals = JSON.parse(await readFile(path.join(build, 'web-archive-report.json'), 'utf8'));
  assert.equal(originals.originalLessons.length, report.originalLessons);
  for (const entry of originals.originalLessons) {
    const file = 'lesson-' + String(entry.lesson).padStart(2, '0') + '.html';
    const html = await readFile(path.join(build, file), 'utf8');
    const fragments = new Map([...html.matchAll(/<article id="reply-(\d+)"[^>]*>[\s\S]*?<\/div><\/article>\n/g)]
      .map((match) => [Number(match[1]), match[0]]));
    const expected = [...entry.progress, entry.reply];
    assert.deepEqual([...fragments.keys()], expected.map(({ index }) => index));
    for (const reply of expected) {
      const raw = await readFile(path.join(build, reply.path));
      assert.equal(raw.length, reply.bytes);
      assert.equal(digest(raw), reply.sha256, file + ': original text');
      assert.equal(digest(fragments.get(reply.index)), reply.htmlSha256, file + ': original rendered structure');
    }
    if (entry.missingBeginning) assert.match(html, /2\.9 节开始，开头缺失/);
  }
  if (originals.previous) {
    const bytes = await readFile(path.join(build, originals.previous.path));
    assert.equal(digest(bytes), originals.previous.sha256);
  }
  const context = await readFile(path.join(build, 'web-context.html'), 'utf8');
  for (const reply of originals.additionalReplies) {
    assert.equal(digest(await readFile(path.join(build, reply.path))), reply.sha256);
    assert.ok(context.includes('data-source-sha256="' + reply.sha256 + '"'));
  }
}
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

  let originalVisual;
  if (originals) {
    await page.goto(server.url + '/lesson-12.html');
    const evidence = originals.originalLessons.find(({ lesson }) => lesson === 12).reply;
    assert.equal(await page.locator('article.reply-final').getAttribute('data-message-id'), evidence.id);
    assert.equal(await page.locator('.reply-content pre code').count(), evidence.codeBlocks);
    assert.equal(await page.locator('.reply-content table').count(), evidence.tables);
    assert.equal(await page.locator('.reply-content .katex').count(), evidence.formulas - evidence.mathFallbacks);
    const images = page.locator('article.reply-final .archive-image img');
    assert.equal(await images.count(), evidence.imageFiles);
    const decoded = await images.evaluateAll(async (items) => {
      await Promise.all(items.map((image) => { image.loading = 'eager'; return image.decode(); }));
      return items.filter((image) => image.naturalWidth > 0).length;
    });
    assert.equal(decoded, evidence.imageFiles);
    await page.setViewportSize({ width: 390, height: 830 });
    assert.equal(await page.evaluate(() => document.documentElement.scrollWidth), 390);
    await images.first().click();
    assert.equal(await page.locator('#original-image-viewer').getAttribute('open'), '');
    await page.locator('#original-image-viewer button').click();
    assert.equal(await page.locator('#original-image-viewer').getAttribute('open'), null);
    const badTargets = await page.locator('.lesson-outline a').evaluateAll((links) =>
      links.filter((link) => !document.getElementById(link.hash.slice(1))).map((link) => link.hash));
    assert.deepEqual(badTargets, []);
    originalVisual = { lesson: 12, decoded, sourceBytes: evidence.bytes };
    await page.setViewportSize({ width: 1370, height: 900 });
  }

  const newer = report.lessons.filter((record) => record.lesson >= 26);
  for (const lesson of newer) {
    const route = '/lesson-' + String(lesson.lesson).padStart(2, '0') + '.html';
    await page.goto(server.url + route);
    assert.equal(await page.locator('main').getAttribute('data-lesson'), String(lesson.lesson));
    assert.ok(await page.locator('article h2').count() >= 9, 'missing teaching sections in ' + route);
    assert.equal(await page.locator('article .katex').count(), lesson.formulas, 'formula count in ' + route);
    assert.equal(await page.locator('.lesson-tools').getByRole('link', { name: '工程实验', exact: true }).count(), 1);
    const download = page.getByRole('link', { name: '下载实验 ZIP', exact: true });
    const folder = 'lesson' + String(lesson.lesson).padStart(2, '0');
    const relativeDir = 'examples/' + folder;
    const archive = 'downloads/' + relativeDir + '.zip';
    assert.equal(await download.getAttribute('href'), archive);
    assert.equal(await download.getAttribute('download'), '');
    const sourceDir = path.join(site, '..', relativeDir);
    const files = (await readdir(sourceDir, { withFileTypes: true }))
      .filter((entry) => entry.isFile() && (entry.name === 'README.md' || /\.(?:py|json|obj|txt|blend)$/.test(entry.name)))
      .map((entry) => entry.name).sort();
    assert.ok(files.includes('README.md') && files.some((file) => file.endsWith('_lab.py')), 'incomplete lab in ' + folder);
    const contents = unzipSync(await readFile(path.join(build, archive)));
    assert.deepEqual(Object.keys(contents).sort(), files.map((file) => relativeDir + '/' + file));
    for (const file of files) {
      const relativeFile = relativeDir + '/' + file;
      const source = await readFile(path.join(sourceDir, file));
      assert.deepEqual(Buffer.from(contents[relativeFile]), source, relativeFile);
      assert.deepEqual(await readFile(path.join(build, 'downloads', relativeFile)), source, relativeFile);
    }
    const missing = await page.locator('.lesson-outline a').evaluateAll((links) =>
      links.filter((link) => !document.getElementById(link.hash.slice(1))).map((link) => link.hash));
    assert.deepEqual(missing, [], 'outline targets in ' + route);
  }

  const samples = [25, 26, 27, 34, 43, 51].filter((item) =>
    report.lessons.some((record) => record.lesson === item && !record.original));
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
    if (lesson === 43) {
      const outline = page.locator('.lesson-outline a');
      const prior = await outline.nth(5).getAttribute('href');
      const next = await outline.nth(6).getAttribute('href');
      const isCurrent = (href) => document.querySelector('.lesson-outline [aria-current="location"]')?.hash === href;
      await outline.nth(6).click();
      await page.waitForFunction(isCurrent, next);
      await page.evaluate((hash) => {
        const heading = document.querySelector(hash);
        window.scrollBy(0, heading.getBoundingClientRect().top + 40);
      }, prior);
      await page.waitForFunction(isCurrent, prior);
    }
    if (lesson === 26) {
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
    if (lesson === 51) {
      const scroller = page.locator('.diagram-scroll').first();
      assert.ok(await scroller.evaluate((section) =>
        section.scrollWidth > section.clientWidth && section.querySelector('img').width >= 640));
      await scroller.focus();
      assert.ok(await scroller.evaluate((section) => section === document.activeElement));
    }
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
    localTargets: targets.size, originalLessonsChecked: report.originalLessons, originalVisual,
    continuationPagesChecked: newer.length, samples, blocked, errors }, null, 2));
} finally {
  await browser?.close();
  await server.close();
}
