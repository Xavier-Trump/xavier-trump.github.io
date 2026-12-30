"""Read article sources and build stable, shareable section links."""
from dataclasses import dataclass
from datetime import date, datetime
import json
from pathlib import Path
import re
from urllib.parse import quote, unquote, urlsplit

from bs4 import BeautifulSoup
from markupsafe import Markup
import mistune
import yaml

from feeds import Post, TIMEZONE, cover_path, public_url
from labels import CATEGORIES, TAGS

MARKDOWN = mistune.create_markdown(escape=True, plugins=['table', 'strikethrough'])
RESERVED_IDS = {'top', 'chapters', 'theme', 'language', 'toc-toggle', 'reading-progress', 'reading-stats',
                'stale-note', 'poster', 'poster-heading', 'subscribe', 'subscribe-heading'}
RESERVED_SLUGS = {'index', 'archive', 'about', 'columns', '404', 'en', 'api', 'assets', 'covers'}


@dataclass(frozen=True)
class Article(Post):
    slug: str
    cover_alt: str
    tags: tuple[str, ...]
    pinned: bool
    html: Markup
    headings: list[tuple[str, str]]
    text: str
    series: str | None = None

    @property
    def href(self):
        return f'{quote(self.slug)}.html'


def card_name(slug):
    # The site's own social preview already uses blog-card.png.
    return f'{slug}.html-card.png' if slug.lower() == 'blog' else f'{slug}-card.png'


def article_date(value):
    day = date.fromisoformat(str(value))
    return datetime.combine(day, datetime.min.time(), tzinfo=TIMEZONE)


def render_markdown(body, *, originals=None, translated=None):
    soup = BeautifulSoup(MARKDOWN(body), 'html.parser')
    if soup.find('h1'):
        raise ValueError('标题由 title 生成，正文请从 ## 开始')
    headings = []
    used = RESERVED_IDS.copy()
    for heading in soup.find_all('h2'):
        label = heading.get_text().strip()
        explicit = re.search(r'\s+\{#([\w.-]+)\}$', label)
        if explicit:
            label = label[:explicit.start()].strip()
            anchor = explicit[1]
            if anchor in used:
                raise ValueError(f'章节锚点冲突：{anchor}')
        else:
            base = re.sub(r'[^\w-]+', '-', label.lower()).strip('-') or 'section'
            anchor = base
            counter = 1
            while anchor in used:
                counter += 1
                anchor = f'{base}-{counter}'
        if not label:
            raise ValueError('二级标题不能为空')
        used.add(anchor)
        heading['id'] = anchor
        link = soup.new_tag('a', href=f'#{anchor}')
        link.string = label
        heading.clear()
        heading.append(link)
        headings.append((anchor, label))
    # Convert cross-post Markdown links into their public HTML destinations.
    for link in soup.select('a[href]'):
        target = urlsplit(link['href'])
        if target.scheme or target.netloc or not target.path:
            continue
        path = target.path
        if path.endswith('.md'):
            path = path[:-3] + '.html'
        if translated is not None:
            filename = unquote(path).removeprefix('./').removeprefix('../').removeprefix('/')
            if filename in originals or filename in {'index.html', 'archive.html', 'about.html'}:
                path = quote(filename)
                if filename in originals and filename not in translated:
                    path = '../' + path
                    link.append(' (Chinese only)')
        link['href'] = target._replace(path=path).geturl()
    if translated is not None:
        for image in soup.select('img[src]'):
            src = urlsplit(image['src'])
            if not src.scheme and not src.netloc and not src.path.startswith(('/', '../')):
                image['src'] = '../' + image['src']
    return Markup(str(soup).strip()), headings, soup.get_text(' ', strip=True)


def read_source(path: Path, *, preview=False):
    slug = path.stem
    if not re.fullmatch(r'[\w-]+', slug) or slug.lower() in RESERVED_SLUGS:
        raise ValueError('文件名请用中英文、数字、短横线或下划线，并避开保留页面和目录')
    source = path.read_text(encoding='utf-8-sig')
    match = re.fullmatch(r'---\n(.*?)\n---[ \t]*\n(.*)', source, flags=re.DOTALL)
    if not match:
        raise ValueError('文首需要用两行 --- 包围的 YAML 信息')
    fields = yaml.safe_load(match[1])
    if not isinstance(fields, dict):
        raise ValueError('文首需要 YAML 键值对')
    for key in ('draft', 'pinned'):
        if not isinstance(fields.get(key, False), bool):
            raise ValueError(f'{key} 只能填 true 或 false')
    if fields.get('draft') and not preview:
        return None
    for key in ('title', 'description'):
        if not isinstance(fields.get(key), str) or not fields[key].strip():
            raise ValueError(f'请填写 {key}')
    if not match[2].strip():
        raise ValueError('正文不能为空')
    return fields, match[2]


def cover_alt(fields, cover):
    alt = fields.get('cover_alt', '')
    if not isinstance(alt, str) or (cover and not alt.strip()):
        raise ValueError('请用 cover_alt 描述封面')
    if not cover and alt:
        raise ValueError('填写 cover_alt 前请先在中文稿设置 cover')
    return alt.strip()


def read_article(path: Path, *, preview=False):
    source = read_source(path, preview=preview)
    if source is None:
        return None
    fields, body = source
    slug = path.stem
    cover = cover_path(fields.get('cover'))
    if not isinstance(fields.get('category'), str) or not fields['category'].strip():
        raise ValueError('请填写 category')
    series = None
    if 'series' in fields:
        if not isinstance(fields['series'], str) or not fields['series'].strip():
            raise ValueError('series 应为非空字符串')
        series = fields['series'].strip()
    tags = fields.get('tags', [])
    if not isinstance(tags, list) or not all(isinstance(t, str) and t.strip() for t in tags):
        raise ValueError('tags 应为非空字符串组成的列表')
    published = article_date(fields.get('date'))
    updated = article_date(fields['updated']) if 'updated' in fields else None
    if updated and updated < published:
        raise ValueError('更新日期早于发表日期')
    html, headings, text = render_markdown(body)
    return Article(
        cover=cover, cover_alt=cover_alt(fields, cover),
        slug=slug, url=public_url(quote(slug) + '.html'), title=fields['title'].strip(),
        summary=fields['description'].strip(), category=fields['category'].strip(),
        published=published, updated=updated, pinned=fields.get('pinned', False),
        tags=tuple(dict.fromkeys(t.strip() for t in tags)), html=html, headings=headings, text=text,
        series=series,
    )


def published_articles(root: Path, draft: Path | None):
    directory = root / 'posts'
    if not directory.is_dir():
        raise ValueError('找不到 posts 源文件目录')
    paths = {p.stem: p for p in sorted(directory.glob('*.md'))}
    if draft:
        paths[draft.stem] = draft
    posts = []
    for path in paths.values():
        try:
            post = read_article(path, preview=path == draft)
        except (ValueError, yaml.YAMLError) as error:
            raise ValueError(f'{path.name}：{error}') from error
        if post:
            posts.append(post)
    posts.sort(key=lambda post: post.url)
    return sorted(posts, key=lambda post: post.published, reverse=True)


def translations(root: Path, posts: list[Article], draft: Path | None = None):
    directory = root / 'posts' / 'en'
    originals = {f'{post.slug}.html' for post in posts}
    if draft and f'{draft.stem}.html' not in originals:
        raise ValueError('预览英文稿需要同名中文原文')
    # Resolve the full set before rendering, including links to later articles.
    sources = []
    for post in posts:
        path = draft if draft and post.slug == draft.stem else directory / f'{post.slug}.md'
        if not path.exists() and path != draft:
            continue
        try:
            source = read_source(path, preview=path == draft)
        except (ValueError, yaml.YAMLError) as error:
            raise ValueError(f'en/{path.name}：{error}') from error
        if source:
            sources.append((post, source))

    translated = {f'{post.slug}.html' for post, _ in sources}
    result = []
    for post, (fields, body) in sources:
        try:
            if 'cover' in fields:
                raise ValueError('英文稿沿用中文封面，只需填写 cover_alt')
            if 'series' in fields:
                raise ValueError('英文稿的 series 由中文稿继承，请不要填写')
            alt = cover_alt(fields, post.cover)
            revision = article_date(fields['source_updated'])
            reviewed = article_date(fields['reviewed'])
            if not post.published <= revision <= post.modified or reviewed < revision:
                raise ValueError('请核对 source_updated 和 reviewed 日期')
            html, headings, text = render_markdown(body, originals=originals, translated=translated)
        except (KeyError, ValueError) as error:
            raise ValueError(f'en/{post.slug}.md：{error}') from error
        result.append(Article(
            cover=post.cover, cover_alt=alt,
            slug=post.slug, url=public_url('en/' + post.href), title=fields['title'].strip(),
            summary=fields['description'].strip(), category=CATEGORIES.get(post.category, post.category),
            published=post.published, updated=revision, pinned=post.pinned,
            tags=tuple(TAGS.get(tag, tag) for tag in post.tags), html=html, headings=headings, text=text,
            series=post.series,
        ))
    return result


def read_friends(path: Path):
    if not path.exists():
        return []
    friends = json.loads(path.read_text(encoding='utf-8-sig'))
    if not isinstance(friends, list):
        raise ValueError('friends.json 应为列表')
    for friend in friends:
        if not isinstance(friend, dict) or not isinstance(friend.get('url'), str):
            raise ValueError('友链缺少 url')
        url = urlsplit(friend['url'])
        if url.scheme not in {'http', 'https'} or not url.hostname:
            raise ValueError('友链需要完整的 HTTP 或 HTTPS 网址')
        if not isinstance(friend.get('name'), str) or not friend['name'].strip():
            raise ValueError('友链缺少名称')
    return friends
