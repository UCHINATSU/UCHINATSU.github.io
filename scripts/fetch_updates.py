"""Refresh the public feeds independently. Keep the last usable data on failure."""
import json
import re
from datetime import date, datetime, timedelta, timezone
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import urljoin, urlsplit
from urllib.request import Request, urlopen

DATA = Path(__file__).resolve().parents[1] / 'data'
LAB = 'https://resource-management.eng.hokudai.ac.jp/jpn/notification.html'
ARCHIVE = 'https://resource-management.eng.hokudai.ac.jp/jpn/category/official/'
JST = timezone(timedelta(hours=9))


def fetch(url):
    req = Request(url, headers={'User-Agent': 'Mozilla/5.0 (compatible; NatsuoOkada/1.0; +https://uchinatsu.github.io/)'})
    with urlopen(req, timeout=20) as resp:
        return resp.read(5_000_000).decode('utf-8')


def lab_url(raw, prefix):
    if not raw:
        return ''
    link = urlsplit(urljoin(LAB, raw))
    if link.netloc != urlsplit(LAB).netloc or link.scheme not in ('http', 'https') or not link.path.startswith(prefix):
        return ''
    return link._replace(scheme="https", fragment="").geturl()


def photo(node):
    return lab_url(node.get('src'), '/jpn/wp-content/uploads/') if node else ''


def article_image(node):
    if not node:
        return ''
    # Use a smaller thumbnail when the archive supplies responsive sizes.
    for candidate in (node.get('srcset') or '').split(','):
        fields = candidate.strip().split()
        if len(fields) == 2 and fields[1].endswith('w') and fields[1][:-1].isdigit():
            if int(fields[1][:-1]) <= 400:
                src = lab_url(fields[0], '/jpn/wp-content/uploads/')
                if src:
                    return src
    return photo(node) or lab_url(node.get('data-src'), '/jpn/wp-content/uploads/')


def announcement_rows(soup, archive=False):
    selector = '#post_list_tab_1 .p-postList__item' if archive else '.wp-block-latest-posts__list > li'
    items = {}
    for li in soup.select(selector):
        anchor = li.select_one('a.p-postList__link[href]' if archive else 'a[href]')
        stamp = li.select_one('time.c-postTimes__posted[datetime]' if archive else 'time[datetime]')
        title = li.select_one('.p-postList__title') if archive else anchor
        if not anchor or not stamp or not title:
            continue
        url = lab_url(anchor['href'], '/jpn/')
        if not url:
            continue
        try:
            day = date.fromisoformat(stamp['datetime'][:10]).isoformat()
        except (ValueError, TypeError):
            continue
        text = title.get_text(' ', strip=True)
        if text:
            image = li.select_one('.c-postThumb__img' if archive else '.wp-block-latest-posts__featured-image img')
            items[url] = dict(url=url, date=day, title=text, image=article_image(image))
    return items


def news(html):
    from bs4 import BeautifulSoup
    # The notification page only shows the latest 50 items. Traverse the
    # official category archive as well; no article-body/name filtering.
    latest = announcement_rows(BeautifulSoup(html, 'html.parser'))
    if not latest:
        raise ValueError('missing announcements list')
    archive = BeautifulSoup(fetch(ARCHIVE), 'html.parser')
    first = announcement_rows(archive, archive=True)
    if not first:
        raise ValueError('missing official archive')
    page_numbers = [int(a.get_text(strip=True)) for a in archive.select('.c-pagination a.page-numbers')
                    if a.get_text(strip=True).isdigit()]
    last = max([1] + page_numbers)

    def get_page(n):
        try:
            soup = BeautifulSoup(fetch(ARCHIVE + f'page/{n}'), 'html.parser')
            current = soup.select_one('.c-pagination .current')
            if not current or current.get_text(strip=True) != str(n):
                raise ValueError('unexpected archive page')
            rows = announcement_rows(soup, archive=True)
            if not rows:
                raise ValueError('empty archive page')
            return n, rows
        except Exception as e:
            print('[news] archive page unavailable', n, str(e)[:150])
            return n, {}

    items = dict(first)
    complete = True
    with ThreadPoolExecutor(max_workers=3) as pool:
        for n, rows in pool.map(get_page, range(2, last + 1)):
            if not rows or not (set(rows) - set(items)):
                complete = False
            items.update(rows)
            print('[news] archive page', n, 'entries', len(rows))

    for url, row in latest.items():
        if url in items and not row['image']:
            row['image'] = items[url]['image']
        items[url] = row

    print('[news] archive pages', last, 'entries', len(items), 'complete', complete)
    return sorted(items.values(), key=lambda x: (x['date'], x['url']), reverse=True)


def save(key, rows):
    file = DATA / (key + '.json')
    if file.exists():
        old = json.loads(file.read_text(encoding='utf-8'))
        if key != 'labnews' and old and rows[0]['date'] < old[0]['date']:
            raise ValueError('older feed')
    tmp = file.with_suffix('.tmp')
    tmp.write_text(json.dumps(rows, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
    tmp.replace(file)
    print(f"[updates] {key}: {len(rows)} entries, newest {rows[0]['date']}")




ORCID = '0000-0002-9412-2687'


def citations(data):
    if data.get('orcid') != 'https://orcid.org/' + ORCID or data.get('display_name') != 'Natsuo Okada':
        raise ValueError('unmatched author')
    if not re.fullmatch(r'https://openalex.org/A[0-9]+', data['id']):
        raise ValueError('unexpected author URL')
    metrics = dict(author=data['id'], date=datetime.now(JST).date().isoformat(),
                   h=data['summary_stats']['h_index'], i10=data['summary_stats']['i10_index'],
                   cited=data['cited_by_count'], works=data['works_count'])
    if any(type(metrics[k]) != int or metrics[k] < 0 for k in ('h','i10','cited','works')):
        raise ValueError('missing OpenAlex metrics')
    metrics['years'] = sorted([dict(year=int(row['year']), count=int(row['cited_by_count']))
                               for row in data['counts_by_year']], key=lambda row: row['year'])
    return [metrics]


def main():
    for key, url, parse in [('labnews', LAB, news),
                            ('bibliometrics', 'https://api.openalex.org/authors/https://orcid.org/' + ORCID,
                             lambda raw: citations(json.loads(raw)))]:
        try:
            if key == 'labnews':
                from archive_news import mirror
                source = DATA / 'labnews.json'
                old = json.loads(source.read_text(encoding='utf-8')) if source.exists() else []
                try:
                    rows = parse(fetch(url))
                except Exception as exc:
                    print('[news] retaining index', exc)
                    rows = []
                    if not old or all(item.get('body') for item in old):
                        continue
                save(key, mirror(rows, old, datetime.now(JST).date()))
            else:
                save(key, parse(fetch(url)))
        except Exception as error:
            print(f'[updates] {key}: retaining cached copy ({error})')

    try:
        from fetch_impact import refresh
        refresh(DATA, fetch)
    except Exception as error:
        print(f'[impact] retaining cached copy ({error})')


if __name__ == '__main__':
    main()
