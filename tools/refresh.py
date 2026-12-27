"""Refresh static publication files on Windows with python -B tools/refresh.py."""
from html import escape
from pathlib import Path
import re
from urllib.parse import quote, unquote, urlsplit

from bs4 import BeautifulSoup

from cards import card, poster
from feeds import SITE_TITLE, SITE_URL, build_feeds, load_posts, write_outputs

ROOT = Path(__file__).resolve().parents[1]
START = '<!-- Social metadata -->'
END = '<!-- End social metadata -->'


def page_bytes(path, canonical, image, post=None):
    source = path.read_text(encoding='utf-8')
    page = BeautifulSoup(source, 'html.parser')
    title = escape(post.title if post else page.title.get_text(strip=True))
    summary = escape(page.select_one('meta[name="description"]')['content'])
    kind = 'article' if post else 'website'
    metadata = [
        f'<link rel="canonical" href="{canonical}">',
        f'<meta property="og:type" content="{kind}">',
        f'<meta property="og:site_name" content="{SITE_TITLE}">',
        f'<meta property="og:url" content="{canonical}">',
        f'<meta property="og:title" content="{title}">',
        f'<meta property="og:description" content="{summary}">',
        f'<meta property="og:image" content="{image}">',
        '<meta property="og:image:width" content="1200">',
        '<meta property="og:image:height" content="630">',
        '<meta name="twitter:card" content="summary_large_image">',
        f'<meta name="twitter:title" content="{title}">',
        f'<meta name="twitter:description" content="{summary}">',
        f'<meta name="twitter:image" content="{image}">',
    ]
    if post:
        metadata += [
            f'<meta property="article:published_time" content="{post.published.isoformat()}">',
            f'<meta property="article:modified_time" content="{post.modified.isoformat()}">',
        ]
        # Keep all three poster links in sync when copying an existing post.
        poster_url = quote(path.stem) + '-poster.png'
        source, replaced = re.subn(r'((?:href|src)=")[^"]+-poster\.png"',
                                   lambda match: match[1] + poster_url + '"', source)
        if replaced != 3:
            raise ValueError(f'{path.name} 缺少海报入口、预览或下载链接')
    if source.count(START) != 1 or source.count(END) != 1:
        raise ValueError(f'{path.name} 缺少唯一的分享元数据标记')
    before, rest = source.split(START)
    _, after = rest.split(END)
    return (before + '\n  '.join([START, *metadata, END]) + after).encode('utf-8')


def refresh():
    posts = load_posts(ROOT)
    outputs = build_feeds(ROOT, posts)
    outputs['blog-card.png'] = card()
    for filename in ('index.html', 'about.html'):
        canonical = SITE_URL if filename == 'index.html' else SITE_URL + filename
        outputs[filename] = page_bytes(ROOT / filename, canonical, SITE_URL + 'blog-card.png')
    for post in posts:
        path = ROOT / unquote(urlsplit(post.url).path.lstrip('/'))
        image = path.stem + '-card.png'
        if image.lower() == 'blog-card.png':
            image = 'blog.html-card.png'
        outputs[image] = card(post)
        outputs[path.stem + '-poster.png'] = poster(post)
        outputs[path.name] = page_bytes(path, post.url, SITE_URL + quote(image), post)
    write_outputs(ROOT, outputs)
    print(f'已更新 {len(posts)} 篇文章的分享素材、订阅源及网站地图。')


if __name__ == '__main__':
    refresh()
