---
title: 把博客丢上 GitHub Pages
description: 推上一行 HTML，等那句「你好，世界！」出现在浏览器里。
date: 2026-12-27
updated: 2026-12-27
category: 笔记
tags: [GitHub Pages, 建站]
cover: covers/github-pages.webp
cover_alt: 金毛坐在山坡上，望着紫色雷鸟和一架贴着黄星的纸飞机飞向蓝天。
---

首页就是 `index.html`。最早我把它放在 GitHub Pages 上，地址是 [xavier-trump.github.io](https://xavier-trump.github.io/)。后来给博客买了个域名，叫 [trumpx803.com](https://trumpx803.com/)。点进文章，还是跳到另一个 HTML 页面。

## 仓库名决定网址 {#repo}

在 GitHub 上建一个公开仓库，名字填 `用户名.github.io`。比如账号是 `octocat`，仓库就叫 `octocat.github.io`，地址是 [https://octocat.github.io/](https://octocat.github.io/)。这里要填的是登录名，别填成了主页上的昵称。

## 把首页放到根目录 {#publish}

先在根目录建个 `index.html`，塞一句 `<h1>你好，世界！</h1>` 探探路。推到 `main` 分支后，打开仓库的 **Settings → Pages**。

1. 在 **Build and deployment** 里选 **Deploy from a branch**。
2. 分支选 `main`，目录选 `/(root)`，保存。
3. 去 **Actions** 盯一眼。等部署跑完，再回 **Pages** 点 **Visit site**，看看那句「你好，世界！」出来没。

## 再写一篇文章 {#write}

最开始，文章和首页就放在同一个目录里。要发新篇，我就拷一份现有文章，另存为 `next.html`，换掉标题、摘要、日期、分类和正文。再去首页复制一条 `class="post"` 的链接，把 `href` 改成 `next.html`，顺手把文案也改了。

现在省事多了。我在 `posts/` 里写好 Markdown，配上封面，跑一遍 `python tools/refresh.py`，文章页和首页列表就都有了。推上去以后，点一下首页的分类，再进正文扫一眼，能正常显示就齐活了。
