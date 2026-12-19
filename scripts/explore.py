"""Generate the discovery panels from the same cached datasets as the profile."""
from collections import Counter
from datetime import datetime, timezone, timedelta
import json
import re
import unicodedata
from statistics_page import DATA, WORDS

def read(key):
    return json.loads((DATA / (key + '.json')).read_text(encoding='utf8'))

def calculate(today):
    d = read('researchmap')
    months = today.year * 12 + today.month - 1
    def label(i):
        return f'{i//12}/{i%12+1:02}'
    def period(m):
        return label(m-12) + ' – ' + label(m-1)
    trends, talks = [], Counter()
    records = []
    for k in ('papers','presentations','misc','projects'):
        for row in d[k]:
            date = row.get('start') or ''
            if not re.match(r'^\d{4}-(0[1-9]|1[0-2])',date):
                continue
            m = int(date[:4])*12+int(date[5:7])-1
            if m >= months:
                continue
            if k == 'presentations':
                talks[m%12+1]+=1
            title = unicodedata.normalize('NFKC',' '.join(row['title'].values()))
            records.append((m,title))
    for ja,en,pattern in WORDS:
        found = [m for m,t in records if re.search(pattern,t,re.I)]
        latest = sum(m>=months-12 for m in found)
        earlier = sum(months-24<=m<months-12 for m in found)
        if latest or earlier:
            trends.append(dict(ja=ja,en=en,current=latest,past=earlier,delta=latest-earlier))
    trends.sort(key=lambda r:(-r['delta'],-r['current']))
    coverage = d.get("media",[])
    annual=Counter(item.get("year") for item in coverage if item.get("year"))
    outlets=Counter(item["venue"]["ja"] for item in coverage if item["venue"]["ja"])
    releases=sum("プレスリリース" in item["title"]["ja"] for item in coverage)
    articles=sum("（記事）" in item["title"]["ja"] for item in coverage)
    by_year=[dict(year=y,count=annual[y]) for y in sorted(annual)]
    chars=sum(len(r['title']['ja']) for r in d['papers'])
    peak=max(talks.values(),default=0)
    return dict(current=period(months),past=period(months-12),trends=trends,
                peak=peak,months=sorted(k for k,v in talks.items() if v==peak),chars=chars,sheets=round(chars/400,1),
                media=dict(total=len(coverage),annual=by_year,outlets=len(outlets),
                           releases=releases,articles=articles))

if __name__ == '__main__':
    result = calculate(datetime.now(timezone(timedelta(hours=9))).date())
    (DATA/'explore.json').write_text(json.dumps(result,ensure_ascii=False,indent=1)+'\n',encoding='utf8')
