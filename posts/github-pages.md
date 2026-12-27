---
title: 把博客安在 GitHub Pages 上
description: 从建仓库到第一次上线，把这站跑通的过程记下来。
date: 2026-12-27
updated: 2026-12-27
category: 笔记
tags: [GitHub Pages, 建站]
---

这站的首页就是 `index.html`。访问 [xavier-trump.github.io](https://xavier-trump.github.io/) 时，GitHub Pages 会直接把这份文件送过来；点进具体文章，其实就是切到另一个 HTML 页面。

## 仓库名决定网址 {#repo}

在 GitHub 上建一个公开仓库，名字填 `用户名.github.io`。比如账号是 `octocat`，仓库就叫 `octocat.github.io`，主页地址是 `https://octocat.github.io/`。注意这里得填登录名，和显示昵称不是一回事。

## 把首页放到根目录 {#publish}

在仓库根目录先建个 `index.html`，塞一句 `<h1>你好，世界！</h1>` 用来探路。推到 `main` 分支后，打开仓库的 **Settings → Pages**：

1. 在 **Build and deployment** 里，把来源选成 **Deploy from a branch**。
2. 分支选 `main`，目录选 `/(root)`，保存。
3. 去 **Actions** 里盯着部署跑完，再回 Pages 设置页点 **Visit site** 看看能不能打开。

## 再写一篇文章 {#write}

这站的文章和首页平级放在同一层。要发新篇时，直接拷一份现有文章另存为 `next.html`，把页签标题、摘要、日期、分类和正文换掉；再到首页的文章列表里复制一条 `class="post"` 的链接，把 `href` 改成 `next.html`，顺手更新文案就行。

首页会自动按链接里的分类生成筛选按钮。发完之后，点一下新文章的分类、再进正文读一遍，整条链路就算走通了。
