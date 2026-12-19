"""Pull public mineral statistics. Keep the previous snapshot for each series on failure."""
import json, re, io, subprocess, datetime as dt
from collections import defaultdict
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.parse import urljoin, urlsplit
from bs4 import BeautifulSoup
from openpyxl import load_workbook

OUT = Path(__file__).resolve().parents[1]/'data/minerals.json'
TODAY = dt.datetime.now(dt.timezone(dt.timedelta(hours=9))).date()
YEAR = TODAY.year
BANK = 'https://www.worldbank.org/en/research/commodity-markets'
PINK = 'https://thedocs.worldbank.org/en/doc/74e8be41ceb20fa0da750cda2f6b9e4e-0050012026/related/CMO-Historical-Data-Monthly.xlsx'
WITS = 'https://wits.worldbank.org/trade/comtrade/en/country/JPN/year/{}/tradeflow/Imports/partner/ALL/product/{}'
USGS = 'https://pubs.usgs.gov/periodicals/mcs{0}/mcs{0}-{1}.pdf'
DEMAND = 'https://pvpc.info/analisis/minerales-criticos-energias-limpias/'

LAW = '504CO0000000394'
def fetch(url):
    req=Request(url,headers={'User-Agent':'Mozilla/5.0 (compatible; Mineral statistics; +https://uchinatsu.github.io/)'})
    with urlopen(req,timeout=15) as resp:
        return resp.read(18_000_000)

def html(url):
    return BeautifulSoup(fetch(url).decode('utf-8','replace'),'html.parser')

FX = 'https://www.ecb.europa.eu/stats/eurofxref/eurofxref-hist.xml'


def with_yen(prices, xml):
    # EUR crosses on each ECB business day, then a mean for the metal's month.
    days = defaultdict(dict)
    for row in ET.fromstring(xml).iter():
        day = row.get('time','')
        month = day[:7]
        if month not in prices['months']: continue
        fx = {e.get('currency'):float(e.get('rate')) for e in row if e.get('currency') in ('USD','JPY')}
        if len(fx)==2 and fx['USD']>0:
            value = fx['JPY']/fx['USD']
            if 30 < value < 500: days[month][day]=value
    rates=[]
    for month in prices['months']:
        values=days[month]
        if len(values)<16 or int(max(values)[-2:])<25:
            raise ValueError('Incomplete ECB rates for '+month)
        rates.append(round(sum(values.values())/len(values),6))
    prices.update(fx=FX, rates=rates,
                  yen={name:[round(usd*rate,2) for usd,rate in zip(series,rates)]
                       for name,series in prices['series'].items()})
    return prices


def prices():
    url=PINK
    try:
        for a in html(BANK).select('a[href]'):
            href=urljoin(BANK,a['href'])
            if urlsplit(href).hostname=='thedocs.worldbank.org' and 'cmo-historical-data-monthly.xlsx' in href.lower():
                url=href
                break
    except Exception:
        pass
    book=load_workbook(io.BytesIO(fetch(url)),data_only=True,read_only=True)
    sheet=next(s for s in book if 'monthly prices' in s.title.lower())
    rows=list(sheet.values)
    names=['Copper','Aluminum','Nickel','Zinc','Lead','Tin','Gold','Silver','Platinum']
    cols={}
    for row in rows[:8]:
        for i,c in enumerate(row):
            for n in names:
                if str(c).strip().lower()==n.lower():
                    cols[n]=i
    values=[]
    for row in rows:
        date=str(row[0]).strip().upper()
        if re.fullmatch(r'20\d\dM(0[1-9]|1[0-2])',date) and date<TODAY.strftime('%YM%m'):
            if all(isinstance(row[i],(float,int)) and row[i]>0 for i in cols.values()):
                values.append((date.replace('M','-'),{n:round(row[i],2) for n,i in cols.items()}))
    assert len(cols)==9 and len(values)>=12,(cols,len(values))
    snapshot=dict(period=values[-1][0],url=url,months=[d for d,v in values[-12:]],
                series={n:[v[n] for d,v in values[-12:]] for n in names})

    return with_yen(snapshot, fetch(FX))


def trade(code):
    for y in [YEAR-1,YEAR-2]:
        url=WITS.format(y,code)
        try:
            rows={}
            for tr in html(url).select('tr'):
                fields=[' '.join(c.stripped_strings).strip() for c in tr.select('td')]
                if len(fields)>=7 and fields[:3]==['Japan','Import',code] and fields[4]==str(y):
                    rows[fields[5]]=float(fields[6].replace(',',''))
            total=rows.pop('World')
            assert total>0 and rows and abs(sum(rows.values())/total-1)<.02
            return dict(period=str(y),url=url,total=total,
                        origins=[dict(country=k,amount=v,share=round(v*100/total,1)) for k,v in sorted(rows.items(), key=lambda x:-x[1])[:5] if v>0])
        except Exception as exc:
            if y==YEAR-2: raise
            print('[mineral]',code,y,repr(exc)[:90])

# Ranges are plausibility guards for footnote numbers and unit changes.
LIMITS={'copper':(1000,23,980),'lithium':(1,.29,37),'cobalt':(1,.31,12),
        'nickel':(1,3.9,140),'gold':(1,.0033,.066),'silver':(1,.026,.6),
        'zinc':(1000,13,240),'lead':(1000,4.5,90),'tin':(1,.3,5),
        'graphite':(1,1.8,300),'rare-earths':(1,.39,90)}
def supply(name):
    unit,prod,res=LIMITS[name]
    for edition in (YEAR,YEAR-1):
        url=USGS.format(edition,name)
        try:
            pdf=fetch(url)
            if not pdf.startswith(b'%PDF'): raise ValueError('missing PDF')
            raw=subprocess.run(['pdftotext','-layout','-','-'],input=pdf,stdout=subprocess.PIPE,timeout=10,check=True).stdout.decode()
            line=next(x.strip() for x in raw.splitlines() if re.search(r'World total *\(rounded\)',x,re.I))
            if name=='lithium':
                # Superscript 8 sits on a line above the totals in MCS 2026.
                chunk=raw[raw.index(line):][:440].split('World Resources')[0]
                print('[supply] Li row',' '.join(chunk.split())[:135])
                numbers=re.findall(r'\d{1,5}(?:,\d{3})+',chunk)
                if len(numbers)>=3: line=' '.join(numbers[:3])
            print('[supply]',name,edition,line)
            assert str(edition-1) in raw and 'reserves' in raw.lower()
            fields=re.findall(r'[>]?\d[\d,]*',line)
            assert len(fields)==(5 if name=='copper' else 3)
            def number(field,expected):
                # PDF extraction can join superscript footnotes to the first digit.
                field=field.lstrip('>')
                for i in range(3):
                    part=field[i:]
                    if re.fullmatch(r'[1-9]\d{0,2}(?:,\d{3})*',part):
                        v=int(part.replace(',',''))*unit
                        if .48*expected*1e6 < v < 1.9*expected*1e6:return v
                raise ValueError(field)
            return dict(period=str(edition-1),url=url,production=number(fields[1],prod),
                        prior=number(fields[0],prod),reserves=number(fields[-1],res),floor='>' in line)
        except Exception as exc:
            if edition==YEAR-1: raise
            print('[mineral]',name,edition,repr(exc)[:80])

def demand():
    # IEA Critical Minerals Dataset, STEPS annual demand table as published by PVPC.
    doc=html(DEMAND)
    labels={'Cobre':'copper','Níquel':'nickel','Litio':'lithium','Cobalto':'cobalt','Grafito':'graphite','Tierras raras para imanes':'rare-earths'}
    for table in doc.select('table'):
        rows=[[' '.join(c.stripped_strings) for c in tr.select('th,td')] for tr in table.select('tr')]
        if not rows or rows[0][0]!='Material' or not {'2030','2040','2050'}<=set(rows[0]):continue
        context=' '.join(doc.stripped_strings)
        start=context.find('Demanda mundial total')
        if start<0 or 'STEPS' not in context[start:start+180]:continue
        edition=int(re.search(r'Critical Minerals Dataset (20[0-9]{2})', context[start:start+1500])[1])
        years=[int(x) for x in rows[0][1:]]
        if years[0]!=edition-1:continue
        result={}
        for row in rows[1:]:
            if row[0] not in labels: continue
            values={str(y):float(v.replace('.','').replace(',','.')) for y,v in zip(years,row[1:])}
            assert len(values)==len(years) and all(0<x<200000 for x in values.values())
            result[labels[row[0]]]=values
        if len(result)==6 and result['copper']['2030']>20000:
            return dict(period=str(edition),base=str(years[0]),values=result,url=DEMAND)
    raise ValueError('STEPS demand table unavailable')

def designated():
    urls=['https://laws.e-gov.go.jp/api/1/lawdata/'+LAW,'https://laws.e-gov.go.jp/api/2/law_data/'+LAW+'?response_format=xml']
    for url in urls:
        try:
            text=re.sub(r'<[^>]*>|\s+','',fetch(url).decode())
            group=re.search(r'金属鉱産物（([^（）]{40,550})に限る。',text)[1]
            items=re.split('、|及び',group)
            assert 30<=len(items)<=60 and 'リチウム' in items and 'ニッケル' in items
            return dict(period=str(TODAY),url='https://laws.e-gov.go.jp/law/'+LAW,items=items)
        except Exception as exc:
            print('[mineral] law',repr(exc)[:100])
    raise ValueError('designation unavailable')

def main():
    data=json.loads(OUT.read_text()) if OUT.exists() else {}
    tasks=[('prices','world',prices,()),('critical','japan',designated,()),('demand','steps',demand,())]
    goods=json.loads((OUT.parent/'materials.json').read_text())['goods']
    for group,fn,keys in [('imports',trade,goods),
                          ('supply',supply,LIMITS)]:
        tasks.extend((group,k,fn,(k,)) for k in keys)
    def get(task):
        group,key,func,args=task
        try:
            row=func(*args)
            if row['period']<data.get(group,{}).get(key,{}).get('period',''): raise ValueError('older than cache')
            data.setdefault(group,{})[key]=dict(row,checked=str(TODAY))
            print('[mineral]',key,row['period'],'OK')
        except Exception as exc:
            print('[mineral] retaining',key,repr(exc)[:145])
    with ThreadPoolExecutor(5) as pool:
        list(pool.map(get,tasks))
    tmp=OUT.with_suffix('.tmp')
    tmp.write_text(json.dumps(data,ensure_ascii=False,sort_keys=True,indent=1)+'\n')
    tmp.replace(OUT)
if __name__=='__main__':main()
