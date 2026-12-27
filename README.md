<h1 align="center">Trump X.'s Blog</h1>

<p align="center"><b>随手发点想发的东西。</b></p>

<p align="center">
  <a href="docs/index.html"><img alt="HTML5" src="https://img.shields.io/badge/HTML-5-E34F26?style=flat-square&amp;logo=html5&amp;logoColor=white"></a>
  <a href="docs/assets/css/style.css"><img alt="CSS3" src="https://img.shields.io/badge/CSS-3-1572B6?style=flat-square&amp;logo=css&amp;logoColor=white"></a>
  <a href="docs/assets/js/"><img alt="JavaScript" src="https://img.shields.io/badge/JavaScript-ES6%2B-F7DF1E?style=flat-square&amp;logo=javascript&amp;logoColor=white"></a>
  <a href="tools/refresh.py"><img alt="Python" src="https://img.shields.io/badge/Python-3.10%2B-3776AB?style=flat-square&amp;logo=python&amp;logoColor=white"></a>
  <a href="https://xavier-trump.github.io/"><img alt="GitHub Pages" src="https://img.shields.io/badge/GitHub-Pages-222222?style=flat-square&amp;logo=github&amp;logoColor=white"></a>
  <a href="COPYRIGHT.md"><img alt="Copyright All Rights Reserved" src="https://img.shields.io/badge/Copyright-All%20Rights%20Reserved-7C3AED?style=flat-square"></a>
</p>

<p align="center">
  <a href="https://xavier-trump.github.io/">中文首页</a> ·
  <a href="https://xavier-trump.github.io/en/">English</a> ·
  <a href="https://xavier-trump.github.io/archive.html">文章与搜索</a> ·
  <a href="https://xavier-trump.github.io/about.html">关于我</a> ·
  <a href="https://xavier-trump.github.io/rss.xml">中文 RSS</a> ·
  <a href="https://xavier-trump.github.io/en/rss.xml">English RSS</a>
</p>

<p align="center">
  <a href="https://xavier-trump.github.io/"><img src="docs/assets/images/desk.png" width="480" alt="戴墨镜的金毛坐在桌后敲键盘，紫色雷鸟站在一旁。"></a>
</p>

我把做项目和学习时记下的东西放在「笔记」里，想起什么好玩的就写进「生活趣事」。第一篇写的是这个博客怎么上线的。 [把博客丢上 GitHub Pages](https://xavier-trump.github.io/github-pages.html) · [Read in English](https://xavier-trump.github.io/en/github-pages.html)

## 仓库导览

| 想做什么 | 从这里开始 |
| --- | --- |
| 写文章、补译文 | [中文稿](posts/) · [英文稿](posts/en/) |
| 换封面、插画或图标 | [文章封面](docs/covers/) · [站点插画与图标](docs/assets/images/) |
| 调整页面、文案和交互 | [页面模板](tools/templates/) · [双语文案](tools/labels.py) · [样式](docs/assets/css/) · [脚本](docs/assets/js/) |
| 生成网页、海报和订阅 | [构建入口](tools/refresh.py) · [分享图](tools/cards.py) · [RSS 与站点地图](tools/feeds.py) |
| 查看发布内容 | [静态站点](docs/) · [英文站](docs/en/) |

## 本地预览

直接打开 [docs/index.html](docs/index.html) 可以浏览已生成的页面。要修改文章或模板，在仓库根目录运行以下命令。构建脚本使用 Python 3.10+，生成分享图片需要 Windows 上的微软雅黑、Georgia 和 Arial 字体。

```powershell
python -m pip install -r tools/requirements.txt
python -B tools/refresh.py --preview
```

预览会在仓库旁生成独立目录，终端会打印首页路径。也可以用 `python -B tools/refresh.py --preview ../draft.md` 单独预览一篇草稿。

**点赞和阅读量** 目前仅供本机预览。运行 `python -B tools/preview_stats.py`，打开终端给出的地址。文章在前台连续显示 10 秒后计一次阅读，同一浏览器每天每篇最多一次。中英文共用阅读量和点赞状态，数据保存在仓库外的 `../blog-stats.sqlite3`。

## 写文章与发布

1. 参考[中文建站笔记](posts/github-pages.md)，在 `posts/` 新建 Markdown 文件。文件名会成为文章网址的一部分。
2. 将封面放进 `docs/covers/`。文首的 `cover` 填站点相对路径，例如 `covers/github-pages.webp`，`cover_alt` 填图片描述。
3. 有译文时，在 `posts/en/` 新建同名文件，沿用相同的小节标识和封面，补上英文图片描述及校对日期。[英文稿示例](posts/en/github-pages.md)
4. 预览满意后运行 `python -B tools/refresh.py`。检查 `git status`，将定稿、封面、`posts/.gitignore` 和 `docs/` 中的生成结果一起提交。

**GitHub Pages** 在 Settings → Pages 中选择 `Deploy from a branch`，发布分支选 `main`，目录选 `/docs`。切换到这套目录结构时需要同步调整该设置。发布后，`docs/github-pages.html` 对应 [github-pages.html](https://xavier-trump.github.io/github-pages.html)。

---

<p align="center">© 2026 Trump X. · <a href="COPYRIGHT.md">All Rights Reserved</a> · <a href="docs/assets/fonts/DM-Serif-Text-OFL.txt">DM Serif Text 字体许可</a></p>
