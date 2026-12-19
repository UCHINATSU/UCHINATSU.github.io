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
    d, p, s, b = read('researchmap'), read('partners'), read('stats'), read('bibliometrics')[0]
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
    def n(key):
        return len(d[key])
    people = p['people']
    countries = len(p['countries'])
    pi = s['totals']['pi']
    badges = [
        ('国境を越えて','Across borders',countries,10,'か国・地域','countries'),
        ('発表の積み重ね','At the podium',n('presentations'),100,'発表','talks'),
        ('共著の輪','Research circle',people,50,'人','co-authors'),
        ('研究代表者の配分額','PI funding',pi,50000000,'円','JPY'),
        ('引用の広がり','Citation trail',b['cited'],500,'引用','citations'),
        ('査読を経た論文','Peer review',s['peer'],20,'論文','papers')]
    cells = [
        ('論文20本','20 papers',n('papers'),20),('海外5地域','5 countries',countries,5),('初受賞','First award',n('awards'),1),('招待講演','Invited talk',sum(bool(x.get('invited')) for x in d['presentations']),1),('共著者75人','75 partners',people,75),
        ('国際共著10本','10 intl. papers',p['international'],10),('引用250回','250 cites',b['cited'],250),('発表100件','100 talks',n('presentations'),100),('MISC 10件','10 misc.',n('misc'),10),('海外10機関','10 overseas orgs',p['institutes'],10),
        ('h指数 10','h-index 10',b['h'],10),('筆頭5本','5 first-author',p['first'],5),('FREE','FREE',1,1),('共著者50人','50 partners',people,50),('課題30件','30 projects',n('projects'),30),
        ('報道5件','5 media items',n('media'),5),('発表50件','50 talks',n('presentations'),50),('海外10地域','10 countries',countries,10),('引用100回','100 cites',b['cited'],100),('受賞3件','3 awards',n('awards'),3),
        ('論文10本','10 papers',n('papers'),10),('社会貢献15件','15 outreach',n('social'),15),('OA 10本','10 OA papers',p['oa'],10),('課題20件','20 projects',n('projects'),20),('i10指数 10','i10-index 10',b['i10'],10)]
    lines = [[r*5+c for c in range(5)] for r in range(5)] + [[c*5+r for c in range(5)] for r in range(5)] + [list(range(0,25,6)),list(range(4,21,4))]
    done = [val>=goal for _,_,val,goal in cells]
    won = [line for line in lines if all(done[i] for i in line)]
    stars=[]
    for who in read('coauthors'):
        matches=[r for r in d['papers'] if re.search(who['pattern'],' '.join(r['authors'].values()))]
        if matches:
            stars.append(dict(ja=who['ja'],en=who['en'],slug=who['slug'],count=len(matches)))
    peak = max(talks.values(),default=0)
    chars = sum(len(r['title']['ja']) for r in d['papers'])
    return dict(current=period(months),past=period(months-12),trends=trends,
        stars=sorted(stars,key=lambda x:-x['count'])[:5],
        badges=[dict(ja=j,en=e,value=x,goal=t,unitJA=u,unitEN=v,progress=min(100,100*x/t)) for j,e,x,t,u,v in badges],
        squares=[dict(ja=j,en=e,value=x,goal=t,earned=done[i],line=any(i in line for line in won)) for i,(j,e,x,t) in enumerate(cells)],
        lines=len(won),earned=sum(done),peak=peak,months=sorted(k for k,v in talks.items() if v==peak),
        chars=chars,sheets=round(chars/400,1),
        metals=[dict(symbol=symbol,ja=ja,en=en,price=price,metal=url,kg=f'{pi/price/1000:,.2f}') for symbol,ja,en,price,url in [
            ('Au','金','Gold',17302,'gold'),('Pt','プラチナ','Platinum',6747,'platinum'),('Ag','銀','Silver',209.40,'silver')]])

if __name__ == '__main__':
    result = calculate(datetime.now(timezone(timedelta(hours=9))).date())
    (DATA/'explore.json').write_text(json.dumps(result,ensure_ascii=False,indent=1)+'\n',encoding='utf8')
    print('Discovery panels:',len(result['trends']),'trends,', result['lines'],'lines')
