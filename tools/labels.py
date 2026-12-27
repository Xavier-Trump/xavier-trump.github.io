"""Shared template and interaction labels, paired as Chinese and English."""
from types import SimpleNamespace

from feeds import EN_DESCRIPTION, SITE_DESCRIPTION

CATEGORIES = {'笔记': 'Notes', '生活趣事': 'Life'}
TAGS = {'建站': 'Site setup', 'GitHub Pages': 'GitHub Pages'}

LABELS = {
    'intro': (SITE_DESCRIPTION, EN_DESCRIPTION),
    'navigation': ('主导航', 'Main navigation'),
    'home': ('首页', 'Home'),
    'posts': ('文章', 'Posts'),
    'about': ('关于', 'About'),
    'switch': ('切换到英文 / Switch to English', '切换到中文'),
    'dark': ('深色模式', 'Dark mode'),
    'toggle': ('切换明暗主题', 'Toggle light and dark modes'),
    'copyright': ('版权声明', 'Copyright notice'),
    'sitemap': ('网站地图', 'Sitemap'),
    'source': ('本站源码', 'Source code'),
    'subscribe': ('订阅博客', 'Subscribe by RSS'),
    'close': ('关闭', 'Close'),
    'rss_help': ('把下面的地址添加到 RSS 阅读器，就能收到新文章。', 'Add this address to your RSS reader to get new posts.'),
    'feed_url': ('订阅地址', 'Feed URL'),
    'copy_url': ('复制地址', 'Copy URL'),
    'open_feed': ('打开 RSS 文件', 'Open RSS feed'),
    'copied': ('已复制', 'Copied'),
    'manual_copy': ('复制失败，请手动复制', 'Copy failed. Please copy the link manually.'),
    'greeting': ('嗨，我是', 'Hi, I’m'),
    'desk': ('戴墨镜的金毛在贴着黄星星的电脑前敲键盘，桌边站着一只紫色雷鸟。', 'A golden retriever in sunglasses types on a laptop with a yellow star sticker. A purple thunderbird stands beside it.'),
    'latest': ('最新文章', 'Latest posts'),
    'filter': ('按分类筛选', 'Filter by category'),
    'all': ('全部', 'All'),
    'pinned': ('置顶', 'Pinned'),
    'empty': ('这栏暂时还没内容。', 'Nothing here yet.'),
    'about_title': ('关于我', 'About me'),
    'about_intro': ('关于 Trump X. 和这个静态博客。', 'About Trump X. and this blog.'),
    'welcome': ('嗨，我是 Trump X.，欢迎来坐坐。', 'Hi, I’m Trump X. Thanks for stopping by.'),
    'sections': ('这里分了两块：「笔记」放以后还会翻出来的做法，「生活趣事」留给值得记一笔的日常。', 'I keep things I’ll want to look up again in Notes. Life is for everyday moments worth writing down.'),
    'first': ('第一篇笔记写的是', ' My first post covers '),
    'first_link': ('这站怎么在 GitHub Pages 上落地的', 'how I set up this blog on GitHub Pages'),
    'period': ('。', '.'),
    'companions': ('首页那只戴墨镜的金毛和桌边的紫色雷鸟，算得上是这儿的两位常驻搭档。', 'The golden retriever in sunglasses and the purple thunderbird you saw on the home page are regulars around here.'),
    'friends': ('友情链接', 'Friends'),
    'archive': ('文章归档', 'Archive'),
    'archive_intro': ('按年份浏览文章，搜索标题、正文和标签。', 'Browse by year or search titles, text, and tags.'),
    'search': ('搜索文章', 'Search posts'),
    'placeholder': ('搜索标题、正文或标签', 'Search titles, text, or tags'),
    'clear': ('清空', 'Clear'),
    'tag_filter': ('按标签筛选', 'Filter by tag'),
    'one': ('找到 {count} 篇文章。', '{count} post found.'),
    'many': ('找到 {count} 篇文章。', '{count} posts found.'),
    'none': ('没有找到符合条件的文章。', 'No matching posts.'),
    'contents': ('本文目录', 'On this page'),
    'toc': ('文章目录', 'Table of contents'),
    'top': ('回到顶部 ↑', 'Back to top ↑'),
    'back': ('← 全部文章', '← All posts'),
    'stale': ('这篇笔记已有半年多没更新，部分操作步骤可能随软件版本发生变化。', 'This note is over six months old. Some steps may have changed in newer versions.'),
    'updated': ('最后更新', 'Last updated'),
    'copy': ('复制链接', 'Copy link'),
    'article_url': ('文章地址', 'Post URL'),
    'related': ('相关文章', 'Related posts'),
    'poster': ('分享海报', 'Share poster'),
    'poster_alt': ('文章海报，含扫码阅读原文的二维码', 'Post poster with a QR code linking to the article'),
    'save': ('保存海报', 'Save poster'),
}


def labels(english):
    return SimpleNamespace(**{key: en if english else zh for key, (zh, en) in LABELS.items()})


def date_label(day, *, english, short=False):
    if not english:
        return day.strftime('%m-%d') if short else day.date().isoformat()
    month = 'Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec'.split()[day.month - 1]
    return f'{month} {day.day}' if short else f'{month} {day.day}, {day.year}'
