import MarkdownIt from 'markdown-it';
import katex from 'katex';

export const escape = (value) => String(value ?? '').replace(/[&<>"']/g, (ch) => ({
  '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'
}[ch]));

export function diagramFigure(id, description) {
  const svg = 'assets/' + id + '.svg';
  return '<figure class="lesson-diagram"><div class="diagram-scroll" role="region" aria-label="流程图" tabindex="0">' +
    '<img src="' + svg + '" alt="' + escape(description) + '" loading="lazy"></div>' +
    '<figcaption><a href="' + svg + '" target="_blank" rel="noreferrer">查看大图</a>' +
    '<a href="assets/' + id + '.mmd">查看图示源文件</a></figcaption></figure>';
}

function mathAt(source, index, displayOnly = false) {
  const pair = source.startsWith('\\[', index) ? ['\\[', '\\]'] :
    source.startsWith('$$', index) ? ['$$', '$$'] :
    !displayOnly && source.startsWith('\\(', index) ? ['\\(', '\\)'] :
    !displayOnly && source[index] === '$' && !/[\s{$]/.test(source[index + 1] ?? ' ') ? ['$', '$'] : null;
  if (!pair) return null;
  const start = index + pair[0].length;
  const single = pair[0] === '$';
  let end = source.indexOf(pair[1], start);
  for (; end >= 0; end = source.indexOf(pair[1], end + pair[1].length)) {
    let backslashes = 0;
    while (source[end - backslashes - 1] === '\\') backslashes++;
    if (backslashes % 2 || (single && (/[\d$]/.test(source[end + 1] ?? '') || /\s/.test(source[end - 1])))) continue;
    break;
  }
  if (end <= start) return null;
  const latex = source.slice(start, end);
  if (single && /[\r\n]/.test(latex)) return null;
  return { latex, end: end + pair[1].length, display: !single && pair[0] !== '\\(' };
}

function installMath(md) {
  md.block.ruler.before('fence', 'lesson_math', (state, line, endLine, silent) => {
    if (state.sCount[line] - state.blkIndent >= 4) return false;
    const offset = state.bMarks[line] + state.tShift[line];
    const formula = mathAt(state.src, offset, true);
    if (!formula) return false;
    let last = line;
    while (last < endLine && state.eMarks[last] < formula.end) last++;
    if (last >= endLine || state.src.slice(formula.end, state.eMarks[last]).trim()) return false;
    if (silent) return true;
    state.push('lesson_math', '', 0).meta = formula;
    state.line = last + 1;
    return true;
  }, { alt: ['paragraph', 'reference', 'blockquote', 'list'] });
  md.inline.ruler.before('text', 'lesson_math', (state, silent) => {
    const formula = mathAt(state.src, state.pos);
    if (!formula || formula.end > state.posMax) return false;
    if (!silent) state.push('lesson_math', '', 0).meta = formula;
    state.pos = formula.end;
    return true;
  });
  const stockText = md.inline.ruler.__rules__.find((rule) => rule.name === 'text').fn;
  md.inline.ruler.at('text', (state, silent) => {
    const next = state.src.indexOf('$', state.pos + 1);
    const saved = state.posMax;
    if (next >= 0) state.posMax = Math.min(saved, next);
    try { return stockText(state, silent); } finally { state.posMax = saved; }
  });
  md.renderer.rules.lesson_math = (tokens, index, options, env) => {
    const { latex, display } = tokens[index].meta;
    env.formulaCount++;
    const tag = display ? 'div' : 'span';
    let formatted;
    try {
      formatted = katex.renderToString(latex, { displayMode: display, strict: 'ignore', trust: false });
    } catch (error) {
      env.mathErrors.push({ latex, warning: error.message });
      formatted = '<code>' + escape(latex) + '</code>';
    }
    return '<' + tag + ' class="' + (display ? 'math-scroll' : 'math-inline') + '">' + formatted + '</' + tag + '>';
  };
}

function installDisclosures(md) {
  md.block.ruler.before('html_block', 'safe_disclosure', (state, line, endLine, silent) => {
    if (state.sCount[line] - state.blkIndent >= 4) return false;
    const content = state.src.slice(state.bMarks[line] + state.tShift[line], state.eMarks[line]).trim();
    const tag = /^(<details(?: open)?>|<\/details>)$/i.exec(content);
    const summary = /^<summary>([^<>]+)<\/summary>$/i.exec(content);
    if (!tag && !summary) return false;
    if (silent) return true;
    state.push('safe_disclosure', '', 0).content = tag ? tag[1].toLowerCase() : '<summary>' + escape(summary[1]) + '</summary>';
    state.line = line + 1;
    return true;
  }, { alt: ['paragraph'] });
  md.renderer.rules.safe_disclosure = (tokens, index) => tokens[index].content + '\n';
}

export function makeRenderer() {
  const md = new MarkdownIt({ html: false, linkify: true });
  installMath(md);
  installDisclosures(md);
  const defaults = md.renderer.rules;
  const fence = defaults.fence;
  defaults.fence = (tokens, index, options, env, self) => {
    if (tokens[index].info.trim() === 'mermaid') {
      return diagramFigure(env.diagram(tokens[index].content), '课程流程图');
    }
    return '<div class="code-frame"><button type="button" class="copy-code">复制代码</button>' +
      fence(tokens, index, options, env, self) + '</div>';
  };
  defaults.table_open = (tokens, index, options, env, self) => '<div class="table-scroll" tabindex="0">' +
    self.renderToken(tokens, index, options);
  defaults.table_close = (tokens, index, options, env, self) => self.renderToken(tokens, index, options) + '</div>';
  const originalLink = defaults.link_open ?? ((tokens, index, options, env, self) => self.renderToken(tokens, index, options));
  defaults.link_open = (tokens, index, options, env, self) => {
    const href = tokens[index].attrGet('href');
    if (href) tokens[index].attrSet('href', env.resolveLink(href));
    return originalLink(tokens, index, options, env, self);
  };
  return (source, env) => {
    const tokens = md.parse(source, env);
    const outline = [];
    let regularHeading = 0;
    for (let index = 0; index < tokens.length; index++) {
      const token = tokens[index];
      if (token.type !== 'heading_open') continue;
      const level = Number(token.tag.slice(1));
      const label = tokens[index + 1]?.content ?? '';
      const guide = env.foundationAnchors && [
        ['入门导览', 'foundation-entry'],
        ['跟算示例', 'foundation-example'],
        ['检查点', 'foundation-check']
      ].find(([prefix]) => label.startsWith(prefix + ' ·'));
      const id = guide?.[1] ?? (env.headingPrefix ?? 'section-') + (++regularHeading);
      token.attrSet('id', id);
      outline.push({ id, label, level });
    }
    return { outline, html: md.renderer.render(tokens, md.options, env) };
  };
}
