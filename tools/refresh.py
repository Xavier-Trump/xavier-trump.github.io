"""Build GitHub Pages, a Cloudflare Pages bundle, or an isolated draft preview."""
import argparse
from functools import partial
import json
from pathlib import Path
import subprocess
import tempfile
from urllib.parse import quote

from jinja2 import Environment, FileSystemLoader, StrictUndefined

from cards import card, poster
from feeds import ROOT, SITE_DIR, SITE_TITLE, SITE_URL, build_feeds, public_url, write_outputs
from labels import CATEGORIES, date_label, labels
from manuscripts import card_name, published_articles, read_friends, translations
from series import check_series, read_series

TEMPLATES = Environment(
    loader=FileSystemLoader(ROOT / 'tools' / 'templates'),
    autoescape=True, undefined=StrictUndefined, trim_blocks=True, lstrip_blocks=True,
    keep_trailing_newline=True,
)
TEMPLATES.globals.update(site_title=SITE_TITLE)
TEMPLATES.policies['json.dumps_kwargs'] = {'ensure_ascii': False, 'sort_keys': True}


def archive_data(posts, other, english):
    years = {}
    search = {}
    tags = {}
    for post in posts:
        years.setdefault(post.published.year, []).append(post)
        for tag in post.tags:
            tags.setdefault(tag, '')
        partner = other.get(post.slug)
        if partner:
            tags.update(zip(post.tags, partner.tags))
        fields = [post.title, post.summary, str(post.published.date()), post.category, *post.tags, post.text]
        search[post.href] = {'text': ' '.join(fields), 'tags': post.tags}
    missing = {}
    if english:
        available = {post.slug for post in posts}
        missing = {slug: '../' + post.href for slug, post in other.items() if slug not in available}
    return dict(years=years, search=search, tags=tags, missing=missing)


def related_to(post, posts):
    def relevance(other):
        shared = set(post.tags).intersection(other.tags)
        return 2 * len(shared) + int(post.category == other.category)

    matches = [other for other in posts if post != other and relevance(other)]
    return sorted(matches, key=relevance, reverse=True)[:3]


def build_language(posts, other_posts, *, english, stats_api=None, series_list=()):
    prefix = 'en/' if english else ''
    target = '../' if english else 'en/'
    other = {p.slug: p for p in other_posts}
    t = labels(english)
    outputs = {}
    series_by_slug = {item.slug: item for item in series_list}
    other_series = {post.series for post in other_posts if post.series}

    def render(name, title, description, *, post=None, filename=None, switch_url=None, alternates=None, **data):
        filename = filename or f'{post.slug if post else name}.html'
        path = quote(filename)
        partner = other.get(post.slug) if post else None
        if switch_url is None:
            switch_url = target + path
        if alternates is None:
            alternates = {'zh-CN': public_url(path)}
            if not post or partner:
                alternates['en'] = public_url('en/' + path)
            else:
                switch_url = 'en/archive.html?from=' + quote(post.slug)
            alternates['x-default'] = alternates['zh-CN']
        image = quote(card_name(post.slug)) if post else 'blog-card.png'
        generator = data.pop('generator', '')
        page = TEMPLATES.get_template(f'{name}.j2').render(
            name=name, title=title, description=description, post=post, t=t, english=english,
            stats_api=stats_api,
            lang='en' if english else 'zh-CN', root_path='../' if english else '',
            site_url=SITE_URL + prefix, url=public_url(prefix + path), image=SITE_URL + prefix + image,
            switch_url=switch_url, alternates=alternates, generator=generator,
            anchors=[anchor for anchor, _ in partner.headings] if partner else [],
            date_label=partial(date_label, english=english), **data,
        )
        outputs[prefix + filename] = page.encode('utf-8')

    visible_series = []
    for item in series_list:
        entries = sorted((p for p in posts if p.series == item.slug), key=lambda p: (p.published, p.slug))
        if entries:
            visible_series.append((item, entries))

    topics = [(en.lower(), en if english else zh) for zh, en in CATEGORIES.items()]
    render('index', SITE_TITLE, t.intro, topics=topics,
           posts=sorted(posts, key=lambda p: not p.pinned))
    render('about', t.about_title, t.about_intro, friends=read_friends(ROOT / 'friends.json'))
    render('archive', t.archive, t.archive_intro, **archive_data(posts, other, english))
    columns = [
        {'slug': item.slug, 'name': item.name_en if english else item.name, 'count': len(entries)}
        for item, entries in visible_series
    ]
    render('columns', t.columns, t.columns_intro, columns=columns, generator='column')
    for item, entries in visible_series:
        filename = f'column-{item.slug}.html'
        name = item.name_en if english else item.name
        if english or item.slug in other_series:
            alternates = {
                'zh-CN': public_url(filename), 'en': public_url('en/' + filename),
                'x-default': public_url(filename),
            }
            switch_url = target + filename
        else:
            alternates = {'zh-CN': public_url(filename), 'x-default': public_url(filename)}
            switch_url = 'en/columns.html'
        render('column', name, t.columns_intro, filename=filename,
               column={'slug': item.slug, 'name': name, 'count': len(entries)}, entries=entries,
               generator='column', alternates=alternates, switch_url=switch_url)
    outputs[prefix + 'blog-card.png'] = card(english=english)
    for post in posts:
        original = other[post.slug] if english else post
        outdated = post.modified < original.modified
        if outdated:
            print(f'译文待复核：posts/en/{post.slug}.md')
        series = series_by_slug.get(post.series) if post.series else None
        column = {'slug': series.slug, 'name': series.name_en if english else series.name} if series else None
        render('article', post.title, post.summary, post=post, outdated=outdated,
               is_note=original.category == '笔记', related=related_to(post, posts), column=column)
        outputs[prefix + card_name(post.slug)] = card(post, english=english)
        outputs[f'{prefix}{post.slug}-poster.png'] = poster(post, english=english)
    return outputs


def build(posts, translated, *, stats_api=None):
    series_list = read_series(ROOT)
    check_series(series_list, posts)
    columns = [item.slug for item in series_list if any(post.series == item.slug for post in posts)]
    english_columns = [item.slug for item in series_list if any(post.series == item.slug for post in translated)]
    outputs = build_feeds(SITE_DIR, posts, archive=True, translations=translated,
                          columns=columns, english_columns=english_columns)
    outputs.update(build_language(posts, translated, english=False, stats_api=stats_api, series_list=series_list))
    outputs.update(build_language(translated, posts, english=True, stats_api=stats_api, series_list=series_list))
    return outputs


def check_drafts(public):
    # .gitignore cannot hide a draft that Git already tracks.
    sources = {ROOT / 'posts' / path for path in public}
    drafts = [path for path in (ROOT / 'posts').rglob('*.md') if path not in sources]
    if not drafts or not (ROOT / '.git').exists():
        return
    result = subprocess.run(
        ['git', 'ls-files', '-z', '--', 'posts/'], cwd=ROOT, capture_output=True,
    )
    if result.returncode:
        raise ValueError('无法检查 Git 中的草稿，请检查仓库状态')
    tracked = {ROOT / name for name in result.stdout.decode('utf-8').split('\0') if name}
    for path in drafts:
        if path in tracked:
            raise ValueError(f'{path.name} 已被 Git 跟踪，请将草稿移到仓库外再预览')


def release_posts():
    posts = published_articles(ROOT, None)
    translated = translations(ROOT, posts)
    public = [f'{p.slug}.md' for p in posts] + [f'en/{p.slug}.md' for p in translated]
    check_drafts(public)
    return posts, translated, public


def refresh():
    posts, translated, public = release_posts()
    outputs = build(posts, translated)
    # Retire only pages marked by our generator, in the language that lost its source.
    marker = b'<meta name="generator" content="Trump X. / Markdown">'
    column_marker = b'<meta name="generator" content="Trump X. / Columns">'
    pages = {SITE_DIR / name for name in outputs if name.endswith('.html')}
    for directory in (SITE_DIR, SITE_DIR / 'en'):
        for path in directory.glob('*.html'):
            if path.name in {'index.html', 'archive.html', 'about.html'}:
                continue
            content = path.read_bytes()
            if marker in content:
                if path not in pages:
                    relative = path.relative_to(SITE_DIR)
                    for filename in (path.name, card_name(path.stem), f'{path.stem}-poster.png'):
                        outputs[relative.with_name(filename).as_posix()] = None
            elif column_marker in content:
                if path not in pages:
                    outputs[path.relative_to(SITE_DIR).as_posix()] = None
            else:
                if path in pages:
                    raise ValueError(f'{path.name} 是已有的手写页面，请另选文件名或调整 series 标识')
    # Anchor exceptions so a public Chinese post never unignores its English draft.
    tracked = ['# Generated by tools/refresh.py', '*.md', *(f'!/{path}' for path in public)]
    # Publish the site and the draft allowlist in the same rollback-safe batch.
    files = {f'{SITE_DIR.name}/{name}': content for name, content in outputs.items()}
    files['posts/.gitignore'] = ('\n'.join(tracked) + '\n').encode('utf-8')
    write_outputs(ROOT, files)
    print(f'已生成中文 {len(posts)} 篇、英文 {len(translated)} 篇及两份订阅和分享素材。')


def standalone_site(posts, translated, *, stats_api=None):
    outputs = build(posts, translated, stats_api=stats_api)
    for cover in {post.cover for post in posts if post.cover}:
        outputs[cover] = (SITE_DIR / cover).read_bytes()
    for asset in (SITE_DIR / 'assets').rglob('*'):
        if asset.is_file():
            outputs[asset.relative_to(SITE_DIR).as_posix()] = asset.read_bytes()
    for asset in SITE_DIR.iterdir():
        if asset.suffix.lower() in {'.css', '.js', '.svg', '.png', '.jpg', '.webp', '.woff2', '.txt'}:
            if asset.name not in outputs and not asset.name.endswith(('-poster.png', '-card.png')):
                outputs[asset.name] = asset.read_bytes()
    return outputs


def write_preview(destination, posts, translated, *, stats_api=None):
    write_outputs(destination, standalone_site(posts, translated, stats_api=stats_api))


def build_pages():
    posts, translated, _ = release_posts()
    destination = ROOT / 'backend' / 'dist'
    if destination.resolve() != destination:
        raise ValueError('Cloudflare 构建目录需要位于仓库内的 backend/dist')
    if destination.exists() and any(destination.iterdir()) and not (destination / '_routes.json').is_file():
        raise ValueError('backend/dist 已有其他文件，请先检查目录内容')
    outputs = standalone_site(posts, translated, stats_api='/api/stats')
    outputs['posts.json'] = json.dumps([post.slug for post in posts]).encode()
    outputs['_routes.json'] = b'{"version":1,"include":["/api/stats"],"exclude":[]}'
    outputs['_headers'] = (
        '/*\n'
        '  X-Content-Type-Options: nosniff\n'
        '  Referrer-Policy: strict-origin-when-cross-origin\n'
    ).encode()
    # Retire stale files in the dedicated Pages build directory on rebuild.
    for path in destination.rglob('*'):
        if path.is_file():
            outputs.setdefault(path.relative_to(destination).as_posix(), None)
    write_outputs(destination, outputs)
    print(f'Cloudflare Pages: {destination}')


def preview(draft, english_draft):
    posts = published_articles(ROOT, draft)
    translated = translations(ROOT, posts, english_draft)
    destination = Path(tempfile.mkdtemp(prefix='blog-preview-', dir=ROOT.parent))
    write_preview(destination, posts, translated)
    if english_draft:
        print(destination / 'en' / (english_draft.stem + '.html'))
    else:
        print(destination / (draft.stem + '.html' if draft else 'index.html'))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='生成博客和分享素材')
    parser.add_argument('--pages', action='store_true', help='在 backend/dist 生成带统计接口的 Cloudflare Pages 版本')
    parser.add_argument('--preview', nargs='?', const='', metavar='DRAFT.md',
                        help='在仓库外预览，可指定一份草稿')
    parser.add_argument('--preview-en', type=Path, metavar='DRAFT.md',
                        help='预览英文稿，可与 --preview 一起指定同名中文稿')
    args = parser.parse_args()
    try:
        if args.pages:
            if args.preview is not None or args.preview_en is not None:
                parser.error('--pages 不支持预览草稿')
            build_pages()
        elif args.preview is None and args.preview_en is None:
            refresh()
        else:
            preview(Path(args.preview) if args.preview else None, args.preview_en)
    except (OSError, ValueError) as error:
        parser.error(str(error))
