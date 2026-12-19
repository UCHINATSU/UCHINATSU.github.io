"""Match public profile papers to OpenAlex by DOI, then group co-author affiliations."""
import json
import re
from datetime import datetime
from collections import defaultdict, Counter
from urllib.parse import urlencode
from fetch_updates import DATA, JST, ORCID, fetch

LOCATIONS = json.loads((DATA.parent / 'scripts/locations.json').read_text(encoding='utf8'))
FIELDS = 'id,doi,publication_year,authorships,open_access,cited_by_count,title,type'


def doi(raw):
    return re.sub(r'^(?:https?://(?:dx\.)?doi.org/|doi:\s*)', '', (raw or '').strip().lower())


def extract(work, author):
    people = work.get('authorships') or []
    def mine(row):
        a = row.get('author') or {}
        return a.get('id') == author or (a.get('orcid') or '').endswith('/'+ORCID)
    owner = next((p for p in people if mine(p)), None)
    if not owner:
        return None
    sites, overseas, people_ids = {}, set(), set()
    for person in people:
        if mine(person):
            continue
        pid = person['author'].get('id')
        if pid:
            people_ids.add(pid)
        for inst in person.get('institutions', []):
            cc = inst.get('country_code')
            if not cc or cc == 'JP' or not re.fullmatch('[A-Z]{2}',cc):
                continue
            if not inst.get('display_name'):
                continue
            if pid:
                overseas.add(pid)
            sites[inst.get('id') or inst['display_name']] = [cc,inst['display_name']]
    return dict(sites=sites, first=owner['author_position']=='first',
                oa=work['open_access']['is_oa'] is True, cited=int(work['cited_by_count']),
                team=len(people), people=sorted(people_ids), abroad=sorted(overseas))


def update(papers, author, cached):
    keys = list(dict.fromkeys(doi(p.get('doi')) for p in papers if doi(p.get('doi'))))
    if not keys:
        raise ValueError('no articles with DOIs')
    works = {}
    for i in range(0,len(keys),25):
        query = urlencode({'filter':'doi:'+'|'.join(keys[i:i+25]),'select':FIELDS,'per_page':50})
        response = json.loads(fetch('https://api.openalex.org/works?'+query))
        for w in response['results']:
            ident = doi(w.get('doi'))
            if ident in keys:
                detail = extract(w, author)
                if detail:
                    works[ident] = detail
    if not works or (set(cached) & set(keys))-set(works):
        raise ValueError('incomplete OpenAlex results')
    return dict(date=datetime.now(JST).date().isoformat(),works=works)


def aggregate(papers, cache):
    records = cache.get('works',{})
    country = defaultdict(set)
    inst = defaultdict(Counter)
    foreign, active, people, abroad = set(), set(), set(), set()
    cites, open_count, first, largest = [], 0, 0, 0
    used = set()
    papers_per_person = Counter()
    by_year = defaultdict(set)
    for paper in papers:
        key = doi(paper.get('doi'))
        if key not in records or key in used:
            continue
        used.add(key)
        row = records[key]
        sid = paper['id'].split('/')[-1]
        if row['sites']:
            foreign.add(sid)
        for iid,(cc,name) in row['sites'].items():
            active.add(iid)
            inst[cc][name] += 1
            country[cc].add(sid)
        open_count += int(row['oa'])
        first += int(row['first'])
        largest = max(largest, row['team'])
        people.update(row['people'])
        papers_per_person.update(set(row['people']))
        if paper.get('year'):
            by_year[paper['year']].update(row['people'])
        abroad.update(row['abroad'])
        cites.append(dict(sid=sid,cited=row['cited']))
    n = len(used)
    previous, timeline = set(), []
    for year, ids in sorted(by_year.items()):
        timeline.append(dict(year=year, new=len(ids - previous), returning=len(ids & previous)))
        previous.update(ids)
    recurring = sum(count >= 2 for count in papers_per_person.values())
    collaboration = dict(repeat=recurring,
                         share=round(100 * recurring / max(len(people),1), 1),
                         frequent=sum(count >= 5 for count in papers_per_person.values()),
                         maximum=max(papers_per_person.values(), default=0),
                         timeline=timeline)
    countries = []
    for cc, ids in sorted(country.items(),key=lambda kv:(-len(kv[1]),kv[0])):
        loc = LOCATIONS.get(cc,dict(ja=cc,en=cc))
        countries.append(dict(code=cc,location=loc,ids=sorted(ids),count=len(ids),
                              institutes=[dict(name=name,count=count) for name,count in inst[cc].most_common()]))
    return dict(date=cache.get('date',''),n=n,total=len(papers),collaboration=collaboration,international=len(foreign),
                percentage=round(len(foreign)*100/max(n,1),1),countries=countries,
                institutes=len(active),people=len(people),abroad=len(abroad),largest=largest,
                first=first,oa=open_count,top=sorted(cites,key=lambda item:-item['cited'])[:3])


def build(refresh):
    path = DATA/'paperinfo.json'
    cache = json.loads(path.read_text(encoding='utf8')) if path.exists() else {}
    data = json.loads((DATA/'researchmap.json').read_text(encoding='utf8'))
    if refresh:
        try:
            author = json.loads((DATA/'bibliometrics.json').read_text(encoding='utf8'))[0]['author']
            cache = update(data['papers'],author,cache.get('works',{}))
            path.write_text(json.dumps(cache, ensure_ascii=False,indent=1)+'\n',encoding='utf8')
        except Exception as exc:
            print(f'[partners] using previous affiliations: {exc}')
    rows = aggregate(data['papers'],cache)
    (DATA/'partners.json').write_text(json.dumps(rows, ensure_ascii=False,indent=1)+'\n',encoding='utf8')
    print(f"[partners] {rows['n']}/{rows['total']} matched, {rows['international']} international, {len(rows['countries'])} countries")


if __name__=='__main__':
    import sys
    build('--refresh' in sys.argv)
