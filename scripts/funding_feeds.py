"""Scheduled public funding index. No personal profile, field, value or eligibility filter."""
import concurrent.futures, datetime as dt, hashlib, json, re, threading, time, unicodedata
from collections import defaultdict
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit, urljoin, parse_qsl, urlencode
import requests
from lxml import html

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'static/portal/funding-index.json'
REPORT=ROOT/'data/fundingdigest.json'
SOURCES=json.loads((ROOT/'scripts/funding-sources.json').read_text())
JST=dt.timezone(dt.timedelta(hours=9))
NOW=dt.datetime.now(JST).isoformat(timespec='minutes')
TODAY=NOW[:10]
HEADERS={'User-Agent':'ResearchFundingIndex/2.0 (+https://uchinatsu.github.io/funding/)','Accept-Language':'ja,en;q=0.8'}
LOCKS=defaultdict(threading.Lock)
def clean(t):
    return ' '.join(unicodedata.normalize('NFKC',str(t or '')).split())
def canonical(url):
    p=urlsplit(url)
    if p.scheme not in ('https','http') or not p.hostname or p.username or p.password:return ''
    args=[(k,v) for k,v in parse_qsl(p.query,keep_blank_values=True) if not k.lower().startswith(('utm_','fbclid','gclid','phpsessid','jsessionid'))]
    return urlunsplit((p.scheme,p.netloc.lower(),p.path,urlencode(args),''))
def key(url):
    return re.sub(r'(/index\.html?|/)$','',canonical(url).split('://')[-1])
def iso(s):
    v=clean(s)
    for fmt in ('%Y-%m-%d','%m/%d/%Y','%d/%m/%Y','%Y/%m/%d'):
        try:return dt.datetime.strptime(v[:10],fmt).date().isoformat()
        except ValueError:pass
    return ''
def get(url,post=False,**kw):
    with LOCKS[urlsplit(url).hostname]:
        r=requests.request('POST' if post else 'GET',url,headers=HEADERS,timeout=(6,18),**kw)
        r.raise_for_status()
        return r
def make(title,url,posted='',due='',status='',agency=''):
    return {k:v for k,v in dict(t=clean(title),u=canonical(url),p=iso(posted),d=iso(due),s=status,a=clean(agency)).items() if v}
def usa(out):
    seen=set()
    while True:
        data=get('https://api.grants.gov/v1/api/search2',True,json=dict(rows=200,startRecordNum=len(seen),oppStatuses='forecasted|posted',sortBy='openDate|desc')).json()['data']
        n=len(seen)
        for r in data['oppHits']:
            ref=str(r['id'])
            if ref in seen or not ref.isdigit():continue
            seen.add(ref)
            out.append(make(r['title'],'https://www.grants.gov/search-results-detail/'+ref,r.get('openDate'),r.get('closeDate'),'forecast' if r.get('oppStatus')=='forecasted' else 'open',r.get('agencyName') or r.get('agencyCode')))
        if len(seen)>=int(data['hitCount']):break
        if len(seen)==n:raise ValueError('incomplete page')
        time.sleep(.28)
def eu(out):
    endpoint='https://api.tech.ec.europa.eu/search-api/prod/rest/search'
    q={'bool':{'must':[{'terms':{'type':['1','2','8']}},{'terms':{'status':['31094501','31094502']}}]}}
    files={k:(k+'.json',json.dumps(v),'application/json') for k,v in [('query',q),('languages',['en'])]}
    page=1
    seen=set()
    while True:
        data=get(endpoint,True,params=dict(apiKey='SEDIA',text='***',pageSize=100,pageNumber=page),files=files).json()
        n=len(seen)
        for r in data['results']:
            m=r.get('metadata',{})
            def field(k):
                v=m.get(k,'')
                return clean(v[0] if isinstance(v,list) and v else v)
            ref=field('identifier')
            title=field('title') or clean(r.get('content'))
            if not ref or not title or ref in seen:continue
            seen.add(ref)
            url='https://ec.europa.eu/info/funding-tenders/opportunities/portal/screen/opportunities/topic-details/'+requests.utils.quote(ref,safe='-_.')
            due=field('deadlineDate')
            if len(m.get('deadlineDate',[]))>1 and isinstance(m.get('deadlineDate'),list):due=''
            out.append(make(title,url,field('startDate') or field('publicationDate'),due,{'31094501':'forecast','31094502':'open'}.get(field('status'),''),ref))
        if page*100>=int(data['totalResults']):break
        if len(seen)==n:raise ValueError('repeated EU page')
        page+=1
        time.sleep(.25)
def jgrants(out):
    api='https://api.jgrants-portal.go.jp/exp/v1/public/subsidies'
    data=get(api,params={'keyword':'','sort':'created_date','order':'DESC','acceptance':1}).json()
    for r in data['result']:
        out.append(make(r['title'],'https://www.jgrants-portal.go.jp/subsidy/'+r['id'],r.get('acceptance_start_datetime'),r.get('acceptance_end_datetime'),'open'))
    if data.get('metadata',{}).get('resultset',{}).get('count',len(out))!=len(out):raise ValueError('partial public list')
# Identify calls by document type only, never by scientific topic or applicant.
CALL=re.compile(r'公募|助成|奨励金|奨学|研究費|採択課題の募集|募集|委託[業研]|調達|企画競争|入札|プロポーザル|共同利用|共同研究|研究支援|研究資金|支援事業|提案受付|利用課題|派遣事業|国際交流事業|研究事業|補助金|補助事業|アワード|顕彰|懸賞|表彰|賞候補|申請受付|応募受付|call for |funding opportunit|fellowship|grant[s ]|scholarship|award[s ]|bursar|invitation to|request for proposal|apply for|appel[s]? [àa]|convocatoria|chamada[s]? |concurso|edital|förderung|ausschreibung|募集要項',re.I)
NOISE=re.compile(r'採択結果|募集結果|選考結果|審査結果|採択課題一覧|採択者一覧|採択課題の決定|採用結果|入札結果|落札|過去の|よくある|事務処理|終了しました|募集終了|公募終了|公募は終了|締め切りました|報告書|採用情報|職員募集|入札参加資格|職員の募集|教員公募|応募書類の書き方|個人情報|サイトマップ|取扱要領|事務マニュアル|受賞者|採用職種|プライバシー|funded projects|closed calls|previous calls|past opportunities|privacy policy|^how to apply|^apply now|^see all|^view all|^read more|^home$|^ログイン',re.I)
GENERIC=re.compile(r'^(?:公募|募集|助成金?|研究助成|研究費|入札|調達|補助金|入札・契約|助成事業|公募・募集|入札・公募|公募・採択|共同利用・共同研究)(?:情報|のお知らせ|ニュース|案内|一覧|要項|情報一覧|について|事業|概要|制度|のご案内|情報はこちら)?$|^(?:詳しくはこちら|詳細|応募|募集要項|申請書|詳細はこちら|公募要領|ホーム|次へ|前へ|こちら|公募中|募集中|募集案内|応募方法|応募要項|要項|お知らせ|募集概要|募集要領|事業概要|公募一覧|公募情報|詳細を見る|More|Funding opportunities|Find funding|Apply for funding|Funding schemes|Grants and funding|Grant opportunities|View opportunity|Learn more|Call for proposals|[0-9年度./ -]+)$',re.I)
DATE=re.compile(r'(20\d\d|令和\s*\d{1,2})\s*[年./-]\s*(\d{1,2})\s*[月./-]\s*(\d{1,2})日?')
def datejp(text):
    m=DATE.search(text)
    if not m:return ''
    y,a,b=m.groups()
    try:return dt.date(int(y) if y.isdigit() else 2018+int(y[2:]),int(a),int(b)).isoformat()
    except ValueError:return ''
def textof(el):return clean(' '.join(el.itertext()))
def document(url):
    r=get(url)
    if 'pdf' in r.headers.get('content-type','').lower() or len(r.content)>12000000:raise ValueError('not an HTML index')
    encoding=requests.utils.get_encodings_from_content(r.content[:3500].decode('ascii','ignore')) if hasattr(requests.utils,'get_encodings_from_content') else []
    enc=(encoding[0] if encoding else r.encoding if r.encoding and r.encoding.lower()!='iso-8859-1' else 'utf-8')
    try:body=r.content.decode(enc)
    except (LookupError,UnicodeError):body=r.content.decode('cp932',errors='replace')
    tree=html.fromstring(body)
    for x in tree.xpath('//nav|//footer|//script|//style|//noscript|//aside|//form//select|//*[@role="navigation"]|//*[contains(@class,"breadcrumb") or @id="footer" or @id="gnav" or @id="global-nav"]'):x.drop_tree()
    if len(textof(tree))<70 or re.search('Just a moment|Access Denied|Request Rejected|Page not found|404 Not Found',tree.findtext('.//title') or '',re.I):raise ValueError('no public index')
    return tree,r.url
def extract(tree,url,kind):
    main=tree.xpath('//main|//*[@id="main" or @id="contents" or @role="main"]')
    root=main[0] if main else tree
    for a in root.xpath('.//a[@href]'):
        href=a.get('href','').strip()
        if not href or href.startswith(('#','javascript:','mailto:')):continue
        link=canonical(urljoin(url,href))
        if not link or key(link)==key(url) or re.search(r'\.(?:docx?|xlsx?|pptx?|zip|png|jpg|gif|csv|xml)(?:\?|$)',link,re.I):continue
        title=textof(a) or clean(a.get('title'))
        block=next((b for b in a.iterancestors() if b.tag in ('tr','li','article','dd','p','section')),a.getparent())
        context=textof(block)
        if len(context)>650:context=title
        prev=block.getprevious()
        if prev is not None and prev.tag in ('dt','h2','h3','h4','h5') and len(textof(prev))<180:context=textof(prev)+' '+context
        if kind=='nedo' and '/koubo/' not in link:continue
        if kind=='jog' and '/bid/bid_' not in link:continue
        if kind=='uk' and not re.search(r'/opportunity/[\w-]+/',link):continue
        if kind=='jica' and not re.search('detail|data|notice|announce|pdf',link):continue
        if kind=='osaka' and not re.search('/researchinfo/info/.+',link):continue
        if kind=='umin' and not re.search('detail|show|view|[?&]id=',link):continue
        fixed=kind in ('nedo','jog','uk','osaka','umin') or (kind=='jica' and ('detail' in link or '.pdf' in link))
        if not fixed and not CALL.search(title) and not (len(context)<360 and CALL.search(context) and (block.tag in ('tr','article','dd') or kind=='foundation')):continue
        if (len(title)<6 or GENERIC.fullmatch(title) or re.match(r'^(?:pdf|こちら|詳細|募集要項|要項を見る|公募要領|応募要項|ダウンロード)',title,re.I)) and len(context)<220 and CALL.search(context):
            title=context
        title=re.sub(r'\s*(?:\(?PDF[：:／ /0-9.,KkMmBb]*\)?|新しいウィンドウで開く|別ウィンドウで開く|外部サイトへ移動します)$','',title).strip()
        if not 6<=len(title)<=380 or NOISE.search(title) or GENERIC.fullmatch(title):continue
        if not fixed and not CALL.search(title) and block.tag not in ('tr','article','dd'):continue
        if re.search('募集終了|公募終了|終了しました|締め切りました|受付終了',context):continue
        deadline=re.search(r'(?:締[め]?切[り]?|提出期限|応募期限|必着日|受付期限|申請期限|募集期限)[^0-9令]{0,12}('+DATE.pattern+r')',context)
        due=datejp(deadline.group(1)) if deadline else ''
        post=datejp(context[:28]) if DATE.match(context) else ''
        if post==due:post=''
        if kind=='uk':
            for tag in block.xpath('.//time[@datetime]'):
                if re.search('closing',textof(tag.getparent().getparent()),re.I):due=iso(tag.get('datetime'))
        if post and post<TODAY and (dt.date.fromisoformat(TODAY)-dt.date.fromisoformat(post)).days>365 and not due:continue
        if due and due<TODAY:continue
        if re.search('募集予告|公募予告|公募の予告|予告|予備告知|pre-announcement|forthcoming',title,re.I):status='forecast'
        else:status=''
        yield make(title,link,post,due,status)
def crawl(url,kind,out):
    seen=set()
    while url and url not in seen:
        seen.add(url)
        tree,final=document(url)
        out.extend(extract(tree,final,kind))
        url=''
        if kind not in ('nedo','osaka','uk','jog','jica','pages'):break
        for a in tree.xpath('//a[@href]'):
            if not (a.get('rel')=='next' or re.fullmatch(r'(次へ|次のページへ?|次|Next|Next page|次ページ|次の\d+件)\s*[＞›»→>]*',textof(a),re.I)):continue
            target=canonical(urljoin(final,a.get('href')))
            if target and urlsplit(target).netloc==urlsplit(final).netloc and urlsplit(target).path==urlsplit(final).path:
                url=target;break
        if len(seen)>=40 and url:raise ValueError('pagination pending')
        if url:time.sleep(.6)

def check(src):
    name,url,kind,group=src
    found=[]
    row={'name':name,'url':url,'group':group,'kind':kind}
    try:
        api={'usa':usa,'eu':eu,'jgrants':jgrants}.get(kind)
        if api:api(found)
        else:crawl(url,kind,found)
        row['state']='ok' if found else 'empty'
    except Exception as exc:
        row['state']='partial' if found else 'error'
        print('Issue',name, type(exc).__name__,str(exc).split(' for url:')[0][:80],flush=True)
    distinct={}
    for x in found:
        if x.get('u') and x.get('t'):distinct.setdefault(key(x['u']),x)
    row['count']=len(distinct)
    print('Read',name,row['state'],len(distinct),flush=True)
    return row,list(distinct.values())
def norm(t):
    t=clean(t).lower()
    t=re.sub('^20[0-9][0-9][./年-][0-9]{1,2}[./月-][0-9]{1,2}日?','',t)
    return re.sub(r'[\W_]+','',t)
def merge(scans,old):
    oldsrc={s['name']:s for s in old.get('sources',[])}
    records={};sources=[];lookup={}
    for row,entries in scans:
        name=row['name']
        if row['state']=='ok':row['success']=NOW
        elif name in oldsrc and oldsrc[name].get('success'):row['success']=oldsrc[name]['success']
        sources.append(row)
        for item in entries:
            k=key(item['u'])
            t=norm(item['t'])
            if len(t)>=20 and row['kind'] not in ('eu','usa','jgrants') and re.search(r'20\d\d|令和|第\d+',t):
                k=lookup.setdefault(t,k)
            if k in records:
                match=records[k]
                if name not in match['via']:match['via'].append(name)
                for field in ['p','d','s','a']:
                    if item.get(field) and not match.get(field):match[field]=item[field]
            else:
                records[k]=dict(item,via=[name],seen=TODAY,first=TODAY)
    live={s['name']:s for s in sources}
    for x in old.get('items',[]):
        k=key(x['u'])
        match=records.get(k) or records.get(lookup.get(norm(x['t'])))
        if match:
            match['first']=x['first']
            if any(match.get(f)!=x.get(f) for f in ('t','d','s')):match['changed']=TODAY
            elif x.get('changed'):match['changed']=x['changed']
            continue
        prior=[live[n] for n in x['via'] if n in live]
        if not prior:continue
        age=(dt.date.fromisoformat(TODAY)-dt.date.fromisoformat(x['seen'])).days
        if age<=90 or any(r['state']!='ok' for r in prior):
            records[k]=dict(x,stale=True)
    items=list(records.values())
    items.sort(key=lambda x:(not x.get('stale'),x.get('changed') or x['first'],x.get('p','')),reverse=True)
    return {'at':NOW,'sources':sources,'items':items}
def save(file,obj):
    file.parent.mkdir(exist_ok=True,parents=True)
    tmp=file.with_suffix('.tmp')
    tmp.write_text(json.dumps(obj,ensure_ascii=False,separators=(',',':'))+'\n')
    tmp.replace(file)
def main():
    assert len({x[0] for x in SOURCES})==len(SOURCES)
    old=json.loads(OUT.read_text()) if OUT.exists() else {}
    with concurrent.futures.ThreadPoolExecutor(max_workers=10) as pool:
        result=merge(list(pool.map(check,SOURCES)),old)
    current=[x for x in result['items'] if not x.get('stale')]
    if not current:raise RuntimeError('No current data. Keeping previous index.')
    summary=dict(at=NOW,sources=result['sources'],count=len(result['items']),fresh=len(current),recent=[x for x in current if x.get('p') or x.get('changed') or x['first']!=old.get('at','')[:10]][:24])
    print('COUNT',len(result['items']),len(current),flush=True)
    for src in result['sources']:
        rows=[x for x in current if src['name'] in x['via']]
        if rows:print('Example',src['name'],rows[0]['t'][:75],flush=True)
    save(OUT,result)
    save(REPORT,summary)
if __name__=='__main__':main()
