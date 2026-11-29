import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { cp, mkdir, readFile, writeFile } from 'node:fs/promises';
import path from 'node:path';

const teachingReplies = [8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 19, 20, 21, 22, 23, 24, 25, 26, 33, 34, 41, 49, 50, 51, 52];
const courseContext = [5, 6, 7, 18];
const progressReplies = new Map([
  [19, [27, 28, 29, 30, 31, 32]],
  [21, [35, 36, 37, 38, 39, 40]],
  [22, [42, 43, 44, 45, 46, 47, 48]]
]);

const hash = (bytes) => createHash('sha256').update(bytes).digest('hex');
const isLocalMedia = /^assets\/media\/[a-z\d._-]+$/i;
const isLocalReply = /^data\/original-replies\/\d{3}-[0-9a-f-]+\.md$/;

export async function readWebArchive(sourceDir, previousDir) {
  if (!sourceDir) return null;
  const from = path.resolve(sourceDir);
  const read = (file) => readFile(path.join(from, file));
  const json = async (file) => JSON.parse(await read(file));
  const [conversation, render, resources, html, raw] = await Promise.all([
    json('data/conversation.json'), json('data/build-manifest.json'), json('data/resources.json'),
    read('index.html').then((bytes) => bytes.toString('utf8')), read('data/source/share.html.txt')
  ]);
  assert.match(conversation.source.shareId, /^[a-f0-9-]{36}$/i);
  assert.match(conversation.conversation.backingConversationId, /^[a-f0-9-]{36}$/i);
  assert.equal(conversation.conversation.title, '面试准备建议');
  assert.ok([50, 52].includes(conversation.main.length), 'Unexpected reply count for the course share');
  const includesLesson25 = conversation.main.length === 52;
  if (includesLesson25) {
    assert.match(conversation.main[50].body, /^## 二、原理（续）/);
    assert.match(conversation.main[51].body, /3D Data Pipeline & Automated QA/);
  }
  assert.equal(conversation.source.shareUrl, 'https://chatgpt.com/share/' + conversation.source.shareId);
  assert.equal(conversation.source.sha256, hash(raw));
  assert.equal(render.sourceSha256, conversation.source.sha256);
  assert.equal(render.replyCount, conversation.main.length);

  const rendered = new Map([...html.matchAll(/<article id="reply-(\d+)"[^>]*>[\s\S]*?<\/div><\/article>\n/g)]
    .map((match) => [Number(match[1]), match[0]]));
  assert.equal(rendered.size, conversation.main.length);
  const selectedTeaching = includesLesson25 ? teachingReplies : teachingReplies.slice(0, 23);
  const order = new Set([...selectedTeaching, ...courseContext, ...[...progressReplies.values()].flat()]);
  const records = new Map();
  const files = new Map();
  for (const sourceOrder of order) {
    const reply = conversation.main[sourceOrder - 1];
    const build = render.replies[sourceOrder - 1];
    const fragment = rendered.get(sourceOrder);
    assert.equal(reply.order, sourceOrder);
    assert.equal(build.index, sourceOrder);
    assert.equal(build.id, reply.id);
    assert.ok(isLocalReply.test(reply.originalTextPath), 'Unexpected original path for reply ' + sourceOrder);
    const bytes = await read(reply.originalTextPath);
    assert.equal(hash(bytes), reply.bodySha256);
    assert.equal(bytes.toString('utf8'), reply.body);
    assert.equal(build.sourceSha256, reply.bodySha256);
    assert.ok(fragment.includes('data-message-id="' + reply.id + '" data-source-sha256="' + reply.bodySha256 + '"'));
    files.set(reply.originalTextPath, reply.bodySha256);
    const placements = resources.resources.filter((resource) => resource.messageId === reply.id);
    for (const placement of placements) {
      if (!placement.localPath) continue;
      assert.ok(isLocalMedia.test(placement.localPath), 'Unexpected resource path for ' + placement.id);
      assert.ok(placement.sha256, 'Missing resource hash for ' + placement.id);
      if (files.has(placement.localPath)) assert.equal(files.get(placement.localPath), placement.sha256);
      files.set(placement.localPath, placement.sha256);
    }
    const referencedMedia = [...fragment.matchAll(/\b(?:href|src)="(assets\/media\/[a-z\d._-]+)"/gi)];
    for (const [, href] of referencedMedia) assert.ok(files.has(href), 'Unknown original resource ' + href);
    records.set(sourceOrder, {
      id: reply.id, index: reply.order, sourceOrder: reply.sourceOrder, path: reply.originalTextPath,
      sha256: reply.bodySha256, htmlSha256: hash(fragment), bytes: bytes.length, fragment, channel: reply.channel,
      outline: build.navigationHeadings.map(({ id, title, level }) => ({ id, label: title, level })),
      formulas: build.math.length, mathFallbacks: build.math.filter((entry) => entry.outcome === 'fallback').length,
      headings: build.headings.length, tables: build.tables, codeBlocks: build.codeBlocks.length,
      images: placements.filter((entry) => entry.kind === 'image' || entry.kind === 'image-unresolved')
        .map(({ id, status, localPath, variant }) => ({ id, status, localPath, variant }))
    });
  }
  let previous;
  if (previousDir && includesLesson25) {
    const older = path.resolve(previousDir);
    const metadata = JSON.parse(await readFile(path.join(older, 'data/conversation.json'), 'utf8'));
    assert.notEqual(metadata.source.shareId, conversation.source.shareId);
    assert.equal(metadata.main.length, 50);
    assert.equal(metadata.conversation.backingConversationId, conversation.conversation.backingConversationId);
    assert.equal(hash(await readFile(path.join(older, 'data/source/share.html.txt'))), metadata.source.sha256);
    const olderReply = metadata.main[49];
    const currentReply = conversation.main[49];
    assert.equal(olderReply.id, currentReply.id);
    assert.ok(isLocalReply.test(olderReply.originalTextPath));
    const bytes = await readFile(path.join(older, olderReply.originalTextPath));
    assert.equal(hash(bytes), olderReply.bodySha256);
    assert.equal(bytes.toString('utf8'), olderReply.body);
    assert.ok(olderReply.body.startsWith(currentReply.body), 'Unexpected difference in the Lesson 23 snapshots');
    const same = metadata.main.filter((reply) => conversation.main.some(({ id, bodySha256 }) => id === reply.id && bodySha256 === reply.bodySha256));
    assert.equal(same.length, metadata.main.length - 1);
    previous = {
      shareUrl: metadata.source.shareUrl, sourceSha256: metadata.source.sha256, sameReplies: same.length,
      lesson: 23, replyId: olderReply.id, path: 'data/older-snapshot/lesson-23.md', sha256: olderReply.bodySha256,
      bytes
    };
  }
  const lesson24StartsAtContinuation = conversation.main[50]?.body.startsWith('## 二、原理（续）');
  return {
    shareUrl: conversation.source.shareUrl,
    conversationUrl: 'https://chatgpt.com/c/' + conversation.conversation.backingConversationId,
    sourceSha256: conversation.source.sha256,
    completeThrough: selectedTeaching.length,
    previous,
    lessons: new Map(selectedTeaching.map((order, index) => [index + 1, {
      primary: records.get(order), progress: (progressReplies.get(index + 1) ?? []).map((number) => records.get(number)),
      missingBeginning: index + 1 === 24 && lesson24StartsAtContinuation
    }])),
    context: courseContext.map((number) => records.get(number)),
    async copyTo(out) {
      for (const [file, sha256] of files) {
        const bytes = await read(file);
        assert.equal(hash(bytes), sha256, 'Original file digest mismatch for ' + file);
        const target = path.join(out, file);
        await mkdir(path.dirname(target), { recursive: true });
        await writeFile(target, bytes);
      }
      if (previous) {
        const destination = path.join(out, previous.path);
        await mkdir(path.dirname(destination), { recursive: true });
        await writeFile(destination, previous.bytes);
      }
      await cp(path.join(from, 'assets/vendor/katex'), path.join(out, 'assets/vendor/katex'), { recursive: true });
    }
  };
}

export function originalRecord(record) {
  const { fragment, outline, images, ...metadata } = record;
  return { ...metadata, imagePlacements: images.length,
    imageFiles: images.filter(({ localPath }) => !!localPath).length,
    unresolvedImages: images.filter(({ localPath }) => !localPath),
    imageVariants: Object.fromEntries([...new Set(images.filter(({ variant }) => variant).map(({ variant }) => variant))]
      .map((variant) => [variant, images.filter((image) => image.variant === variant).length]))
  };
}
