"""Render static link cards and downloadable posters from the blog's own artwork."""
from io import BytesIO
from pathlib import Path
import re

from PIL import Image, ImageDraw, ImageFont, ImageOps
import qrcode
import resvg_py

from feeds import AUTHOR, SITE_HOST, SITE_TITLE, Post
from labels import date_label

ROOT = Path(__file__).resolve().parents[1]
PAPER = '#fcfcfc'
INK = '#25221c'
BODY = '#554f43'
MARKER = '#ffce46'


def png(sheet):
    data = BytesIO()
    sheet.save(data, format='PNG', optimize=True)
    return data.getvalue()


def font(size, *, bold=False, serif=False, latin=False):
    if serif:
        return ImageFont.truetype('georgiab.ttf', size)
    if latin:
        return ImageFont.truetype('arialbd.ttf' if bold else 'arial.ttf', size)
    return ImageFont.truetype('msyhbd.ttc' if bold else 'msyh.ttc', size)


def letterhead(sheet, left, top):
    logo = resvg_py.svg_to_bytes(svg_path=str(ROOT / 'dog.svg'), width=88, height=88)
    icon = Image.open(BytesIO(logo)).convert('RGBA')
    sheet.paste(icon, (left, top), icon)
    draw = ImageDraw.Draw(sheet)
    draw.text((left + 108, top + 44), SITE_TITLE, font=font(43, serif=True), fill=INK, anchor='lm')
    return draw


def illustration(sheet, path, x, y, width):
    size = (width, round(width * 9 / 16))
    with Image.open(ROOT / path) as scene:
        image = ImageOps.fit(ImageOps.exif_transpose(scene), size, Image.Resampling.LANCZOS)
        if 'A' in image.getbands() or 'transparency' in image.info:
            image = image.convert('RGBA')
            sheet.paste(image, (x, y), image)
        else:
            sheet.paste(image, (x, y))


def lines_for(text, width, face):
    line = ''
    # Keep names such as GitHub Pages together when they fit on one line.
    tokens = re.findall(r'[A-Za-z0-9]+(?: [A-Za-z0-9]+)*|.', text)
    pieces = []
    for phrase in tokens:
        if face.getlength(phrase) <= width:
            pieces.append(phrase)
        else:
            for word in re.findall(r'[^ ]+| ', phrase):
                if face.getlength(word) > width:
                    pieces.extend(word)
                else:
                    pieces.append(word)
    for token in pieces:
        if line and face.getlength(line + token) > width:
            yield line.rstrip()
            line = ''
        line = (line + token).lstrip()
    if line:
        yield line


def balanced_lines_for(text, width, face, rows):
    words = text.split()
    if not words or any(face.getlength(word) > width for word in words):
        return list(lines_for(text, width, face))
    states = [{0: (0, 0)}]
    for _ in range(rows):
        following = {}
        for start, (cost, _) in states[-1].items():
            for end in range(start + 1, len(words) + 1):
                line_width = face.getlength(' '.join(words[start:end]))
                if line_width > width:
                    break
                slack = width - line_width
                candidate = cost + slack * slack
                if end not in following or candidate < following[end][0]:
                    following[end] = (candidate, start)
        states.append(following)
    for line_count in range(1, rows + 1):
        if len(words) not in states[line_count]:
            continue
        lines = []
        end = len(words)
        for count in range(line_count, 0, -1):
            start = states[count][end][1]
            lines.append(' '.join(words[start:end]))
            end = start
        return lines[::-1]
    return list(lines_for(text, width, face))


def lettering(draw, text, x, y, width, sizes, rows, *, title=False, english=False):
    for size in sizes:
        face = font(size, bold=title, latin=english)
        lines = balanced_lines_for(text, width, face, rows) if english else list(lines_for(text, width, face))
        orphan = len(lines) > 1 and len(lines[-1]) == 1 and size > 40
        if not orphan and len(lines) <= rows and all(face.getlength(line) <= width for line in lines):
            break
    else:
        if title:
            raise ValueError(f'标题超出分享图的排版空间，请调整标题或字号：{text}')
        lines = lines[:rows]
        while face.getlength(lines[-1] + '…') > width:
            lines[-1] = lines[-1][:-1]
        lines[-1] += '…'
    for i, line in enumerate(lines):
        if title and i == len(lines) - 1:
            draw.line((x, y + size, x + face.getlength(line), y + size * .9), MARKER, width=size // 5)
        draw.text((x, y), line, font=face, fill=INK if title else BODY, anchor='lt')
        y += round(size * 1.38)
    return y


def card(post: Post | None = None, *, english: bool = False):
    sheet = Image.new('RGB', (1200, 630), PAPER)
    draw = letterhead(sheet, 60, 48)
    if post:
        width = 1080
        if post.cover:
            illustration(sheet, post.cover, 640, 163, 500)
            width = 540
        draw.text((65, 195), post.category, font=font(30, latin=english), fill='#a53212', anchor='lt')
        lettering(draw, post.title, 60, 265, width, range(64, 25, -2), 3, title=True, english=english)
    else:
        illustration(sheet, 'desk.png', 606, 160, 575)
        greeting = 'Hi, I’m' if english else '嗨，我是'
        lettering(draw, greeting, 60, 210, 520, [52], 1, english=english)
        draw.line((65, 402, 525, 384), MARKER, width=22)
        draw.text((60, 310), AUTHOR, font=font(98, serif=True), fill=INK, anchor='lt')
    draw.text((65, 537), SITE_HOST, font=font(31), fill=BODY, anchor='lt')
    return png(sheet)


def poster(post: Post, *, english: bool = False):
    sheet = Image.new('RGB', (1080, 1440), PAPER)
    draw = letterhead(sheet, 72, 60)
    draw.line((72, 182, 1008, 182), '#dcd8ce', 2)
    date = date_label(post.published, english=english)
    draw.text((75, 244), f'{post.category}    /    {date}', font=font(32, latin=english), fill='#a53212', anchor='lt')
    if post.cover:
        illustration(sheet, post.cover, 72, 624, 936)
    top = 324 if post.cover else 480
    bottom = lettering(draw, post.title, 72, top, 930, range(72, 29, -2), 2, title=True, english=english)
    lettering(draw, post.summary, 76, bottom + 12, 926, [34, 32, 30], 2, english=english)
    draw.line((72, 1178, 1008, 1178), '#dcd8ce', 2)
    draw.text((74, 1240), AUTHOR, font=font(52, serif=True), fill=INK, anchor='lt')
    draw.text((76, 1330), SITE_HOST, font=font(31), fill=BODY, anchor='lt')
    qr = qrcode.QRCode(border=4)
    qr.add_data(post.url)
    qr.make(fit=True)
    qr.box_size = max(1, 232 // (qr.modules_count + 8))
    code = qr.make_image(fill_color='black', back_color='white').convert('RGB')
    if code.width > 240:
        raise ValueError('海报二维码过大，请缩短文章网址')
    sheet.paste(code, (1024 - code.width, 1306 - code.height // 2))
    prompt = 'Scan to read' if english else '扫码读原文'
    draw.text((1000 - code.width, 1306), prompt, font=font(27, latin=english), fill=BODY, anchor='rm')
    return png(sheet)
