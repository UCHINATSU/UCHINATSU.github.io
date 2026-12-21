"""Check public funding feeds. Keep observations separate from reviewed grants."""
import concurrent.futures, json, re, sys, unicodedata
from datetime import datetime, timezone, timedelta
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.parse import urljoin, urlsplit
from html.parser import HTMLParser
import hashlib

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data/fundingfeeds.json"
SOURCES = json.loads((ROOT/"scripts/funding-sources.json").read_text())
TOPIC = re.compile(r'資源|環境|鉱|地熱|金属|選別|機械学習|ロボット|リサイクル|カーボン|水質|循環|計測|海洋|地球|衛星|防災|地盤|AI\b|生成AI|人工知能|地質|探査|データ駆動|地形|さきがけ|研究助成|創発|若手研究|国際共同|二国間|科研費|基盤研究|地盤|気候|センシング|共同研究|産学連携|DX|A-STEP|LOTUS|ASPIRE|e-ASIA|SATREPS|NEXUS|CREST|raw materials|research call|climate',re.I)
IGNORE = re.compile(r'入札参加資格登録|産業廃棄物処理業務|オンライン情報の提供業務|募集説明会情報|決定|採択結果|募集を終了|締め切りまし|募集は終了|終了し|募集終了|選考結果|臨時職員|報告書|委員会|人材募集|過去の|職員の|採用情報|公募一覧|事務処理|入札結果|FAQ|手引|よくある|マニュアル|採択課題|契約締結|既採択|採択者|名簿|経理|採択者|受賞|当選|議事|情報提供業務|ガス購入|機器の購入|機器の調達|年度実績|採択について|説明会の動画|募集要項の記入|サイトマップ|個人情報')
def clean(s):
    return ' '.join(unicodedata.normalize('NFKC',s).split())
class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links=[]; self.href=None; self.buf=[]; self.body=[]; self.skip=False
    def handle_starttag(self,tag,attrs):
        if tag in ('script','style','noscript'): self.skip=True
        if tag=='a':
            self.href=dict(attrs).get('href'); self.buf=[]
    def handle_data(self,s):
        if self.skip:return
        if self.href: self.buf.append(s)
        if s.strip():self.body.append(s.strip())
    def handle_endtag(self,tag):
        if tag in ('script','style','noscript'): self.skip=False
        if tag=='a' and self.href:
            self.links.append((self.href,clean(''.join(self.buf))))
            self.href=None
def parse(html,url,kind,today):
    p=Links();p.feed(html)
    body=clean(' '.join(p.body))
    if len(body)<160 or len(p.links)<3 or re.search('Access denied|Just a moment|Cloudflare Ray ID|403 Forbidden|Request Rejected',body,re.I):
        raise ValueError('no readable listing')
    links={}
    for href,title in p.links:
        if href.startswith('#') or len(title)<7 or len(title)>240 or IGNORE.search(title):continue
        link=urljoin(url,href); u=urlsplit(link)
        if u.scheme!='https' or u.hostname!=urlsplit(url).hostname or u.username or u.password or link.split('#')[0]==url.split('#')[0]:continue
        if re.search(r'20\d\d年度',title) and max(map(int,re.findall(r'(20\d\d)年度',title)))<int(today[:4])-1:continue
        if kind=='index': continue
        if kind=='nedo' and not re.search(r'/koubo/[A-Za-z0-9]+_\d+.*\.html',u.path):continue
        if kind=='jog' and not re.search('/bid/bid_',u.path):continue
        if not TOPIC.search(title):continue
        if kind!='jog' and not re.search(r'募集|予告|公募|公示|提案受付|call for',title,re.I):continue
        links[link]=title
    signature='|'.join(a+' '+b for a,b in p.links if re.search(r'公募|募集|助成|research call|deadline|予告|競争|申請|締切|鉱物|資源|地熱',b,re.I))
    if kind=='aj' and 'AJ-CORE' in body:
        signature=body
    if not signature and not links:raise ValueError('no funding links detected')
    return hashlib.sha256(signature.encode()).hexdigest()[:20],links
def eu_materials():
    # European Commission public Funding & Tenders Search API, cluster 4 subset.
    api='https://api.tech.ec.europa.eu/search-api/prod/rest/search?apiKey=SEDIA&text=raw%20materials&pageSize=50&pageNumber=1'
    query={'bool':{'must':[{'terms':{'type':['1']}},{'terms':{'status':['31094501','31094502']}},{'terms':{'frameworkProgramme':['43108390']}}]}}
    boundary='FundingBoundary2026'
    data=('--'+boundary+'\r\nContent-Disposition: form-data; name="query"; filename="query.json"\r\nContent-Type: application/json\r\n\r\n'+json.dumps(query)+'\r\n--'+boundary+'--\r\n').encode()
    req=Request(api,data=data,headers={'Content-Type':'multipart/form-data; boundary='+boundary,'Accept':'application/json'})
    with urlopen(req,timeout=20) as res:
        page=json.loads(res.read(16000000))
    found={}
    for result in page['results']:
        m=result.get('metadata',{})
        def field(key):
            v=m.get(key,'')
            return str(v[0] if isinstance(v,list) and v else v)
        ref=field('identifier')
        if not re.fullmatch('HORIZON-[A-Za-z0-9.-]+',ref):continue
        title=clean(field('title') or str(result.get('content','')))
        if re.search('raw material|mineral|mining|recycl|critical material|earth observation|remote sensing|circular economy|geolog',title,re.I):
            found['https://ec.europa.eu/info/funding-tenders/opportunities/portal/screen/opportunities/topic-details/'+ref]=title[:200]
    if not found: raise ValueError('No matching EU topics verified')
    return hashlib.sha256(json.dumps(found,sort_keys=True).encode()).hexdigest()[:20],dict(sorted(found.items()))

def check(source,old,now):
    name,url,kind=source
    row=dict(old,name=name,url=url,attempt=now,ok=False)
    try:
        if kind=='eu':
            sig,links=eu_materials()
        else:
            req=Request(url,headers={'User-Agent':'FundingWatch/1.0 (+https://uchinatsu.github.io/funding/)'})
            with urlopen(req,timeout=10) as f:
                if urlsplit(f.url).hostname!=urlsplit(url).hostname:raise ValueError('host changed')
                raw=f.read(3500000)
                charset=f.headers.get_content_charset() or 'utf-8'
            try: html=raw.decode(charset)
            except UnicodeDecodeError: html=raw.decode('cp932',errors='replace')
            sig,links=parse(html,url,kind,now[:10])
        previous={x['url']:x for x in old.get('links',[])}
        found=[]
        for link,title in links.items():
            prev=previous.get(link,{})
            since=prev.get('since',now[:10]) if title==prev.get('title') else now[:10]
            found.append(dict(title=title,url=link,since=since))
        row.update(ok=True,success=now,signature=sig,links=found[:15])
        if old.get('signature') and sig!=old['signature']:row['changed']=now[:10]
    except Exception as exc:
        print('Unavailable:',name,type(exc).__name__,str(exc)[:80])
    print(name, 'read' if row['ok'] else 'not read',len(row.get('links',[])))
    return row
def main():
    now=datetime.now(timezone(timedelta(hours=9))).isoformat(timespec='minutes')
    prev={x['url']:x for x in json.loads(OUT.read_text()).get('sources',[])} if OUT.exists() else {}
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        rows=list(pool.map(lambda s:check(s,prev.get(s[1],{}),now),SOURCES))
    obj=dict(at=now,sources=rows)
    tmp=OUT.with_suffix('.tmp')
    tmp.write_text(json.dumps(obj,ensure_ascii=False,indent=2)+'\n');tmp.replace(OUT)
    total=sum(x['ok'] for x in rows)
    print('Funding sources read:',total,'/',len(rows))
    if not total:print('::warning::No live funding feeds available. Prior results retained.')
if __name__=='__main__':main()
