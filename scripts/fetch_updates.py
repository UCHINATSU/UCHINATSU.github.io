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


def news(html):
    from bs4 import BeautifulSoup
    soup = BeautifulSoup(html, 'html.parser')
    items = {}
    for li in soup.select('.wp-block-latest-posts__list > li'):
        anchor = li.select_one('a[href]')
        time = li.select_one('time[datetime]')
        if not anchor or not time: continue
        url = lab_url(anchor['href'], '/jpn/')
        if not url or not url.endswith('.html'): continue
        day = date.fromisoformat(time['datetime'][:10])
        items[url] = dict(url=url, date=day.isoformat(), title=anchor.get_text(strip=True),
                          image=photo(li.select_one('.wp-block-latest-posts__featured-image img')))
    if len(items)<5: raise ValueError('missing announcements list')
    file = DATA / 'labnews.json'
    old = {x['url']:x for x in json.loads(file.read_text()) if x.get('bodyMatch')=='岡田'} if file.exists() else {}
    def detail(row):
        try:
            page = BeautifulSoup(fetch(row['url']), 'html.parser')
            body = page.select_one('article .post_content:not(.p-toc)')
            if not body: raise ValueError('article body not found')
            for el in body.select('script,style,nav,aside,.p-toc,.p-postList,.p-authorBox,.p-articleFoot'):
                el.decompose()
            if '岡田' not in re.sub(r'\s+', '', body.get_text()):
                return None
            row['bodyMatch']='岡田'
            row['image']=row['image'] or photo(page.select_one('article .p-articleThumb img')) or photo(body.select_one('img'))
            return row
        except Exception as e:
            print('[news] article unavailable',row['url'],str(e)[:100])
            return old.get(row['url'])
    with ThreadPoolExecutor(3) as pool:
        matched = [item for item in pool.map(detail,items.values()) if item]
    print('[news] checked',len(items),'matched',len(matched),'images',sum(bool(x.get('image')) for x in matched))
    if not matched: raise ValueError('no verified articles')
    return sorted(matched,key=lambda x:x['date'],reverse=True)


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
