---
title: How I Set Up My Blog on GitHub Pages
description: Here’s how I got this site up and running, from creating the repository to publishing my first page.
source_updated: 2026-12-27
reviewed: 2026-12-27
---

This blog starts with `index.html`. Visit [xavier-trump.github.io](https://xavier-trump.github.io/) and GitHub Pages serves that file. Click a post and you’re opening another HTML page.

## Name the repo {#repo}

The repository name determines your URL. Create a public repository on GitHub and name it `username.github.io`. If you sign in as `octocat`, for example, name it `octocat.github.io` and your site will be at `https://octocat.github.io/`. Use your GitHub username here, even if your profile shows a different display name.

## Add index.html {#publish}

First, create an `index.html` file in the root of the repository and put `<h1>你好，世界！</h1>` in it as a test. After you push it to the `main` branch, open **Settings → Pages** in the repository:

1. Under **Build and deployment**, set the source to **Deploy from a branch**.
2. Select `main` as the branch and `/(root)` as the folder, then save.
3. Go to **Actions** and keep an eye on the deployment until it finishes. Then head back to the Pages settings and click **Visit site** to see if it loads.

## Write a post {#write}

When I first set up this blog, I kept each post in the same folder as the home page. To add another, I’d copy an existing post, save it as `next.html`, and change the page title, summary, date, category, and body. Then I’d duplicate a `class="post"` link on the home page, point its `href` at `next.html`, and update the text.

The home page builds its filters from the categories in those links. After publishing, I’d click the new post’s category, open the post, and read it through. That was my final check.
