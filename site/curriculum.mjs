import { readFile, readdir } from 'node:fs/promises';
import path from 'node:path';

export const courseRanges = [[1, 7], [8, 16], [17, 25], [26, 33], [34, 42], [43, 51]];
const historical = new Set([13, 17, 23]);

export async function readCurriculum(root) {
  const roadmap = await readFile(path.join(root, 'docs', '00-curriculum-roadmap.md'), 'utf8');
  const files = await readdir(path.join(root, 'lessons'));
  const sources = new Map();
  for (const file of files) {
    const match = /^lesson-(\d{2})-.+\.md$/.exec(file);
    if (!match) continue;
    const number = Number(match[1]);
    if (sources.has(number)) throw new Error('Duplicate lesson source: ' + number);
    sources.set(number, file);
  }

  const sections = [...roadmap.matchAll(/^### 课程 (\d)：(.+)\r?$/gm)];
  const courses = sections.map((section, index) => {
    const course = Number(section[1]);
    const from = section.index + section[0].length;
    const final = sections[index + 1]?.index ?? roadmap.indexOf('\n## 3.', from);
    const sectionBody = roadmap.slice(from, final < 0 ? undefined : final);
    const [first, last] = courseRanges[course - 1];
    const rows = course === 3 ? /^\|\s*(\d{2})\s*\|\s*([^|]+?)\s*\|\s*([^|]+?)\s*\|/gm
      : /^(\d{1,2})\.\s+([^：\r\n]+)：(.+)\r?$/gm;
    const lessons = new Map();
    for (const [, id, heading, coverage] of sectionBody.matchAll(rows)) {
      const number = Number(id);
      if (number < first || number > last || lessons.has(number)) continue;
      const file = sources.get(number);
      lessons.set(number, {
        number, course, title: heading.trim(), coverage: coverage.trim(), file,
        route: 'lesson-' + String(number).padStart(2, '0') + '.html',
        state: file ? (number <= 25 ? 'taught' : 'ready') : (historical.has(number) ? 'missing' : 'planned')
      });
    }
    for (let number = first; number <= last; number++) {
      if (!lessons.has(number)) throw new Error('Roadmap lacks lesson ' + number);
    }
    const purpose = /^目标：(.+)$/m.exec(sectionBody)?.[1]?.trim() ?? '';
    return { number: course, title: section[2].trim(), purpose, lessons: [...lessons.values()] };
  });
  if (courses.length !== 6 || courses.flatMap((course) => course.lessons).length !== 51) {
    throw new Error('The roadmap must declare six courses and 51 units.');
  }
  return courses;
}
