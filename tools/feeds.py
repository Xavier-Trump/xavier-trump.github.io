from __future__ import annotations

import os
import posixpath
import sys
import tempfile
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from email.utils import format_datetime
from pathlib import Path, PurePosixPath
from urllib.parse import quote, unquote, urljoin, urlparse
from xml.etree import ElementTree as ET

from bs4 import BeautifulSoup


SITE_URL = "https://xavier-trump.github.io/"
SITE_HOST = urlparse(SITE_URL).hostname
SITE_TITLE = "Trump X.'s Blog"
SITE_DESCRIPTION = "随手发点想发的东西。"
AUTHOR = "Trump X."
TIMEZONE = timezone(timedelta(hours=8))
ATOM_NAMESPACE = "http://www.w3.org/2005/Atom"
DC_NAMESPACE = "http://purl.org/dc/elements/1.1/"
SITEMAP_NAMESPACE = "http://www.sitemaps.org/schemas/sitemap/0.9"
ET.register_namespace("atom", ATOM_NAMESPACE)
ET.register_namespace("dc", DC_NAMESPACE)
ET.register_namespace("", SITEMAP_NAMESPACE)


@dataclass(frozen=True)
class Post:
    url: str
    title: str
    published: datetime
    updated: datetime | None
    category: str
    summary: str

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


def _article_filename(href: str) -> str | None:
    href = href.strip()
    if not href or href.startswith("#"):
        return None

    parsed = urlparse(urljoin(SITE_URL, href))
    if parsed.scheme not in {"http", "https"} or parsed.hostname != SITE_HOST:
        return None

    path = unquote(parsed.path)
    if "\\" in path:
        return None
    parts = PurePosixPath(posixpath.normpath(path)).parts
    if len(parts) != 2 or parts[0] != "/":
        return None

    filename = parts[1]
    if not filename.endswith(".html") or filename.startswith("."):
        return None
    if filename in {"index.html", "about.html"}:
        return None
    return filename


def _read_post(root: Path, filename: str) -> Post:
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

    url = urljoin(SITE_URL, quote(filename, safe="-._~"))
    published = _parse_datetime(
        published_node["datetime"],
        f"{filename} 发表时间",
    )
    return Post(
        url=url,
        title=title,
        published=published,
        updated=updated,
        category=category,
        summary=_description(soup),
    )


def _collect_posts(root: Path, index: BeautifulSoup) -> list[Post]:
    posts_by_url: dict[str, Post] = {}
    for link in index.select(".post[href]"):
        filename = _article_filename(link.get("href") or "")
        if filename is None:
            continue
        url = urljoin(SITE_URL, quote(filename, safe="-._~"))
        if url not in posts_by_url:
            posts_by_url[url] = _read_post(root, filename)

    posts = sorted(posts_by_url.values(), key=lambda post: post.url)
    posts.sort(key=lambda post: post.published, reverse=True)
    return posts


def load_posts(root: Path) -> list[Post]:
    root = Path(root).resolve()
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
) -> bytes:
    rss = ET.Element("rss", {"version": "2.0"})
    channel = _add(rss, "channel")
    _add(channel, "title", title)
    _add(channel, "link", SITE_URL)
    _add(channel, "description", description)
    _add(channel, "language", "zh-CN")
    _add(
        channel,
        f"{{{ATOM_NAMESPACE}}}link",
        href=urljoin(SITE_URL, "rss.xml"),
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


def _build_sitemap(posts: list[Post], archive: bool) -> bytes:
    urlset = ET.Element(f"{{{SITEMAP_NAMESPACE}}}urlset")
    latest = max((post.modified for post in posts), default=None)
    entries = [(SITE_URL, latest)]
    if archive:
        entries.append((urljoin(SITE_URL, "archive.html"), latest))
    entries.extend((post.url, post.modified) for post in posts)
    entries.append((urljoin(SITE_URL, "about.html"), None))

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


def build_feeds(root: Path, posts: list[Post], *, archive: bool | None = None) -> dict[str, bytes]:
    root = Path(root).resolve()
    if archive is None:
        archive = (root / "archive.html").is_file()
    title, description = SITE_TITLE, SITE_DESCRIPTION
    if (root / "index.html").is_file():
        index = _load_html(root / "index.html")
        title = _text(index.find("title")) or SITE_TITLE
        description = _description(index, required=False) or SITE_DESCRIPTION
    return {
        "rss.xml": _build_rss(posts, title, description),
        "sitemap.xml": _build_sitemap(posts, archive),
        "robots.txt": _build_robots(),
    }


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
                staged[target] = _stage_bytes(root, target.name, content)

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
                rollback = _stage_bytes(root, target.name, original)
                try:
                    os.replace(rollback, target)
                finally:
                    rollback.unlink(missing_ok=True)
            raise
    finally:
        for temporary_path in staged.values():
            temporary_path.unlink(missing_ok=True)


def generate(root: Path) -> dict[str, bytes]:
    root = Path(root).resolve()
    posts = load_posts(root)
    outputs = build_feeds(root, posts)
    write_outputs(root, outputs)
    return outputs


def main() -> int:
    root = Path(__file__).resolve().parents[1]
    try:
        generate(root)
    except (OSError, ValueError) as exc:
        print(f"feeds: {exc}", file=sys.stderr)
        return 1
    print("已生成 rss.xml、sitemap.xml 和 robots.txt。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
