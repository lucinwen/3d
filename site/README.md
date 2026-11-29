# 课程阅读页

课程地图和目录由仓库的课程大纲和讲义文件生成。六门课程通过讲次范围和主题定位，任意讲内可直接跳到另一讲。交互图解可调整肘关节弯曲角和标准件占比，查看变形与交付指标的变化。读者可以按讲次或主题筛选，按课序切换，查看本讲目录及图示，并下载 Markdown 与实验文件。第 26–51 讲可下载每讲的实验 ZIP。解压后，按 `examples/lessonNN/README.md` 的说明从解压目录运行，Python 脚本与 JSON 文件均随包提供。浏览器只在本机保存最近阅读讲次。讲义就绪、原网页已授课和学习者验收分别记录。

## 从底层开始

每个讲次页有三个入口，分别跳到入门导览、跟算示例和检查点。第 1–25 讲的新增导读来自 `lessons/foundations/01.md` 至 `25.md`。第 26–51 讲每讲的九章已重新编写，围绕具体工作决定展开。跟算示例先让读者做出判断，再给逐步解答和通用推导，最后用实验与迁移题检验。折叠推理可用键盘或鼠标展开，断网也可以使用。课程稿与归档副本同步。基础手册来自 `lessons/foundations/handbook.md`，线上与离线版都能打开。

## 网页原文阅读版

授权的本地 ChatGPT 归档通过 `ACADEMY_WEB_ARCHIVE_DIR` 导入。归档目录应包含离线 `index.html`、`data/conversation.json`、`data/build-manifest.json`、`data/resources.json`、原始快照及本地资源。可设置 `ACADEMY_PREVIOUS_ARCHIVE_DIR`，同时保留第 23 讲旧快照的原文版本。原文阅读页和原文下载由脚本按消息 ID 和 SHA-256 核对。第 24 讲源快照从 2.9 节开始。补写的第 1 至 2.8 节与已保存的原文按来源标记。四张新绘的教学图在相应位置显示，归档原图的清单独立核验。第 26–51 讲是扩充后的续写讲义。

公开仓库保存阅读器和课程工程资料。网页消息与媒体随独立对话归档和私有阅读版交付。未提供本地归档时，构建输出为仓库讲义版，首页会标明来源范围。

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
