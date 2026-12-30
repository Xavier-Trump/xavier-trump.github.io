from __future__ import annotations

import os
import posixpath
import re
import sys
import tempfile
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from email.utils import format_datetime
from pathlib import Path, PurePosixPath
from urllib.parse import quote, unquote, urljoin, urlparse
from xml.etree import ElementTree as ET

from bs4 import BeautifulSoup


ROOT = Path(__file__).resolve().parents[1]
SITE_DIR = ROOT / "docs"
SITE_URL = "https://trumpx803.com/"
SITE_HOST = urlparse(SITE_URL).hostname
SITE_TITLE = "Trump X.'s Blog"
SITE_DESCRIPTION = "随手发点想发的东西。"
EN_DESCRIPTION = "I write about whatever’s on my mind."
AUTHOR = "Trump X."
TIMEZONE = timezone(timedelta(hours=8))
ATOM_NAMESPACE = "http://www.w3.org/2005/Atom"
DC_NAMESPACE = "http://purl.org/dc/elements/1.1/"
SITEMAP_NAMESPACE = "http://www.sitemaps.org/schemas/sitemap/0.9"
ET.register_namespace("atom", ATOM_NAMESPACE)
ET.register_namespace("dc", DC_NAMESPACE)
ET.register_namespace("", SITEMAP_NAMESPACE)


def public_url(path: str = "", *, base_url: str | None = None) -> str:
    """Return the final public URL, removing HTML extensions like Pages does."""
    base = urlparse(base_url or SITE_URL)
    base_path = base.path or "/"
    if not base_path.endswith("/"):
        base_path += "/"
    base = base._replace(path=base_path, params="", query="", fragment="")
    parsed = urlparse(urljoin(base.geturl(), path))
    clean_path = parsed.path
    if clean_path.endswith("/index.html"):
        clean_path = clean_path[: -len("index.html")]
    elif clean_path.endswith(".html"):
        clean_path = clean_path[: -len(".html")]
    return parsed._replace(path=clean_path or "/").geturl()


def cover_path(value: str | None) -> str | None:
    if value is None:
        return None
    if not isinstance(value, str) or not re.fullmatch(r'covers/[\w-]+\.(?:webp|png|jpe?g)', value):
        raise ValueError('封面路径请使用 covers/文件名.webp、.png 或 .jpg')
    return value


@dataclass(frozen=True)
class Post:
    url: str
    title: str
    published: datetime
    updated: datetime | None
    category: str
    summary: str
    cover: str | None = field(default=None, kw_only=True)

    @property
    def modified(self) -> datetime:
        return self.updated or self.published


def _text(node) -> str:
    if node is None:
        return ""
    return " ".join(node.get_text(" ", strip=True).split())


def _require(value, message: str):
    if not value:
        raise ValueError(message)
    return value


def _load_html(path: Path) -> BeautifulSoup:
    if not path.is_file():
        raise ValueError(f"找不到 HTML 文件：{path}")
    try:
        source = path.read_text(encoding="utf-8")
    except UnicodeDecodeError as exc:
        raise ValueError(f"HTML 文件不是有效的 UTF-8：{path}") from exc
    return BeautifulSoup(source, "html.parser")


def _parse_datetime(value: str, context: str) -> datetime:
    text = value.strip()
    if not text:
        raise ValueError(f"{context} 缺少日期")
    if text.endswith(("Z", "z")):
        text = f"{text[:-1]}+00:00"
    try:
        parsed = datetime.fromisoformat(text)
    except ValueError as exc:
        raise ValueError(f"{context} 的日期格式无效：{value!r}") from exc
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        parsed = parsed.replace(tzinfo=TIMEZONE)
    return parsed.astimezone(TIMEZONE)


def _description(soup: BeautifulSoup, *, required: bool = True) -> str:
    for meta in soup.find_all("meta"):
        name = meta.get("name")
        if name and name.strip().lower() == "description":
            description = " ".join((meta.get("content") or "").split())
            if description:
                return description
    if required:
        raise ValueError("文章缺少 meta description")
    return ""


def _article_filename(href: str, *, base_url: str | None = None) -> str | None:
    href = href.strip()
    if not href or href.startswith("#"):
        return None

    base_url = base_url or SITE_URL
    parsed = urlparse(urljoin(base_url, href))
    if parsed.scheme not in {"http", "https"} or parsed.hostname != SITE_HOST:
        return None

    path = unquote(parsed.path)
    if "\\" in path:
        return None
    parts = PurePosixPath(posixpath.normpath(path)).parts
    base_parts = PurePosixPath(urlparse(base_url).path).parts
    if len(parts) != len(base_parts) + 1 or parts[:-1] != base_parts:
        return None

    filename = parts[-1]
    if filename.startswith("."):
        return None
    if filename.endswith(".html"):
        slug = filename[: -len(".html")]
    elif "." not in filename:
        slug = filename
    else:
        return None
    if not slug or slug.lower() in {"index", "archive", "about"}:
        return None
    return f"{slug}.html"


def _article_url(filename: str, *, base_url: str | None = None) -> str:
    slug = filename[: -len(".html")]
    return public_url(quote(slug, safe="-._~"), base_url=base_url)


def _read_post(
    root: Path,
    filename: str,
    *,
    base_url: str | None = None,
) -> Post:
    soup = _load_html(root / filename)
    article = _require(soup.select_one("article"), f"{filename} 缺少 article")

    heading = _require(
        article.select_one("h1"),
        f"{filename} 缺少 article h1 标题",
    )
    title = _text(heading)
    if not title:
        raise ValueError(f"{filename} 缺少 article h1 标题")

    meta = _require(article.select_one(".meta"), f"{filename} 缺少 .meta")
    published_node = next(
        (
            node
            for node in meta.select("time[datetime]")
            if "updated" not in (node.get("class") or [])
        ),
        None,
    )
    published_node = _require(
        published_node,
        f"{filename} 缺少发表时间 time[datetime]",
    )

    updated_node = article.select_one("time.updated[datetime]")
    updated = None
    if updated_node is not None:
        updated = _parse_datetime(
            updated_node["datetime"],
            f"{filename} 更新时间",
        )

    topic = _require(meta.select_one(".topic"), f"{filename} 缺少 .topic 分类")
    category = _text(topic)
    if not category:
        raise ValueError(f"{filename} 缺少 .topic 分类")

    url = _article_url(filename, base_url=base_url or SITE_URL)
    published = _parse_datetime(
        published_node["datetime"],
        f"{filename} 发表时间",
    )
    cover = article.select_one(':scope > img.cover[src]')
    return Post(
        url=url,
        title=title,
        published=published,
        updated=updated,
        category=category,
        summary=_description(soup),
        cover=cover_path(cover['src'].removeprefix('../')) if cover else None,
    )


def _collect_posts(
    root: Path,
    index: BeautifulSoup,
    *,
    directory: Path | None = None,
    base_url: str | None = None,
) -> list[Post]:
    directory = directory or Path()
    base_url = base_url or SITE_URL
    posts_by_url: dict[str, Post] = {}
    for link in index.select(".post[href]"):
        filename = _article_filename(
            link.get("href") or "",
            base_url=base_url,
        )
        if filename is None:
            continue
        url = _article_url(filename, base_url=base_url)
        if url not in posts_by_url:
            posts_by_url[url] = _read_post(
                root / directory,
                filename,
                base_url=base_url,
            )

    posts = sorted(posts_by_url.values(), key=lambda post: post.url)
    posts.sort(key=lambda post: post.published, reverse=True)
    return posts


def _site_directory(root: Path) -> Path:
    """Accept the repository or an already built, standalone site."""
    root = Path(root).resolve()
    if (root / 'docs' / '.nojekyll').is_file():
        return root / 'docs'
    return root


def load_posts(root: Path) -> list[Post]:
    root = _site_directory(root)
    index = _load_html(root / "index.html")
    return _collect_posts(root, index)


def _xml_bytes(root: ET.Element) -> bytes:
    ET.indent(root, space="  ")
    return ET.tostring(root, encoding="utf-8", xml_declaration=True) + b"\n"


def _add(
    parent: ET.Element,
    tag: str,
    text: str | None = None,
    **attributes: str,
) -> ET.Element:
    element = ET.SubElement(parent, tag, attributes)
    element.text = text
    return element


def _lastmod(value: datetime) -> str:
    if value.time() == datetime.min.time():
        return value.date().isoformat()
    return value.isoformat(timespec="seconds")


def _build_rss(
    posts: list[Post],
    title: str,
    description: str,
    *,
    link: str | None = None,
    language: str = "zh-CN",
) -> bytes:
    link = link or SITE_URL
    rss = ET.Element("rss", {"version": "2.0"})
    channel = _add(rss, "channel")
    _add(channel, "title", title)
    _add(channel, "link", link)
    _add(channel, "description", description)
    _add(channel, "language", language)
    _add(
        channel,
        f"{{{ATOM_NAMESPACE}}}link",
        href=urljoin(link, "rss.xml"),
        rel="self",
        type="application/rss+xml",
    )
    if posts:
        _add(
            channel,
            "lastBuildDate",
            format_datetime(max(post.modified for post in posts)),
        )

    for post in posts:
        item = _add(channel, "item")
        _add(item, "title", post.title)
        _add(item, "link", post.url)
        _add(item, "guid", post.url, isPermaLink="true")
        _add(item, "pubDate", format_datetime(post.published))
        if post.updated is not None:
            _add(
                item,
                f"{{{ATOM_NAMESPACE}}}updated",
                post.updated.isoformat(timespec="seconds"),
            )
        _add(item, f"{{{DC_NAMESPACE}}}creator", AUTHOR)
        _add(item, "category", post.category)
        _add(item, "description", post.summary)

    return _xml_bytes(rss)


def _sitemap_entries(base, posts, archive, columns=None):
    base = public_url(base_url=base)
    latest = max((post.modified for post in posts), default=None)
    yield base, latest
    if archive:
        yield public_url("archive.html", base_url=base), latest
    if columns is not None:
        yield public_url("columns.html", base_url=base), None
        for slug in columns:
            yield public_url(f"column-{slug}.html", base_url=base), None
    for post in posts:
        yield post.url, post.modified
    yield public_url("about.html", base_url=base), None


def _build_sitemap(posts, archive, translations=None, *, english_archive=None,
                   columns=None, english_columns=None) -> bytes:
    urlset = ET.Element(f"{{{SITEMAP_NAMESPACE}}}urlset")
    entries = list(_sitemap_entries(SITE_URL, posts, archive, columns))
    if translations is not None:
        entries.extend(_sitemap_entries(
            urljoin(SITE_URL, "en/"), translations, english_archive, english_columns,
        ))

    for location, modified in entries:
        entry = _add(urlset, f"{{{SITEMAP_NAMESPACE}}}url")
        _add(entry, f"{{{SITEMAP_NAMESPACE}}}loc", location)
        if modified is not None:
            _add(
                entry,
                f"{{{SITEMAP_NAMESPACE}}}lastmod",
                _lastmod(modified),
            )
    return _xml_bytes(urlset)


def _build_robots() -> bytes:
    sitemap_url = urljoin(SITE_URL, "sitemap.xml")
    return f"User-agent: *\nAllow: /\n\nSitemap: {sitemap_url}\n".encode()


def build_feeds(
    root: Path,
    posts: list[Post],
    *,
    archive: bool | None = None,
    translations: list[Post] | None = None,
    columns: list[str] | None = None,
    english_columns: list[str] | None = None,
) -> dict[str, bytes]:
    root = _site_directory(root)
    english_path = root / "en/index.html"
    english_index = _load_html(english_path) if english_path.is_file() else None
    if translations is None and english_index is not None:
        translations = _collect_posts(
            root,
            english_index,
            directory=Path("en"),
            base_url=urljoin(SITE_URL, "en/"),
        )

    if archive is None:
        chinese_archive = (root / "archive.html").is_file()
        english_archive = (root / "en/archive.html").is_file()
    else:
        chinese_archive = archive
        english_archive = archive

    title, description = SITE_TITLE, SITE_DESCRIPTION
    if (root / "index.html").is_file():
        index = _load_html(root / "index.html")
        title = _text(index.find("title")) or SITE_TITLE
        description = _description(index, required=False) or SITE_DESCRIPTION
    outputs = {
        "rss.xml": _build_rss(posts, title, description),
        "sitemap.xml": _build_sitemap(
            posts,
            chinese_archive,
            translations,
            english_archive=english_archive,
            columns=columns,
            english_columns=english_columns,
        ),
        "robots.txt": _build_robots(),
    }
    if translations is not None:
        english_title = (
            _text(english_index.find("title")) if english_index is not None else ""
        ) or SITE_TITLE
        outputs["en/rss.xml"] = _build_rss(
            translations,
            english_title,
            EN_DESCRIPTION,
            link=urljoin(SITE_URL, "en/"),
            language="en",
        )
    return outputs


def _stage_bytes(directory: Path, name: str, content: bytes) -> Path:
    descriptor, temporary_name = tempfile.mkstemp(
        prefix=f".{name}.",
        suffix=".tmp",
        dir=directory,
    )
    temporary_path = Path(temporary_name)
    try:
        with os.fdopen(descriptor, "wb") as handle:
            handle.write(content)
    except BaseException:
        temporary_path.unlink(missing_ok=True)
        raise
    return temporary_path


def write_outputs(root: Path, outputs: dict[str, bytes | None]) -> None:
    """Stage a complete build. A None value retires an obsolete generated file."""
    root = Path(root).resolve()
    targets = {
        root / name: content
        for name, content in outputs.items()
    }
    originals = {
        path: path.read_bytes() if path.exists() else None
        for path in targets
    }
    changed = {
        path: content
        for path, content in targets.items()
        if originals[path] != content
    }
    if not changed:
        return

    staged: dict[Path, Path] = {}
    try:
        for target, content in changed.items():
            if content is not None:
                target.parent.mkdir(parents=True, exist_ok=True)
                staged[target] = _stage_bytes(
                    target.parent,
                    target.name,
                    content,
                )

        replaced: list[Path] = []
        try:
            for target, content in changed.items():
                if content is None:
                    target.unlink()
                else:
                    os.replace(staged[target], target)
                replaced.append(target)
        except BaseException:
            for target in reversed(replaced):
                original = originals[target]
                if original is None:
                    target.unlink(missing_ok=True)
                    continue
                rollback = _stage_bytes(target.parent, target.name, original)
                try:
                    os.replace(rollback, target)
                finally:
                    rollback.unlink(missing_ok=True)
            raise
    finally:
        for temporary_path in staged.values():
            temporary_path.unlink(missing_ok=True)


def generate(root: Path) -> dict[str, bytes]:
    root = _site_directory(root)
    posts = load_posts(root)
    outputs = build_feeds(root, posts)
    write_outputs(root, outputs)
    return outputs


def main() -> int:
    try:
        outputs = generate(SITE_DIR)
    except (OSError, ValueError) as exc:
        print(f"feeds: {exc}", file=sys.stderr)
        return 1
    names = ["rss.xml"]
    if "en/rss.xml" in outputs:
        names.append("en/rss.xml")
    names.extend(["sitemap.xml", "robots.txt"])
    print(f"已生成 {'、'.join(names)}。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
