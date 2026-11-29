import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { access, mkdir, readFile, readdir } from 'node:fs/promises';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { unzipSync } from 'fflate';
import { launchBrowser, localServer } from './browser.mjs';
import { courseRanges } from './curriculum.mjs';

const site = path.dirname(fileURLToPath(import.meta.url));
const build = path.join(site, 'dist');
const report = JSON.parse(await readFile(path.join(build, 'build-report.json'), 'utf8'));
const digest = (bytes) => createHash('sha256').update(bytes).digest('hex');
assert.equal(report.curriculum, 51);
assert.deepEqual(report.diagramErrors, []);
assert.equal(report.mathErrors, 0);
assert.equal(report.foundationLessons, report.rendered, 'each lesson must have the three foundation blocks');
assert.ok(report.handbookFormulas > 10);
const pages = (await readdir(build)).filter((file) => file.endsWith('.html'));
assert.equal(pages.filter((file) => /^lesson-\d{2}\.html$/.test(file)).length, report.rendered);
const targets = new Set();
const screenshotDir = process.env.ACADEMY_QA_SCREENSHOTS;
if (screenshotDir) await mkdir(screenshotDir, { recursive: true });
for (const file of pages) {
  const html = await readFile(path.join(build, file), 'utf8');
  for (const [, encoded] of html.matchAll(/\b(?:src|href)="([^"#]+)(?:#[^"]*)?"/g)) {
    if (/^(?:[a-z][a-z\d+.-]*:|\/\/)/i.test(encoded)) continue;
    targets.add(path.resolve(build, decodeURIComponent(encoded.replaceAll('&amp;', '&'))));
  }
}
await Promise.all([...targets].map((target) => access(target)));
const learningAnchors = ['foundation-entry', 'foundation-example', 'foundation-check'];
for (const file of pages.filter((name) => /^lesson-\d{2}\.html$/.test(name))) {
  const html = await readFile(path.join(build, file), 'utf8');
  const ids = [...html.matchAll(/\bid="([^"]+)"/g)].map((match) => match[1]);
  const step = html.match(/<nav class="foundation-steps"[^>]*>[^]*?<\/nav>/)?.[0];
  assert.ok(step, 'missing foundation navigation in ' + file);
  for (const anchor of learningAnchors) {
    assert.equal(ids.filter((id) => id === anchor).length, 1, file + ' duplicate or missing learning target ' + anchor);
    assert.ok(step.includes('href="#' + anchor + '"'), file + ' missing learning action ' + anchor);
  }
}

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
    if (entry.missingBeginning) assert.match(html, /id="lesson24-supplement"/);
  }
  if (originals.previous) {
    const bytes = await readFile(path.join(build, originals.previous.path));
    assert.equal(digest(bytes), originals.previous.sha256);
  }
  const context = await readFile(path.join(build, 'web-context.html'), 'utf8');
  const fragments = new Map([...context.matchAll(/<article id="reply-(\d+)"[^>]*>[\s\S]*?<\/div><\/article>\n/g)]
    .map((match) => [Number(match[1]), match[0]]));
  assert.deepEqual([...fragments.keys()], originals.additionalReplies.map(({ index }) => index));
  for (const reply of originals.additionalReplies) {
    assert.equal(digest(await readFile(path.join(build, reply.path))), reply.sha256);
    assert.equal(digest(fragments.get(reply.index)), reply.htmlSha256, 'context: original rendered structure');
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
  const screenshot = (name, locator) => screenshotDir && (locator ?? page).screenshot({
    path: path.join(screenshotDir, name + '.png'), animations: 'disabled'
  });
  page.on('pageerror', (error) => errors.push(error.message));
  page.on('response', (response) => { if (response.status() >= 400) errors.push(response.url() + ' HTTP ' + response.status()); });
  await page.goto(server.url + '/fundamentals.html');
  assert.ok(await page.locator('article h2').count() >= 6);
  assert.equal(await page.locator('article .katex').count(), report.handbookFormulas);
  await page.locator('a[href="lesson-01.html"]').first().click();
  const starters = page.locator('.foundation-steps a');
  assert.equal(await starters.count(), 3);
  await page.setViewportSize({ width: 390, height: 830 });
  assert.equal(await page.evaluate(() => document.documentElement.scrollWidth), 390);
  await starters.last().click();
  await page.waitForURL('**/lesson-01.html#foundation-check');
  await screenshot('10-mobile-learning-check');
  await page.setViewportSize({ width: 1370, height: 900 });
  await page.goto(server.url);
  assert.equal(await page.locator('.lesson-row').count(), 51);
  assert.equal(await page.locator('.lesson-row > a').count(), report.rendered);
  await page.locator('#lesson-search').fill('第 26 讲');
  assert.equal(await page.locator('.lesson-row:not([hidden])').count(), 1);
  await page.locator('#lesson-search').clear();
  assert.equal(await page.locator('.lesson-row:not([hidden])').count(), 51);

  const mapCards = page.locator('.course-map .map-course');
  assert.equal(await mapCards.count(), courseRanges.length);
  const mapRanges = [];
  for (const [index, [first, last]] of courseRanges.entries()) {
    const course = index + 1;
    const target = '#course-' + course;
    const card = mapCards.nth(index);
    assert.equal(await card.getAttribute('data-course'), String(course));
    const link = page.locator('.course-map a[href="' + target + '"]');
    assert.equal(await link.count(), 1);
    assert.ok(await link.isVisible());
    const lessonNumbers = await page.locator(target + ' .lesson-number').allTextContents();
    assert.deepEqual(lessonNumbers.map(Number), Array.from({ length: last - first + 1 }, (_, offset) => first + offset));
    mapRanges.push([first, last]);
  }
  await screenshot('01-course-map-desktop');
  const fourthCourse = page.locator('.course-map a[href="#course-4"]');
  await fourthCourse.focus();
  assert.ok(await fourthCourse.evaluate((link) => link.matches(':focus-visible') &&
    getComputedStyle(link).outlineStyle !== 'none'), 'course link needs visible keyboard focus');
  await page.keyboard.press('Enter');
  await page.waitForURL(server.url + '/#course-4');
  assert.ok(await page.locator('#course-4').evaluate((section) => {
    const { top, bottom } = section.getBoundingClientRect();
    return top < innerHeight && bottom > 0;
  }));
  await page.setViewportSize({ width: 390, height: 830 });
  await page.goto(server.url);
  assert.equal(await page.evaluate(() => document.documentElement.scrollWidth), 390);
  await screenshot('02-course-map-mobile', page.locator('.course-map'));
  await page.setViewportSize({ width: 320, height: 720 });
  assert.equal(await page.evaluate(() => document.documentElement.scrollWidth), 320);
  await page.setViewportSize({ width: 1370, height: 900 });

  await page.goto(server.url + '/lesson-26.html');
  const navigator = page.locator('.lesson-navigator').getByRole('combobox', { name: '跳转到讲次' });
  assert.ok(await navigator.isVisible());
  const routes = await navigator.locator('option').evaluateAll((options) => options.map((option) => option.value));
  assert.equal(routes.length, report.curriculum + 1);
  const enabledRoutes = await navigator.locator('option:not([disabled])').evaluateAll((options) =>
    options.map((option) => option.value).filter((value) => /^lesson-\d{2}\.html$/.test(value)));
  assert.deepEqual(enabledRoutes.toSorted(), pages.filter((file) => /^lesson-\d{2}\.html$/.test(file)).toSorted());
  await Promise.all([page.waitForURL('**/lesson-51.html'), navigator.selectOption('lesson-51.html')]);
  assert.equal(await page.locator('main[data-lesson]').getAttribute('data-lesson'), '51');
  await screenshot('03-lesson-navigator-desktop');

  await page.goto(server.url);
  await page.locator('.course-map a[href="visual-labs.html"]').click();
  await page.waitForURL('**/visual-labs.html');
  const angle = page.locator('#bend-angle');
  const mix = page.locator('#standard-mix');
  assert.match(await angle.getAttribute('type'), /^range$/);
  assert.equal(await page.locator('#angle-value').textContent(), '90°');
  assert.equal(await page.locator('#lbs-width').textContent(), '0.354 m');
  const plot = page.locator('.skinning-plot canvas');
  const before = await plot.evaluate((canvas) => canvas.toDataURL());
  await angle.focus();
  await page.keyboard.press('End');
  assert.equal(await angle.inputValue(), '150');
  assert.equal(await page.locator('#lbs-width').textContent(), '0.129 m');
  assert.notEqual(await plot.evaluate((canvas) => canvas.toDataURL()), before);
  assert.equal(await page.locator('#metric-base-result').textContent(), '75.0%');
  assert.equal(await page.locator('#metric-new-result').textContent(), '70.8%');
  await mix.fill('80');
  assert.equal(await page.locator('#metric-base-result').textContent(), '85.0%');
  assert.equal(await page.locator('#metric-new-result').textContent(), '88.3%');
  assert.match(await page.locator('#metric-explanation').textContent(), /新版高 3\.3/);
  await screenshot('07-visual-labs-desktop');
  await page.setViewportSize({ width: 390, height: 830 });
  assert.equal(await page.evaluate(() => document.documentElement.scrollWidth), 390);
  await screenshot('08-lab-skinning-mobile', page.locator('#lab-35'));
  await screenshot('09-lab-metrics-mobile', page.locator('#lab-33'));
  await page.setViewportSize({ width: 1370, height: 900 });

  const supplement = { present: false, replacements: [] };
  if (originals) {
    const lesson24 = originals.originalLessons.find(({ lesson }) => lesson === 24);
    if (lesson24?.missingBeginning) {
      await page.goto(server.url + '/lesson-24.html');
      const opening = page.locator('#lesson24-supplement');
      assert.equal(await opening.count(), 1);
      const notice = page.locator('#lesson24-supplement .supplement-notice');
      assert.match(await notice.innerText(), /补写|重写|重构/);
      const position = await opening.evaluate((section, id) => {
        const original = document.querySelector('[data-message-id="' + id + '"]');
        return original && !original.contains(section) && !section.contains(original) &&
          Boolean(section.compareDocumentPosition(original) & Node.DOCUMENT_POSITION_FOLLOWING);
      }, lesson24.reply.id);
      assert.ok(position, 'authored opening must precede the unchanged source reply');
      assert.ok(await opening.locator('h2, h3').count() >= 8, 'lesson 24 opening is incomplete');
      supplement.present = true;
      if (screenshotDir) await opening.scrollIntoViewIfNeeded();
      await screenshot('04-lesson-24-supplement');
    }
    for (const route of ['lesson-08.html', 'lesson-09.html', 'lesson-20.html', 'web-context.html']) {
      await page.goto(server.url + '/' + route);
      const figure = page.locator('.visual-fallback');
      assert.equal(await figure.count(), 1, route + ': expected one authored visual replacement');
      assert.equal(await figure.locator('a').count(), 1);
      await figure.evaluate((item) => {
        const marker = item.closest('.image-unavailable') ??
          (item.previousElementSibling?.matches('.image-unavailable') ? item.previousElementSibling : null);
        if (!item.dataset.resourceRef || marker?.dataset.resourceId !== item.dataset.resourceRef) {
          throw new Error('The authored figure is not beside its original resource marker');
        }
      });
      const photo = figure.locator('img');
      assert.equal(await photo.getAttribute('loading'), 'lazy');
      assert.match(await figure.locator('figcaption').innerText(), /重绘|补绘|替代|新绘|示意/);
      assert.ok((await photo.getAttribute('alt'))?.trim());
      await photo.scrollIntoViewIfNeeded();
      await photo.evaluate(async (image) => { image.loading = 'eager'; await image.decode(); });
      assert.ok(await photo.evaluate((image) => image.naturalWidth > 0 && image.naturalHeight > 0));
      supplement.replacements.push(route);
      if (route === 'lesson-09.html') {
        await screenshot('05-replacement-figure', figure);
        await page.setViewportSize({ width: 390, height: 830 });
        assert.equal(await page.evaluate(() => document.documentElement.scrollWidth), 390);
        await screenshot('06-replacement-figure-mobile', figure);
        await page.setViewportSize({ width: 1370, height: 900 });
      }
    }
  }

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
  const guidedChecks = [];
  for (const lesson of newer) {
    const route = '/lesson-' + String(lesson.lesson).padStart(2, '0') + '.html';
    await page.goto(server.url + route);
    assert.equal(await page.locator('main').getAttribute('data-lesson'), String(lesson.lesson));
    assert.ok(await page.locator('article h2').count() >= 9, 'missing teaching sections in ' + route);
    assert.equal(await page.locator('article .katex').count(), lesson.formulas, 'formula count in ' + route);
    const trial = await page.locator('#foundation-example').evaluate((example) => {
      const before = [];
      const after = [];
      for (let node = example.previousElementSibling; node; node = node.previousElementSibling) before.push(node);
      for (let node = example.nextElementSibling; node && node.tagName !== 'H2'; node = node.nextElementSibling) after.push(node);
      const reveal = after.find((node) => node.matches('details') && node.querySelector('summary'));
      if (!reveal) return null;
      reveal.dataset.guidedCheck = 'verified';
      return { closed: !reveal.open, precededByFormula: before.some((node) => node.matches('.math-scroll')), hasAnswer: [...reveal.children].some((child) => child.tagName !== 'SUMMARY' && child.textContent.trim()) };
    });
    assert.ok(trial?.closed && trial.hasAnswer, 'case needs an initially closed answer in ' + route);
    assert.ok(!trial.precededByFormula, 'worked case should precede formal display derivation in ' + route);
    if ([26, 35, 43, 49, 51].includes(lesson.lesson)) {
      const answer = page.locator('details[data-guided-check]');
      const summary = answer.locator('summary');
      await summary.focus();
      await page.keyboard.press('Enter');
      assert.equal(await answer.getAttribute('open'), '', 'keyboard must reveal worked answer');
      if (lesson.lesson === 26) await screenshot('11-lesson-26-reveal', answer);
    }
    guidedChecks.push(lesson.lesson);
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
    localTargets: targets.size, foundationLessons: report.foundationLessons, handbookFormulas: report.handbookFormulas, originalLessonsChecked: report.originalLessons, originalVisual,
    continuationPagesChecked: newer.length, guidedChecks, navigation: { mapRanges, navigatorOptions: routes.length },
    interactiveLabs: { bendDegrees: 150, lbsWidthMeters: .129, standardsPercent: 80, oldRate: 85, newRate: 88.3 },
    supplement, samples, blocked, errors }, null, 2));
} finally {
  await browser?.close();
  await server.close();
}
