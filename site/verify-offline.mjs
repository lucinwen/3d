import assert from 'node:assert/strict';
import { readFile, readdir } from 'node:fs/promises';
import path from 'node:path';
import { pathToFileURL } from 'node:url';
import { launchBrowser } from './browser.mjs';

const [directory, ...extra] = process.argv.slice(2);
assert.ok(directory && extra.length === 0, 'Usage: node verify-offline.mjs <extracted reader directory>');
const root = path.resolve(directory);
const data = JSON.parse(await readFile(path.join(root, 'web-archive-report.json'), 'utf8'));
const build = JSON.parse(await readFile(path.join(root, 'build-report.json'), 'utf8'));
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
  await page.goto(new URL('fundamentals.html', start).href);
  assert.ok(await page.locator('.handbook-body .katex').count() > 10);
  await page.locator('a[href="lesson-01.html"]').first().click();
  await page.locator('.foundation-steps a[href="#foundation-example"]').click();
  assert.ok(page.url().endsWith('lesson-01.html#foundation-example'));
  await page.goto(start);
  assert.equal(await page.locator('.course-map .map-course').count(), 6);
  const fourthCourse = page.locator('.course-map a[href="#course-4"]');
  await fourthCourse.focus();
  await page.keyboard.press('Enter');
  await page.waitForURL(start + '#course-4');
  const samples = [];
  for (const lesson of [8, 9, 12, 20, 24, 25, 26, 51]) {
    await page.goto(start);
    const destination = 'lesson-' + String(lesson).padStart(2, '0') + '.html';
    await page.locator('a[href="' + destination + '"]').first().click();
    assert.equal(await page.locator('.foundation-steps a').count(), 3);
    assert.ok(await page.locator('#foundation-entry, #foundation-example, #foundation-check').count() === 3);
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
      if (lesson === 24 && original.missingBeginning) {
        assert.match(await page.locator('#lesson24-supplement .supplement-notice').innerText(), /补写|重写|重构/);
      }
    } else {
      assert.equal(await page.locator('[data-message-id]').count(), 0);
      assert.ok(await page.locator('a[href$=".zip"]').count());
      const firstReveal = page.locator('#foundation-example ~ details:not([class])').first();
      assert.equal(await firstReveal.getAttribute('open'), null);
      await firstReveal.locator('summary').click();
      assert.equal(await firstReveal.getAttribute('open'), '');
    }
    const replacement = page.locator('.visual-fallback img');
    if ([8, 9, 20].includes(lesson)) {
      assert.equal(await replacement.count(), 1);
      await replacement.evaluate(async (image) => { image.loading = 'eager'; await image.decode(); });
      assert.ok(await replacement.evaluate((image) => image.naturalWidth > 0));
      assert.match(await page.locator('.visual-fallback figcaption').innerText(), /重绘|补绘|替代|新绘|示意/);
      const anchored = await replacement.evaluate((image) => {
        const { dataset, previousElementSibling } = image.closest('.visual-fallback');
        const marker = image.closest('.image-unavailable') ??
          (previousElementSibling?.matches('.image-unavailable') ? previousElementSibling : null);
        return Boolean(dataset.resourceRef && marker?.dataset.resourceId === dataset.resourceRef);
      });
      assert.ok(anchored, 'offline figure did not return to the original placeholder');
    }
    samples.push({ lesson, math, images, replacements: await replacement.count() });
  }
  const continuation = [];
  for (const lesson of build.lessons.filter((item) => item.lesson >= 26)) {
    const destination = 'lesson-' + lesson.lesson + '.html';
    await page.goto(new URL(destination, start).href);
    assert.equal(await page.locator('main').getAttribute('data-lesson'), String(lesson.lesson));
    assert.equal(await page.locator('article h2').count(), 9, destination);
    assert.equal(await page.locator('article .katex').count(), lesson.formulas, destination);
    const disclosure = page.locator('#foundation-example ~ details:not([class])').first();
    assert.equal(await disclosure.getAttribute('open'), null, destination);
    await disclosure.locator('summary').click();
    assert.equal(await disclosure.getAttribute('open'), '', destination);
    const diagrams = await page.locator('.diagram-scroll img').evaluateAll(async (images) => {
      await Promise.all(images.map((image) => { image.loading = 'eager'; return image.decode(); }));
      return images.map((image) => image.naturalWidth);
    });
    assert.ok(diagrams.length && diagrams.every((width) => width > 0), destination);
    continuation.push({ lesson: lesson.lesson, formulas: lesson.formulas, diagrams: diagrams.length });
  }
  assert.equal(continuation.length, 26);
  await page.goto(new URL('lesson-26.html', start).href);
  const navigator = page.locator('.lesson-navigator').getByRole('combobox', { name: '跳转到讲次' });
  await Promise.all([page.waitForURL('**/lesson-51.html'), navigator.selectOption('lesson-51.html')]);
  assert.equal(await page.locator('main[data-lesson]').getAttribute('data-lesson'), '51');
  await page.goto(new URL('web-context.html', start).href);
  const contextReplacement = page.locator('.visual-fallback img');
  assert.equal(await contextReplacement.count(), 1);
  await contextReplacement.evaluate(async (image) => { image.loading = 'eager'; await image.decode(); });
  assert.ok(await contextReplacement.evaluate((image) => image.naturalWidth > 0));
  await page.goto(new URL('visual-labs.html', start).href);
  await page.locator('#bend-angle').fill('150');
  assert.equal(await page.locator('#lbs-width').textContent(), '0.129 m');
  const mix = page.locator('#standard-mix');
  await mix.fill('80');
  assert.equal(await page.locator('#metric-base-result').textContent(), '85.0%');
  assert.equal(await page.locator('#metric-new-result').textContent(), '88.3%');
  assert.deepEqual(requests, []);
  assert.deepEqual(failed, []);
  assert.deepEqual(errors, []);
  console.log(JSON.stringify({ browser: browser.version(), offline: true, protocol: 'file:', lessonPages: 51, samples,
    continuation, contextReplacement: true, interactiveLabs: 2, requests, failed, errors }, null, 2));
} finally {
  await browser.close();
}
