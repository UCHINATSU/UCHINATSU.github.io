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
    for term in ('補助','支援','助成','事業','交付','給付','奨励','公募','令和','募集'):
        data=get(api,params={'keyword':term,'sort':'created_date','order':'DESC','acceptance':1}).json()
        for r in data['result']:
            def jpday(v):
                return dt.datetime.fromisoformat(v.replace('Z','+00:00')).astimezone(JST).date().isoformat() if v else ''
            out.append(make(r['title'],'https://www.jgrants-portal.go.jp/subsidy/'+r['id'],jpday(r.get('acceptance_start_datetime')),jpday(r.get('acceptance_end_datetime')),'open',r.get('institution_name')))
        time.sleep(.65)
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
BAD=re.compile(r'参加者募集|採択候補者|実施予定先|実施体制の決定|実施先の決定|採択に関する|採択について|採択一覧|採択情報|公募の結果|採択を決定|に決定|の決定について|の選定について|採択のお知らせ|委託先の決定|記入例|専用ページ|会員募集|採択課題|募集の結果|マニュアル|ページトップ|募集.*変更点|採択案件|応募の流れ|公募説明|申請書類|助成者一覧|公募ポスター|応募方法|選後評|贈呈式|助成の手引|不審メール|助成申請システム|採否|採択実績|操作方法|応募フォーム|ガイドライン|お問合せ|募集開始時期|募集サイトはこちら|公募ホームページ|広報誌|財団について|利用をお考え|受付システム|助成webシステム|のご紹介|ホームに戻る|制度の概要|交付決定|公募・選考プロセス|^HOME |^https?://|(?:トップ|home|の検索|の手引き|の研究助成金|公募情報一覧|の概要|事業一覧|予告一覧|公募一覧|情報一覧|表彰式|のご報告|採択課題|のまとめ|助成活動|検索| >)$|grants awarded|grants database|overview|privacy|award recipients|search grants|sign in|apply now|funding and awards|funded projects|applications closed|funding priorities',re.I)
def extract(tree,url,kind):
    if kind in ('erad','umin','jica','table'):
        for tr in tree.xpath('//tr[td]'):
            cells=[textof(c) for c in tr.xpath('./td')]
            if len(cells)<3:continue
            anchors=tr.xpath('.//a[@href]')
            link=next((canonical(urljoin(url,a.get('href'))) for a in anchors if a.get('href','').startswith(('https:','http:','/','./','../','?'))),url) or url
            if kind=='erad':
                if len(cells)<7 or not datejp(cells[0]):continue
                item=make(cells[2],url,datejp(cells[0]),datejp(cells[-1]),'open',cells[1])
                clock=re.search(r'\d{1,2}:\d\d',cells[-1])
                if clock:item['clock']=clock.group(0).zfill(5)
            elif kind=='umin':
                if not anchors or not cells[1] or not cells[0] or len(cells[1])>300:continue
                dates=[datejp(m.group()) for m in DATE.finditer(cells[-1])]
                item=make(cells[1],link,'',dates[-1] if dates else '','',cells[0])
            elif kind=='jica':
                name=max(cells,key=len)
                if not re.search('事業|計画|調査|プロジェクト|業務|強化|案件|支援|対策|協力|プログラム',name) or len(name)>280:continue
                item=make(name,link)
            else:
                if not anchors or not re.search('助成|公募|募集|年度|財団|研究|奨学',textof(tr)):continue
                name=max(cells,key=len)
                if not 9<=len(name)<240:continue
                item=make(name,link)
            if len(item.get('t',''))<4:continue
            item['row']=True
            yield item
        return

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
        if len(context)>440 or len(block.xpath('.//a'))>3:context=title
        prev=block.getprevious()
        if prev is not None and prev.tag in ('dt','h2','h3','h4','h5') and len(textof(prev))<180:context=textof(prev)+' '+context
        if kind=='nedo' and not re.search('/koubo/[a-zA-Z0-9]+_[0-9]+',link):continue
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
        if not 6<=len(title)<=320 or NOISE.search(title) or GENERIC.fullmatch(title) or BAD.search(title):continue
        if len(title)<13 and not re.search(r'20\d\d|第\d|公募|募集|奨励金|助成金',title):continue
        if not fixed and not re.search(r'20\d\d|令和|第\d+|公募|募集|奨学金|研究助成|研究奨励|研究補助|入札公告|補助金|応募要項|^call |award|grants?|fellowship|scholarship|convocatoria|edital|chamada|appel à',title,re.I):continue
        if re.search('^.{0,10}(?:公募情報|募集情報|に関する情報|についてはこちら|公募案内|募集一覧|ホームページ|/助成金|助成金一覧|公募中の課題|申請方法|募集の流れ)$',title):continue
        if kind=='nedo' and not re.search('公募|募集|委託先の選定に係る|入札公告|予告',title):continue
        if kind=='nedo' and re.search('実施.*決定|採択|結果',title):continue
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
        if kind=='nedo' and len(seen)>1:
            dated=[datejp(m.group()) for m in DATE.finditer(textof(tree))]
            if dated and max(dated)<(dt.date.fromisoformat(TODAY)-dt.timedelta(days=365)).isoformat():break
        if len(seen)>=60 and url:raise ValueError('pagination pending')
        if url:time.sleep(.6)

def identity(x):
    return key(x['u'])+(':'+norm(x['t']) if x.get('row') else '')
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
        if x.get('u') and x.get('t'):distinct.setdefault(identity(x),x)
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
            k=identity(item)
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
    # Optional source-checked fields complement live extraction. No personal ranking.
    live={s['name']:s for s in sources}
    extra=json.loads((ROOT/'data/fundingwatch.json').read_text())['items']
    for x in extra:
        n=x['source']
        k=key(x['url'])
        cutoff=x['deadline']
        desc=make(x['title']['ja'],x['url'],x['posted'],cutoff,x['status'],x['agency'])
        if len(cutoff)>10:desc['clock']=cutoff[11:16]
        if x.get('budget'):desc['budget']=x['budget']['ja']
        desc['alt']=x['title']['en']
        desc['verified']=x['verified']
        if k in records:
            if x['verified']>=TODAY or not records[k].get('d'):records[k].update(desc)
            else:records[k].update(alt=desc['alt'])
        else:
            if not cutoff and (dt.date.fromisoformat(TODAY)-dt.date.fromisoformat(x['verified'])).days>45:desc['s']='watch'
            records[k]=dict(desc,via=[n],first=x['verified'],seen=x['verified'])

    for x in old.get('items',[]) if old.get('version')==2 else []:
        k=identity(x)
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
    return {'version':2,'baseline':old.get('baseline',TODAY),'at':NOW,'sources':sources,'items':items}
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
    if not any(s['count']>0 for s in result['sources']):raise RuntimeError('No current data. Keeping previous index.')
    def preview_key(x):
        return (x.get('changed',x['first']),x.get('p','') if x.get('p','')<=TODAY else '',x.get('s')=='open')
    recent=[];names=set()
    for x in sorted(current,key=preview_key,reverse=True):
        if x.get('d','9999')<TODAY or x.get('s')=='watch' or x['via'][0] in names:continue
        if not x.get('p') and not x.get('verified') and not x.get('changed'):continue
        recent.append(x);names.add(x['via'][0])
    summary=dict(new_count=sum(x['first']==TODAY and result['baseline']!=TODAY for x in current),changed_count=sum(x.get('changed')==TODAY for x in current),at=NOW,sources=result['sources'],count=len(result['items']),fresh=len(current),recent=recent[:24])
    print('COUNT',len(result['items']),len(current),flush=True)
    for src in result['sources']:
        rows=[x for x in current if src['name'] in x['via']]
        if rows:print('Example',src['name'],rows[0]['t'][:75],flush=True)
    save(OUT,result)
    save(REPORT,summary)
if __name__=='__main__':main()
