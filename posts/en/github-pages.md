---
title: Putting My Blog on GitHub Pages
description: How I got my blog online, starting with “Hello, world!”
source_updated: 2026-12-27
reviewed: 2026-12-27
cover_alt: A golden retriever on a hillside watches a purple thunderbird fly alongside a paper plane with a yellow star.
---

The home page is just `index.html`. I first put it on GitHub Pages at [xavier-trump.github.io](https://xavier-trump.github.io/). Later I bought the blog its own domain, [trumpx803.com](https://trumpx803.com/). Clicking a post still takes you to another HTML page.

## The repo name sets the URL {#repo}

Create a public repository on GitHub and call it `username.github.io`. If you sign in as `octocat`, for instance, your repo is `octocat.github.io` and your site lives at [https://octocat.github.io/](https://octocat.github.io/). Use the username you sign in with here. The name on your profile can be different.

## Put index.html in the root {#publish}

Create `index.html` in the root of the repo and put `<h1>Hello, world!</h1>` in it to try things out. Push it to `main`, then open **Settings → Pages** in the repo.

1. Under **Build and deployment**, choose **Deploy from a branch**.
2. Pick `main` for the branch and `/(root)` for the folder, then save.
3. Keep an eye on **Actions**. Once the deployment finishes, go back to **Pages** and click **Visit site**. See that “Hello, world!”?

## Write another post {#write}

At first I kept all my posts in the same folder as the home page. I’d copy an old post, save it as `next.html` and swap out the title, summary, date, category and text. Then I’d copy a `class="post"` link on the home page, change its `href` to `next.html` and update the wording.

These days I write a Markdown file in `posts/`, pick a cover image and run `python tools/refresh.py`. That gives me the post and its spot on the home page. Once it’s live, I click its category, open the post and give it a quick skim. If it looks right, I’m done.
