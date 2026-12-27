"""Build counts from the same saved records Hugo renders, even offline."""
import json
import re
import unicodedata
from collections import Counter, defaultdict
from itertools import combinations
from pathlib import Path

DATA = Path(__file__).resolve().parents[1] / 'data'
WORDS = [
    ('スマートマイニング','Smart mining',r'スマートマイニング|smart[ -]mining'),
    ('エクストリームマイニング','Extreme mining',r'エクストリームマイニング|極限環境資源開発|extreme mining'),
    ('ハイパースペクトル','Hyperspectral imaging',r'ハイパースペクトル|hyper[- ]?spectral|\bhsi\b'),
    ('ミューオン','Muons',r'ミュ[ーウ]オン|ミュオグラフィ|muon|muograph'),
    ('デジタルツイン','Digital twins',r'デジタルツイン|digital[ -]twin'),
    ('大規模言語モデル','Large language models',r'大規模言語モデル|large language model|\bllms?\b'),
    ('機械学習','Machine learning',r'機械学習|machine learning'),
    ('リモートセンシング','Remote sensing',r'リモートセンシング|remote sensing'),
    ('人工知能','Artificial intelligence',r'人工知能|artificial intelligence|\bai\b|AI[をにがとでの・]'),
    ('ブロックチェーン','Blockchain',r'ブロックチェーン|blockchain'),
    ('海洋研究','Marine research',r'海洋|噴火湾|水産|ホタテ|海流|funka bay|marine|ocean|scallop|eelgrass'),
    ('XR','Extended reality',r'\b(?:XR|AR|VR|MR)\b|virtual reality|augmented reality|metaverse|メタバース|仮想現実|拡張現実'),
    ('地下水','Groundwater',r'地下水|ground[ -]?water'),
]


def stats(data):
    works = [(category, row) for category in ('papers','misc','presentations','projects')
             for row in data[category]]
    recent = {}
    keys = dict(zip(('スマートマイニング','エクストリームマイニング','ハイパースペクトル','ミューオン','デジタルツイン','大規模言語モデル','ブロックチェーン','海洋研究','XR'), ('satellite','ocean','spectra','muon','twin','llm','trace','marine','xr')))
    keywords = defaultdict(list)
    words = []
    for ja, en, pattern in WORDS:
        matches = [row for _, row in works if re.search(pattern, unicodedata.normalize(
            'NFKC', ' '.join(row['title'].values())), re.I)]
        for row in matches:
            keywords[row['id']].append((ja, en))
        words.append(dict(ja=ja, en=en, count=len(matches)))
        if ja in keys:
            rows = [dict(category=k, sid=item['id'].split('/')[-1], date=item['start'] or '')
                    for k,item in works if k in ('papers','presentations') and item in matches]
            recent[keys[ja]] = sorted(rows, key=lambda row:row['date'], reverse=True)[:6]
    groups = defaultdict(list)
    for category, row in works:
        for pair in combinations(keywords[row['id']], 2):
            groups[pair].append(dict(category=category, sid=row['id'].split('/')[-1],
                                     date=row.get('start') or ''))
    pairs = [dict(ja=a[0]+' × '+b[0], en=a[1]+' × '+b[1], count=len(items),
                  items=sorted(items, key=lambda x:x['date'], reverse=True))
             for (a,b),items in sorted(groups.items(), key=lambda g:-len(g[1]))]
    totals = Counter(pi=0, co=0, other=0, available=0, omitted=0, original=0)
    projects = {item['id'].split('/')[-1]:item for item in data['projects']}
    funding = Counter()
    for ident, item in projects.items():
        amount = item.get('total_cost')
        if amount is None:
            continue
        totals['available'] += 1
        role = {'principal_investigator':'pi','coinvestigator':'co'}.get(item.get('owner'),'other')
        if ident == '55274731' and projects.get('55685457',{}).get('total_cost'):
            totals['original'] += amount
            totals['omitted'] += 1
            continue
        totals[role] += amount
        if role == 'pi':
            start = item['start']
            year = int(start[:4]) if start[:4].isdigit() else 0
            if len(start) >= 7 and start[5:7] in ('01','02','03'):
                year -= 1
            funding[year] += amount
    years = sorted({i['year'] for k,i in works if k in ('papers','presentations') and i.get('year')})
    annual = [dict(year=y, papers=sum(i.get('year') == y for i in data['papers']),
                   talks=sum(i.get('year') == y for i in data['presentations'])) for y in years]
    return dict(recent=recent, pairs=pairs, words=sorted(words,key=lambda i:-i['count']), totals=dict(totals),
                funding=[dict(year=y,count=funding[y]) for y in sorted(funding)],
                annual=annual, works=len(works),
                peer=sum(bool(p.get('peer_reviewed')) for p in data['papers']))


if __name__ == '__main__':
    data = json.loads((DATA / 'researchmap.json').read_text(encoding='utf8'))
    (DATA / 'stats.json').write_text(json.dumps(stats(data),ensure_ascii=False,indent=1)+'\n',encoding='utf8')
    # Keep the plain-text summaries for AI search (static/llms*.txt) in step with the data.
    import llms
    llms.build()
