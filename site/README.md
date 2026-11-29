# 课程阅读页

课程目录由仓库的课程大纲和讲义文件生成。读者可以按讲次或主题筛选，按课序切换，查看本讲目录及图示，并下载 Markdown 与实验文件。第 26–51 讲可下载每讲的实验 ZIP。解压后，按 `examples/lessonNN/README.md` 的说明从解压目录运行，Python 脚本与 JSON 文件均随包提供。浏览器只在本机保存最近阅读讲次。讲义就绪、原网页已授课和学习者验收分别记录。

## 在本机生成与核验

需要 Node.js 22+、npm 和 Chrome、Edge 或 Chromium。构建时把 Mermaid 图转为静态 SVG，使用本地 KaTeX 生成数学排版。构建后只需静态文件即可阅读。浏览器装在其他位置时，设置 ACADEMY_BROWSER_PATH。

~~~bash
npm --prefix site ci
npm --prefix site run build
npm --prefix site run check
~~~

打开 dist/index.html，或在仓库根目录执行下列命令。

~~~bash
python -m http.server 8767 --bind 127.0.0.1 --directory site/dist
~~~

build-report.json 列出讲义、公式和图示处理结果。浏览器核验覆盖课程索引、搜索、恢复最近讲次、目录锚点、公式、图片解码、代码复制和窄屏。参考资料的外部链接原样保留，阅读正文及本地资源无需访问外部网站。
