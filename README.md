<h1 align="center">Trump X.'s Blog</h1>

<p align="center"><b>随手发点想发的东西。</b></p>

<p align="center">
  <a href="docs/index.html"><img alt="HTML5" src="https://img.shields.io/badge/HTML-5-E34F26?style=flat-square&amp;logo=html5&amp;logoColor=white"></a>
  <a href="docs/assets/css/style.css"><img alt="CSS3" src="https://img.shields.io/badge/CSS-3-1572B6?style=flat-square&amp;logo=css&amp;logoColor=white"></a>
  <a href="docs/assets/js/"><img alt="JavaScript" src="https://img.shields.io/badge/JavaScript-ES6%2B-F7DF1E?style=flat-square&amp;logo=javascript&amp;logoColor=white"></a>
  <a href="tools/refresh.py"><img alt="Python" src="https://img.shields.io/badge/Python-3.10%2B-3776AB?style=flat-square&amp;logo=python&amp;logoColor=white"></a>
  <a href="https://trumpx803.com/"><img alt="Cloudflare Pages" src="https://img.shields.io/badge/Cloudflare-Pages-F38020?style=flat-square&amp;logo=cloudflare&amp;logoColor=white"></a>
  <a href="COPYRIGHT.md"><img alt="Copyright All Rights Reserved" src="https://img.shields.io/badge/Copyright-All%20Rights%20Reserved-7C3AED?style=flat-square"></a>
</p>

<p align="center">
  <a href="https://trumpx803.com/">中文首页</a> ·
  <a href="https://trumpx803.com/en/">English</a> ·
  <a href="https://trumpx803.com/archive">文章与搜索</a> ·
  <a href="https://trumpx803.com/about">关于我</a> ·
  <a href="https://trumpx803.com/rss.xml">中文 RSS</a> ·
  <a href="https://trumpx803.com/en/rss.xml">English RSS</a>
</p>

<p align="center">
  <a href="https://trumpx803.com/"><img src="docs/assets/images/desk.png" width="480" alt="戴墨镜的金毛坐在桌后敲键盘，紫色雷鸟站在一旁。"></a>
</p>

我把做项目和学习时记下的东西放在「笔记」里，想起什么好玩的就写进「生活趣事」。第一篇写的是这个博客怎么上线的。 [把博客丢上 GitHub Pages](https://trumpx803.com/github-pages) · [Read in English](https://trumpx803.com/en/github-pages)

## 仓库导览

| 想做什么 | 从这里开始 |
| --- | --- |
| 写文章、补译文 | [中文稿](posts/) · [英文稿](posts/en/) |
| 换封面、插画或图标 | [文章封面](docs/covers/) · [站点插画与图标](docs/assets/images/) |
| 调整页面、文案和交互 | [页面模板](tools/templates/) · [双语文案](tools/labels.py) · [样式](docs/assets/css/) · [脚本](docs/assets/js/) |
| 生成网页、海报和订阅 | [构建入口](tools/refresh.py) · [分享图](tools/cards.py) · [RSS 与站点地图](tools/feeds.py) |
| 查看发布内容 | [静态站点](docs/) · [英文站](docs/en/) |
| 调试文章统计 | [Pages Functions 接口](backend/functions/api/stats.ts) · [D1 表结构与计数规则](backend/migrations/0001_stats.sql) |

## 本地预览

直接打开 [docs/index.html](docs/index.html) 可以浏览已生成的页面。要修改文章或模板，在仓库根目录运行以下命令。构建脚本使用 Python 3.10+，生成分享图片需要 Windows 上的微软雅黑、Georgia 和 Arial 字体。

```powershell
python -m pip install -r tools/requirements.txt
python -B tools/refresh.py --preview
```

预览会在仓库旁生成独立目录，终端会打印首页路径。也可以用 `python -B tools/refresh.py --preview ../draft.md` 单独预览一篇草稿。

### 点赞和阅读量

文章在前台连续显示 10 秒后计一次阅读，同一浏览器按北京时间每天每篇最多一次。中英文共用阅读量和点赞状态。Cloudflare Pages 通过 `/api/stats` 读写 D1，`docs/` 可用于纯静态浏览。

浏览器为每篇文章保存一个随机标识，用于阅读去重和取消点赞。D1 用 IP 地址的摘要限制写入频率，后续写入会分批清理闲置超过 5 分钟的限流记录。

安装好 Python 依赖和 Node.js 24 后，进入 [backend](backend/) 启动 Cloudflare 本地预览。

```powershell
cd backend
npm ci
npm run dev
```

打开 [本机中文文章](http://127.0.0.1:8788/github-pages) 或 [English](http://127.0.0.1:8788/en/github-pages)。首次启动按提示确认本地迁移。Wrangler 使用本地 D1，数据保存在 `backend/.wrangler/`。用 `npm run check` 重新构建并检查 TypeScript 类型。

构建命令 `python -B tools/refresh.py --pages` 从仓库根目录运行，在 `backend/dist/` 生成带统计功能的站点和文章清单。只有 `/api/stats` 进入 Pages Functions。[Wrangler 配置](backend/wrangler.jsonc) 中的 `DB` 绑定用于 D1。生产环境与本地预览分别存储数据。

只用 Python 也可以在仓库根目录运行 `python -B tools/preview_stats.py`。该预览独立使用 `../blog-stats.sqlite3`。

## 写文章与发布

1. 参考[中文建站笔记](posts/github-pages.md)，在 `posts/` 新建 Markdown 文件。文件名会成为文章网址的一部分。
2. 将封面放进 `docs/covers/`。文首的 `cover` 填站点相对路径，例如 `covers/github-pages.webp`，`cover_alt` 填图片描述。
3. 有译文时，在 `posts/en/` 新建同名文件，沿用相同的小节标识和封面，补上英文图片描述及校对日期。[英文稿示例](posts/en/github-pages.md)
4. 预览满意后运行 `python -B tools/refresh.py`。检查 `git status`，将定稿、封面、`posts/.gitignore` 和 `docs/` 中的生成结果一起提交。

### 专栏

专栏是静态页面，日常维护不用改代码。在仓库根目录的 `series.json` 中按展示顺序登记系列，`slug` 是链接里使用的系列标识，`name` 和 `name_en` 分别是中英文显示名。

```json
[
  {"slug": "web-basics", "name": "Web 基础", "name_en": "Web Basics"},
  {"slug": "writing-club", "name": "写作俱乐部", "name_en": "Writing Club"}
]
```

在中文稿的 YAML 头部加一行可选的 `series`，值填 `series.json` 里的 `slug`，这篇稿子就归入这个专栏。改 `series` 可以移动到别的专栏，删掉这一行就移出。改 `series.json` 的 `name` 或 `name_en` 即可修改显示名称，`slug` 和链接保持稳定。如果要改系列标识，需同时修改 `series.json` 的 `slug` 和该系列所有稿件的 `series`。`category` 仍按原来的「笔记」「生活趣事」填写。没有系列时 `series.json` 保持空数组 `[]`，专栏目录显示空状态。

```yaml
---
title: 第一课
description: 一篇新专栏文章
date: 2026-12-30
category: 笔记
series: web-basics
tags: [建站]
---
```

英文稿不要写 `series`，它会继承同名中文稿的归属，英文专栏只统计已有译文的文章。预览时仍把草稿放在仓库外，可同时预览同名中英文草稿。

```powershell
python -B tools/refresh.py --preview ../next.md
python -B tools/refresh.py --preview ../next.md --preview-en ../en/next.md
```

**Cloudflare Pages** 从 `backend/` 执行 `npm run deploy`，会先构建并检查类型，再将静态站与 Functions 一起发布到 `trumpx-blog`。首次发布前需要登录 Wrangler，绑定正式 D1 数据库。有新增迁移时，先运行 `npx wrangler d1 migrations apply DB --remote`。域名使用 [trumpx803.com](https://trumpx803.com/)。

---

<p align="center">© 2026 Trump X. · <a href="COPYRIGHT.md">All Rights Reserved</a> · <a href="docs/assets/fonts/DM-Serif-Text-OFL.txt">DM Serif Text 字体许可</a></p>
