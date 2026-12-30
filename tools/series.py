"""Read the optional static column (series) configuration and check its use."""
from dataclasses import dataclass
import json
from pathlib import Path
import re


@dataclass(frozen=True)
class Series:
    slug: str
    name: str
    name_en: str


def read_series(root: Path) -> list[Series]:
    path = root / 'series.json'
    if not path.exists():
        return []
    try:
        data = json.loads(path.read_text(encoding='utf-8-sig'))
    except json.JSONDecodeError as error:
        raise ValueError(f'series.json 不是有效的 JSON：{error}') from error
    if not isinstance(data, list):
        raise ValueError('series.json 顶层应为按显示顺序排列的数组')
    result = []
    seen = set()
    for number, item in enumerate(data, 1):
        if not isinstance(item, dict):
            raise ValueError(f'series.json 第 {number} 项应为对象')
        for field in ('slug', 'name', 'name_en'):
            value = item.get(field)
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f'series.json 第 {number} 项的 {field} 应为非空字符串')
        slug = item['slug'].strip()
        if not re.fullmatch(r'[a-z0-9]+(?:-[a-z0-9]+)*', slug):
            raise ValueError(f'series.json 第 {number} 项的 slug 只能使用小写字母、数字和连字符：{item["slug"]!r}')
        if slug in seen:
            raise ValueError(f'series.json 的 slug 重复：{slug}')
        seen.add(slug)
        result.append(Series(slug=slug, name=item['name'].strip(), name_en=item['name_en'].strip()))
    return result


def check_series(series_list: list[Series], posts) -> None:
    known = {item.slug for item in series_list}
    for post in posts:
        if post.series and post.series not in known:
            raise ValueError(f'posts/{post.slug}.md：series「{post.series}」未在 series.json 中配置')
    article_slugs = {post.slug.casefold(): post.slug for post in posts}
    for item in series_list:
        page = f'column-{item.slug}'
        if page.casefold() in article_slugs:
            article = article_slugs[page.casefold()]
            raise ValueError(
                f'页面路径碰撞：series.json 的 {item.slug} 会生成 {page}.html，'
                f'与文章 posts/{article}.md 的地址相同，请改系列标识或文章文件名'
            )
