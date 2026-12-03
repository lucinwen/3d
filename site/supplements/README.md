# 13 篇知识补全讲义

基于 `codex/learning-workbench@11354b06057a0a91c008ab170d6830f094536816`。补课编号独立于原 51 讲，不改变授课或掌握状态。

- 入口：[`website/index.html`](../../website/index.html)，选「13 篇补课讲义」；也可直达[补课目录](../../website/supplements/index.html)。
- 把整个 `website/` 一起移走或解压后开 `index.html`，不要只复制 `supplements/`。正文、公式字体、图解、实验包在本地；论文与上游源码需联网。
- `catalog.json` 固定编号、链接、缺口锚点、回链和继续阅读顺序。`topics/` 是 13 份独立源稿；每篇文末保留来源，`figures/` 是自绘图源。
- H07 是教学角色的发束代号，各章在同一物理约定下选不同局部夹具或失败变式（不是同一组采样坐标）。默认右手头部系、列向量、厘米，+X 为角色左、+Y 上、+Z 前。相机、模型内部帧和目标引擎另行约定。公开专题归档使用原源空间；单位未知时，不换算成 cm。
- 公开已有 Blender 和作者运行记录、论文结果和教学手算在正文分别标注。本次没有重跑 HairDeck、Blender 或引擎资产生产。

## 重建与验证

需要 Node.js 22+、npm、Python 3.10+，以及保留基线提交的 Git 仓库。首次 npm 安装需联网；已生成的阅读版无需这些依赖。

```sh
npm --prefix site ci
node site/supplements/build.mjs
node site/supplements/connect.mjs
python site/supplements/verify.py
python site/supplements/h07-checks.py
```

`build.mjs` 只生成 `website/supplements/`；传一个目录参数可在别处重建同一组专题页。`connect.mjs` 只更新带标记的导航块，可反复运行，不重写旧正文。原 `npm --prefix site run build` 生成的仍是另一套 `site/dist/`，本任务不替换它。

可选本地预览：`python -m http.server 8767 --bind 127.0.0.1 --directory website`；然后浏览 `http://127.0.0.1:8767/`。断网检查：关闭网络后从解压目录直接双击 `index.html`，检查 01 的公式与图解、07 的专题回链、26 的实验下载。托管、权限变更与主分支合并不由构建触发。

## 验收记录

逐条覆盖与交接动作见 [进度与验收表](progress.md)。`website/supplements/build-report.json` 保存 13 个生成页的源稿 SHA-256、公式数、导航锚点与关联原讲。`verify.py` 检查 HTML 本地链接、锚点、参考字体、源稿字节与 ZIP 完整性，并按基线比对原课程导航和实验包。H07 脚本是纯 Python 教学断言，不是 Blender 工具、模型运行或服务仿真。
