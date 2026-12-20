"""Mirror lab articles as inert HTML and shared local media for the Hugo site."""
import hashlib
import re
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from html import escape
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.parse import quote, urljoin, urlsplit, unquote
from urllib.request import HTTPRedirectHandler, Request, build_opener

from bs4 import BeautifulSoup, Comment, NavigableString

HOST = 'resource-management.eng.hokudai.ac.jp'
BASE = 'https://' + HOST + '/jpn/'
UPLOADS = '/jpn/wp-content/uploads/'
MEDIA = Path(__file__).resolve().parents[1] / 'content/ja/news/media'
PUBLIC = '/news/media/'
SAFE = set('p br strong em b i u s sup sub small blockquote code pre ul ol li h3 h4 h5 h6 '
           'figure figcaption table caption thead tbody tfoot tr th td hr dl dd dt'.split())


def official(url, prefix='/jpn/'):
    link = urlsplit(urljoin(BASE, url))
    if link.scheme not in ('https', 'http') or link.netloc != HOST:
        return ''
    path = unquote(link.path)
    if not path.startswith(prefix) or '\\' in path or '..' in path.split('/'):
        return ''
    return link._replace(scheme='https', path=quote(path, safe='/.-_~'), fragment='').geturl()


class LabOnly(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        target = official(newurl)
        if not target:
            raise ValueError('off-site redirect')
        return super().redirect_request(req, fp, code, msg, headers, target)


def download(url, limit):
    req = Request(official(url), headers={'User-Agent': 'Mozilla/5.0 (compatible; NatsuoOkada/1.0; +https://uchinatsu.github.io/)'})
    with build_opener(LabOnly).open(req, timeout=15) as r:
        data = r.read(limit + 1)
        if r.status != 200 or not data or len(data) > limit:
            raise ValueError('invalid download')
        return data


def filetype(b):
    if b.startswith(b'\xff\xd8\xff') and b'\xff\xd9' in b[-1024:]:
        return 'jpg'
    if b.startswith(b'\x89PNG\r\n\x1a\n') and b'IEND' in b[-128:]:
        return 'png'
    if b.startswith((b'GIF87a', b'GIF89a')):
        return 'gif'
    if b[:4] == b'RIFF' and b[8:12] == b'WEBP':
        return 'webp'
    if b[4:12] in (b'ftypavif', b'ftypavis'):
        return 'avif'
    if b.startswith(b'%PDF-'):
        return 'pdf'
    return ''


def store(url, pdf=False):
    url = official(url, UPLOADS)
    if not url:
        raise ValueError('not a laboratory upload')
    key = hashlib.sha256(url.encode()).hexdigest()[:24]
    for f in MEDIA.glob(key + '.*'):
        if f.stat().st_size and (f.suffix == '.pdf') == pdf:
            return PUBLIC + f.name
    data = download(url, 16_000_000 if pdf else 10_000_000)
    suffix = filetype(data)
    if not suffix or (suffix == 'pdf') != pdf:
        raise ValueError('unexpected file type')
    dest = MEDIA / (key + '.' + suffix)
    with NamedTemporaryFile(dir=MEDIA, delete=False) as tmp:
        tmp.write(data)
    Path(tmp.name).replace(dest)
    return PUBLIC + dest.name


def sources(img):
    if not img:
        return []
    sizes = []
    for entry in (img.get('data-srcset') or img.get('srcset') or '').split(','):
        part = entry.split()
        if len(part) == 2 and re.fullmatch(r'\d+w', part[1]):
            sizes.append((abs(int(part[1][:-1]) - 1024), part[0]))
    candidates = [src for _, src in sorted(sizes)[:2]]
    candidates.extend(img.get(k) for k in ('data-src', 'data-lazy-src', 'src'))
    return list(dict.fromkeys(filter(None, (official(v, UPLOADS) for v in candidates if v))))


def slug(url):
    stem = Path(urlsplit(url).path).stem
    if re.fullmatch(r'[0-9][0-9a-z_-]{0,70}', stem):
        return stem
    return 'post-' + hashlib.sha256(url.encode()).hexdigest()[:20]


def picture(urls):
    for url in urls:
        try:
            return store(url)
        except Exception as exc:
            print('[mirror] image', url, str(exc)[:90])
    return ''


def media_id(src):
    # WordPress stores the same upload as e.g. foo-150x150, foo-1024x768 and foo-scaled.
    stem = Path(unquote(urlsplit(src).path)).with_suffix('').as_posix()
    return re.sub(r'(?:-\d+x\d+|-scaled|-rotated)+$', '', stem)


def featured_image(page, body, thumbnail):
    hero = page.select_one('article .p-articleThumb img, .p-articleThumb img')
    urls = sources(hero)
    alt = (hero.get('alt') or '') if hero else ''
    if not urls and thumbnail:
        meta = page.select_one('meta[property="og:image"][content]')
        if meta:
            src = official(meta['content'], UPLOADS)
            if src and media_id(src) == media_id(thumbnail):
                urls.append(src)
        if not urls:
            original = re.sub(r'-\d+x\d+(?=\.[^.]+$)', '', thumbnail)
            if original != thumbnail:
                urls.append(original)
    if not urls:
        # Without a featured image the list uses the first photo in the article.
        first = next((img for img in body.select('img') if sources(img)), None)
        urls = sources(first)
        if first:
            alt = first.get('alt') or ''
    return urls, alt


def parse_article(html, url, links, thumbnail):
    page = BeautifulSoup(html, 'html.parser')
    body = page.select_one('article .post_content:not(.p-toc), article .entry-content')
    if not body:
        raise ValueError('missing article body')
    for el in body.select('script, style, noscript, nav, aside, .p-toc, .p-postList, .p-authorBox, '
                          '.p-articleFoot, form, object, svg, template, iframe, button, .wp-block-search'):
        el.decompose()
    hero, alt_text = featured_image(page, body, thumbnail)
    thumb = picture([thumbnail]) if thumbnail else ''
    cover = picture(hero)
    if not cover:
        cover = thumb
    cover_ids = {media_id(src) for src in hero}
    cover_caption = ''
    photos = []
    missing = []

    def convert(el):
        nonlocal cover_caption, alt_text
        if isinstance(el, Comment):
            return ''
        if isinstance(el, NavigableString):
            return escape(str(el), quote=False)
        tag = el.name
        if tag == 'img':
            candidates = sources(el)
            if cover and any(media_id(src) in cover_ids for src in candidates):
                alt_text = alt_text or el.get('alt') or ''
                figure = el.find_parent('figure')
                if figure and len(figure.select('img')) == 1:
                    caption = figure.find('figcaption')
                    if caption:
                        cover_caption = caption.get_text(' ', strip=True)
                return ''
            src = picture(candidates)
            alt = escape(el.get('alt') or '', quote=True)
            if not src:
                if candidates:
                    missing.append(candidates[0])
                return alt
            photos.append(src)
            return f'<img src="{src}" alt="{alt}" loading="lazy" decoding="async">'
        if tag == 'figcaption' and el.parent.name == 'figure' and len(el.parent.select('img')) == 1:
            if cover and any(media_id(src) in cover_ids for src in sources(el.parent.img)):
                return ''
        if tag in ('br', 'hr'):
            return f'<{tag}>'
        content = ''.join(convert(x) for x in el.children)
        if tag == 'a':
            raw = el.get('href', '').strip()
            if not raw or '<img ' in content:
                return content
            target = urljoin(url, raw)
            local = official(target)
            if local in links:
                target = '/news/' + links[local] + '/'
            elif local and urlsplit(local).path.lower().endswith('.pdf') and official(local, UPLOADS):
                try:
                    target = store(local, pdf=True)
                except Exception:
                    missing.append(local)
                    return content
            elif local or urlsplit(target).scheme not in ('https', 'http'):
                return content
            if not content.strip():
                return ''
            ext = ' rel="noopener noreferrer" target="_blank"' if target.startswith('http') else ''
            return f'<a href="{escape(target, quote=True)}"{ext}>{content}</a>'
        if tag in ('h1', 'h2'):
            tag = 'h3'
        if tag not in SAFE:
            return content
        if tag in ('p', 'figure', 'figcaption') and not content.strip():
            return ''
        return f'<{tag}>{content}</{tag}>'

    copy = ''.join(convert(child) for child in body.children).strip()
    text = ' '.join(body.stripped_strings)
    if hero and not cover:
        missing.append(hero[0])
    if not text and not photos and not cover:
        raise ValueError('empty body')
    return dict(body=copy, summary=text[:145], image=thumb or cover or (photos[0] if photos else ''),
                cover=cover, cover_alt=alt_text, cover_caption=cover_caption,
                pending=len(missing), mentions_okada='岡田' in re.sub(r'\s+', '', text))


def mirror(rows, previous, today=None):
    MEDIA.mkdir(parents=True, exist_ok=True)
    old = {x['url']: x for x in previous}
    items = {**old, **{x['url']: x for x in rows}}
    ordered = sorted(items.values(), key=lambda x: (x['date'], x['url']), reverse=True)
    links = {official(url): slug(url) for url in items}
    if len(set(links.values())) != len(items):
        raise ValueError('duplicate archive slug')
    day = (today or date.today()).toordinal()

    def save_one(pair):
        number, row = pair
        url = row['url']
        cached = old.get(url, {})
        # Refresh recent stories daily, older ones on a staggered cycle. Never
        # remove a stored page when an item disappears from the source index.
        thumbnail = row.get('image', '')
        if not thumbnail.startswith('https://'):
            thumbnail = row.get('thumbnail', '')
        story = dict(title=row['title'], url=url, date=row['date'], slug=links[official(url)],
                     thumbnail=thumbnail)
        if 'cover' in cached and cached.get('body') and not cached.get('pending') and number >= 10 and \
                int(hashlib.sha256(url.encode()).hexdigest()[:8], 16) % 28 != day % 28 and \
                row['title'] == cached['title'] and thumbnail == cached.get('thumbnail'):
            return cached
        try:
            time.sleep(0.18)
            html = download(url, 5_000_000).decode('utf-8')
            result = parse_article(html, url, links, thumbnail)
            if cached.get('body'):
                if result['pending'] or (cached.get('image') and not result['image']) or (cached.get('cover') and not result['cover']) or \
                        (cached.get('summary') and not result['summary']):
                    return dict(cached, pending=max(result['pending'], 1))
            return dict(story, **result)
        except Exception as exc:
            print('[mirror] retaining', url, str(exc)[:150])
            if cached.get('body'):
                return cached
            return dict(story, image=picture([thumbnail]) if thumbnail else '', pending=1)

    with ThreadPoolExecutor(max_workers=3) as pool:
        result = list(pool.map(save_one, enumerate(ordered)))
    print('[mirror] bodies', sum(bool(r.get('body')) for r in result), 'of', len(result),
          'covers', sum(bool(r.get('cover')) for r in result),
          'inline', sum(r.get('body', '').count('<img ') for r in result),
          'files', len(list(MEDIA.iterdir())), 'pending', sum(r.get('pending', 0) for r in result))
    return result
