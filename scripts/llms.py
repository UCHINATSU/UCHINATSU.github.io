"""Write static/llms.txt and static/llms-full.txt from the published site data.

Both files are plain Markdown summaries for AI search engines and assistants.
They only restate what the site already publishes (data/profile.json,
data/researchmap.json, data/position.json), so they stay in step with each sync.
"""
import datetime
import hashlib
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / 'data'
STATIC = ROOT / 'static'
BASE = 'https://uchinatsu.github.io'

SECTIONS = [
    ('papers', 'Papers', '論文'),
    ('misc', 'Other publications (MISC)', 'MISC'),
    ('presentations', 'Presentations', '講演・口頭発表等'),
    ('awards', 'Awards', '受賞'),
    ('projects', 'Research projects and grants', '共同研究・競争的資金等の研究課題'),
    ('career', 'Career', '経歴'),
    ('education', 'Education', '学歴'),
    ('committees', 'Committee memberships', '委員歴'),
    ('teaching', 'Teaching', '担当科目'),
    ('memberships', 'Professional memberships', '所属学協会'),
    ('academic', 'Academic service', '学術貢献活動'),
    ('social', 'Outreach', '社会貢献活動'),
    ('media', 'Media coverage', 'メディア報道'),
]


def slug(ident):
    last = ident.rsplit('/', 1)[-1]
    return last if re.fullmatch(r'[0-9]+', last) else hashlib.md5(ident.encode('utf8')).hexdigest()


def clean(text):
    return re.sub(r'\s+', ' ', str(text or '')).strip()


def period(item):
    start, end = item.get('start') or '', item.get('end') or ''
    if start and end and end != start:
        return f'{start} to {end}'
    return start or end


def line(key, item, lang, prefix):
    title = clean(item['title'].get(lang) or item['title'].get('ja'))
    url = f"{BASE}{prefix}/records/{key}/{slug(item['id'])}/"
    bits = []
    authors = clean((item.get('authors') or {}).get(lang))
    venue = clean((item.get('venue') or {}).get(lang))
    if key in ('papers', 'misc', 'presentations') and authors:
        bits.append(authors)
    if venue:
        bits.append(venue)
    when = period(item)
    if when:
        bits.append(when)
    if key == 'projects':
        role = clean((item.get('role') or {}).get(lang))
        if role:
            bits.append(role)
    if item.get('doi'):
        bits.append(f"DOI: https://doi.org/{item['doi']}")
    tail = '. '.join(bits)
    return f'- [{title}]({url})' + (f': {tail}' if tail else '')


def build():
    profile = json.loads((DATA / 'profile.json').read_text(encoding='utf8'))
    records = json.loads((DATA / 'researchmap.json').read_text(encoding='utf8'))
    position = json.loads((DATA / 'position.json').read_text(encoding='utf8'))
    links = profile.get('links', {})
    keywords_en = ', '.join(k['en'] for k in records.get('keywords', []) if k.get('en'))
    keywords_ja = '、'.join(k['ja'] for k in records.get('keywords', []) if k.get('ja'))
    extra_en = '; '.join(e['en'] for e in profile.get('extra', []))
    extra_ja = '、'.join(e['ja'] for e in profile.get('extra', []))

    head = [
        '# Natsuo Okada (岡田 夏男)',
        '',
        '> Natsuo Okada is an Assistant Professor at Hokkaido University, Japan, working on mining engineering: '
        'smart mining, extreme mining, hyperspectral imaging, AI and machine learning, digital twins, '
        'mineral exploration and environmental monitoring. This is his official researcher website, '
        'kept in step with his researchmap profile.',
        '',
        '## Profile',
        '',
        f"- Name: {profile['name']['en']} ({profile['name']['ja']}, {profile.get('kana', '')})",
        f"- Position: {profile['job_title']['en']}, {profile['affiliation']['en']}",
    ]
    if extra_en:
        head.append(f'- Concurrent post: {extra_en}')
    head += [
        f"- Degree: {profile.get('degreeFull', {}).get('en', '')}",
        f'- Research keywords: {keywords_en}',
        f"- ORCID: {links.get('orcid', '')}",
        f"- researchmap: {links.get('researchmap', '')}",
        f"- Contact: {profile.get('email', '')}",
        '',
        '## Research summary',
        '',
        clean(position['en']['lead']),
        '',
        clean(profile['bio']['en']),
        '',
        '## 日本語の概要',
        '',
        f"岡田 夏男（おかだ なつお）は{profile['affiliation']['ja']}の{profile['job_title']['ja']}。"
        + (f'兼任: {extra_ja}。' if extra_ja else '')
        + f"学位は{profile.get('degreeFull', {}).get('ja', '')}。研究キーワードは{keywords_ja}。",
        '',
        clean(position['ja']['lead']),
        '',
        clean(profile['bio']['ja']),
        '',
        '## Main pages',
        '',
        f'- [Home / profile (English)]({BASE}/en/): affiliation, career, publications, grants and activities',
        f'- [ホーム（日本語）]({BASE}/): 所属、経歴、論文、研究課題、活動',
        f'- [Research overview (English)]({BASE}/en/research/): smart mining and extreme mining explained',
        f'- [研究紹介（日本語）]({BASE}/research/): スマートマイニングとエクストリームマイニングの解説',
        f'- [News]({BASE}/en/news/): new papers, talks, projects and awards',
        f'- [Research statistics]({BASE}/en/stats/): output, collaboration and funding figures',
        f'- [Mineral statistics]({BASE}/en/resources/): metal prices, reserves, production and trade',
        f'- [Research notes]({BASE}/en/textbook/): introductory notes on mining engineering',
        f'- [Full record list for language models]({BASE}/llms-full.txt)',
        '',
    ]

    short = list(head)
    for key, en, _ in SECTIONS:
        if key not in ('papers', 'awards'):
            continue
        items = records.get(key, [])
        if items:
            short += [f'## {en}', ''] + [line(key, i, 'en', '/en') for i in items] + ['']
    current = [i for i in records.get('projects', []) if not i.get('end') or i['end'] >= datetime.date.today().strftime('%Y-%m')]
    if current:
        short += ['## Current research projects', ''] + [line('projects', i, 'en', '/en') for i in current] + ['']
    (STATIC / 'llms.txt').write_text('\n'.join(short).rstrip() + '\n', encoding='utf8')

    full = list(head)
    for key, en, ja in SECTIONS:
        items = records.get(key, [])
        if not items:
            continue
        full += [f'## {en} ({len(items)})', ''] + [line(key, i, 'en', '/en') for i in items] + ['']
    full += ['# 日本語の業績一覧', '']
    for key, _, ja in SECTIONS:
        items = records.get(key, [])
        if not items:
            continue
        full += [f'## {ja}（{len(items)}件）', ''] + [line(key, i, 'ja', '') for i in items] + ['']
    (STATIC / 'llms-full.txt').write_text('\n'.join(full).rstrip() + '\n', encoding='utf8')


if __name__ == '__main__':
    build()
