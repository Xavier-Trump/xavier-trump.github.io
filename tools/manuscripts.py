"""Read article sources and build stable, shareable section links."""
from dataclasses import dataclass
from datetime import date, datetime
import json
from pathlib import Path
import re
from urllib.parse import quote, urlsplit

from bs4 import BeautifulSoup
from markupsafe import Markup
import mistune
import yaml

from feeds import Post, SITE_URL, TIMEZONE

MARKDOWN = mistune.create_markdown(escape=True, plugins=['table', 'strikethrough'])
RESERVED_IDS = {'top', 'chapters', 'theme', 'toc-toggle', 'reading-progress', 'reading-stats',
                'stale-note', 'poster', 'poster-heading', 'subscribe', 'subscribe-heading'}


@dataclass(frozen=True)
class Article(Post):
    slug: str
    tags: tuple[str, ...]
    pinned: bool
    html: Markup
    headings: list[tuple[str, str]]
    text: str

    @property
    def href(self):
        return f'{quote(self.slug)}.html'


def card_name(slug):
    # The site's own social preview already uses blog-card.png.
    return f'{slug}.html-card.png' if slug.lower() == 'blog' else f'{slug}-card.png'


def article_date(value):
    day = date.fromisoformat(str(value))
    return datetime.combine(day, datetime.min.time(), tzinfo=TIMEZONE)


def render_markdown(body):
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
        if not target.scheme and not target.netloc and target.path.endswith('.md'):
            link['href'] = target._replace(path=target.path[:-3] + '.html').geturl()
    return Markup(str(soup).strip()), headings, soup.get_text(' ', strip=True)


def read_article(path: Path, *, preview=False):
    slug = path.stem
    if not re.fullmatch(r'[\w-]+', slug) or slug.lower() in {'archive', 'about', 'index'}:
        raise ValueError('文件名请用中英文、数字、短横线或下划线，并避开已有页面')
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
    for key in ('title', 'description', 'category'):
        if not isinstance(fields.get(key), str) or not fields[key].strip():
            raise ValueError(f'请填写 {key}')
    tags = fields.get('tags', [])
    if not isinstance(tags, list) or not all(isinstance(t, str) and t.strip() for t in tags):
        raise ValueError('tags 应为非空字符串组成的列表')
    published = article_date(fields.get('date'))
    updated = article_date(fields['updated']) if 'updated' in fields else None
    if updated and updated < published:
        raise ValueError('更新日期早于发表日期')
    if not match[2].strip():
        raise ValueError('正文不能为空')
    html, headings, text = render_markdown(match[2])
    return Article(
        slug=slug, url=SITE_URL + quote(slug) + '.html', title=fields['title'].strip(),
        summary=fields['description'].strip(), category=fields['category'].strip(),
        published=published, updated=updated, pinned=fields.get('pinned', False),
        tags=tuple(dict.fromkeys(t.strip() for t in tags)), html=html, headings=headings, text=text,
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
