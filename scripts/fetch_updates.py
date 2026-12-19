"""Refresh the public feeds independently. Keep the last usable data on failure."""
import json
import re
from datetime import date, datetime, timedelta, timezone
from html import unescape
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin, urlsplit
from urllib.request import Request, urlopen

DATA = Path(__file__).resolve().parents[1] / 'data'
LAB = 'https://resource-management.eng.hokudai.ac.jp/jpn/notification.html'
HANDLE = 'NOkadamining'
TIMELINE = 'https://syndication.twitter.com/srv/timeline-profile/screen-name/' + HANDLE
JST = timezone(timedelta(hours=9))


def fetch(url):
    req = Request(url, headers={'User-Agent': 'Mozilla/5.0 (compatible; NatsuoOkada/1.0; +https://uchinatsu.github.io/)'})
    with urlopen(req, timeout=20) as resp:
        return resp.read(5_000_000).decode('utf-8')


class NewsParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.link = None
        self.parts = []
        self.items = {}

    def handle_starttag(self, tag, attrs):
        if tag == 'a':
            self.finish()
            href = dict(attrs).get('href') or ''
            url = urljoin(LAB, href)
            parsed = urlsplit(url)
            if (parsed.hostname == urlsplit(LAB).hostname and parsed.scheme in ('http', 'https')
                    and parsed.path.startswith('/jpn/') and not parsed.fragment):
                self.link = parsed._replace(scheme='https').geturl()

    def handle_data(self, text):
        if self.link:
            self.parts.append(text)

    def handle_endtag(self, tag):
        if tag in ("time", "li"):
            self.finish()

    def finish(self):
        if self.link:
            line = ' '.join(''.join(self.parts).split())
            m = re.search(r'(\d{4})年\s*(\d{1,2})月\s*(\d{1,2})日\s*$', line)
            if m and len(line[:m.start()].strip()) >= 3:
                day = date(*map(int, m.groups())).isoformat()
                self.items[self.link] = dict(date=day, title=line[:m.start()].strip(), url=self.link)
        self.link = None
        self.parts = []


def news(html):
    parser = NewsParser()
    parser.feed(html)
    parser.finish()
    if len(parser.items) < 5:
        raise ValueError(f'only {len(parser.items)} dated items')
    return sorted(parser.items.values(), key=lambda item: item['date'], reverse=True)[:100]


def posts(html):
    match = re.search(r'<script[^>]*id="__NEXT_DATA__"[^>]*>(.+?)</script>', html, re.S)
    if not match:
        raise ValueError('no embedded public timeline data')
    data = json.loads(match[1])['props']['pageProps']['timeline']
    items = {}
    for entry in data.get('entries', []):
        t = entry.get('content', {}).get('tweet') or {}
        if (t.get('user', {}).get('screen_name', '').lower() != HANDLE.lower()
                or t.get('retweeted_status') or t.get('in_reply_to_status_id_str')):
            continue
        ident = str(t.get('id_str') or '')
        body = unescape(t.get('full_text') or t.get('text') or '').strip()
        if not body or not re.fullmatch(r'\d{17,21}', ident):
            continue
        day = datetime.fromtimestamp(((int(ident) >> 22) + 1288834974657)/1000, JST)
        items[ident] = dict(id=ident, date=day.date().isoformat(), text=body[:25000], lang=t.get('lang') or 'und')
    if not items:
        raise ValueError('no public posts')
    return sorted(items.values(), key=lambda item: int(item['id']), reverse=True)[:20]


def save(key, rows):
    file = DATA / (key + '.json')
    if file.exists():
        old = json.loads(file.read_text(encoding='utf-8'))
        if old and rows[0]['date'] < old[0]['date']:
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
    for key, url, parse in [('labnews', LAB, news), ('xtimeline', TIMELINE, posts),
                            ('bibliometrics', 'https://api.openalex.org/authors/https://orcid.org/' + ORCID,
                             lambda raw: citations(json.loads(raw)))]:
        try:
            save(key, parse(fetch(url)))
        except Exception as error:
            print(f'[updates] {key}: retaining cached copy ({error})')


if __name__ == '__main__':
    main()
