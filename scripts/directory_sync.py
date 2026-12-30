"""Supplement the last complete researchmap data with public HU directory records."""
import hashlib
import json
import re
import unicodedata
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from html.parser import HTMLParser
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

URL = "https://researchers.general.hokudai.ac.jp/search/detail.html?lang=ja&systemId=8be54a95ef95b7dd520e17560c007669"
HEADINGS = {
    "研究キーワード": "keywords", "研究分野": "fields",
    "Research Keyword": "keywords", "Research Field": "fields",
    "論文": "papers", "その他活動・業績": "misc", "講演・口頭発表等": "presentations",
    "学術貢献活動": "academic", "社会貢献活動": "social", "メディア報道": "media",
    "共同研究・競争的資金等の研究課題": "projects", "受賞": "awards",
    "所属学協会": "memberships", "委員歴": "committees", "経歴": "career",
    "学歴": "education", "主な担当授業": "teaching",
}
DATE = re.compile(r"(20\d\d)年(?!度)(?:(\d{1,2})月)?(?:(\d{1,2})日)?")
JST = timezone(timedelta(hours=9))


def compact(s):
    return re.sub(r"[\W_]+", "", unicodedata.normalize("NFKC", s).casefold())


class Profile(HTMLParser):
    def __init__(self):
        super().__init__()
        self.groups = defaultdict(list)
        self.key = self.row = self.skip = None
        self.text = []
        self.links = []

    def handle_starttag(self, tag, attrs):
        if tag in ("style", "script", "noscript", "template"):
            self.skip = tag
        if self.skip:
            return
        if tag == "li":
            self.finish()
            self.row, self.link = [], ""
        if tag == "a":
            link = (dict(attrs).get("href") or "").strip()
            self.links.append(link)
            if self.row is not None and not self.link and link.startswith("https://"):
                self.link = link

    def handle_data(self, data):
        s = " ".join(data.split()).strip(" ,")
        if self.skip or not s:
            return
        self.text.append(s)
        heading = s.lstrip("■ ").strip()
        if heading in HEADINGS or s.startswith("■"):
            self.finish()
            self.key = HEADINGS.get(heading)
        elif self.row is not None:
            self.row.append(s)

    def handle_endtag(self, tag):
        if tag == self.skip:
            self.skip = None
        if tag == "li":
            self.finish()

    def finish(self):
        if self.key and self.row:
            self.groups[self.key].append((self.row, self.link))
        self.row = None


def read_profile(raw, english=False):
    doc = Profile()
    doc.feed(raw)
    doc.close()
    doc.finish()
    body = " ".join(doc.text)
    if ("51022446" not in body or ("OkadaNatsuo" if english else "岡田夏男") not in re.sub(r"\s", "", body)
            or "https://researchmap.jp/okada_n" not in body + " ".join(doc.links)):
        raise ValueError("unexpected directory identity or unavailable page")
    if english:
        if not doc.groups["keywords"] or not doc.groups["fields"]:
            raise ValueError("missing English profile sections")
        return doc
    print("[HU] list sizes", {k: len(v) for k, v in doc.groups.items()})
    if len(doc.groups["papers"]) < 10 or len(doc.groups["presentations"]) < 50 or not (
            doc.groups["academic"] or doc.groups["social"] or doc.groups["media"]):
        raise ValueError("incomplete directory or markup change")
    return doc


def parse(raw):
    return read_profile(raw).groups


def iso(match):
    y, m, d = match.groups()
    datetime(int(y), int(m or 1), int(d or 1))
    return "-".join(v.zfill(2) for v in (y, m, d) if v)


def record(key, parts, url):
    # Match the shape used by the Japanese and English lists and detail pages.
    title, *rest = parts
    full = " ".join(parts)
    when = DATE.search(full if key in ("awards","career","education","committees","memberships","teaching")
                       else " ".join(rest))
    start = iso(when) if when else ""
    match = re.search(r"20\d\d年(?:\d+月)?(?:\d+日)?\s*[-–〜～]\s*(" + DATE.pattern + ")", full)
    end = iso(DATE.search(match[1])) if match else ""
    author = venue = role = desc = doi = ""
    if key in ("academic","social","media"):
        tail = [s for s in rest if not DATE.match(s) and not s.isdigit() and s not in ("現在", "-", "査読等")]
        role = tail[0] if tail else ""
        venue = tail[1] if len(tail) > 1 else ""
        desc = " ".join(tail[2:])
    elif key in ("papers","misc","presentations"):
        if not rest:
            return
        author = rest[0].split(", ")[0]
        venue = (" ".join(rest).split(when[0])[0] if when else " ".join(rest[1:])).removeprefix(author).strip(" ,")
        if urlsplit(url).hostname in ("doi.org","dx.doi.org"):
            doi = urlsplit(url).path.lstrip("/")
    elif key == "projects":
        venue = rest[0] if rest and not DATE.match(rest[0]) else ""
    elif key == "awards":
        cols = [s.strip() for s in re.split(r",\s*", " , ".join(parts)) if s.strip()]
        if len(cols) < 3 or not DATE.match(cols[0]):
            return
        venue, title = cols[1:3]
    elif key in ("career","education","memberships","committees","teaching"):
        fields = [s.strip() for s in re.split(r",\s*", " , ".join(parts)) if s.strip()]
        if key == "teaching":
            title = fields[0]
        else:
            fields = [s for s in fields if not DATE.match(s) and s not in ("現在","-","日本国")]
            if not fields:
                return
            if key == "committees" and len(fields) >= 2:
                venue, title = fields[:2]
            else:
                title = " ".join(fields)
    if not compact(title) or len(title) > 600 or DATE.match(title) or len(venue) > 700:
        return
    if not url.startswith("https://") or "researchmap.jp" in url or len(url) > 500:
        url = ""
    def ml(s):
        return {"ja":s, "en":s}
    roles = {"審査・評価":"Review and evaluation", "監修":"Supervision", "講師":"Lecturer"}
    ident = "|".join((key, compact(title), start, compact(venue)))
    # Numeric suffix for the site's existing Hugo, statistics and permalink helpers.
    sid = str(int(hashlib.sha256(ident.encode()).hexdigest()[:18], 16))
    row = dict(id="hu/"+sid, member="okada_n", source="hokudai", title=ml(title),
                authors=ml(author), venue=ml(venue), role={"ja":role,"en":roles.get(role,role)}, desc={"ja":desc, "en":desc.removesuffix("［国際学術貢献］").strip()},
                start=start, end=end, year=int(start[:4]) if start else 0, doi=doi, url=url,
                volume="", number="", page_start="", page_end="",
                peer_reviewed="査読有り" in full, invited="招待講演" in full)
    if key == "projects":
        roles = {"研究代表者":("principal_investigator","Principal investigator"),
                 "研究分担者":("coinvestigator","Co-investigator")}
        labels = {v.strip() for v in re.split(r"[,、]"," , ".join(rest))}
        found = labels.intersection(roles)
        if len(found) == 1:
            label = found.pop()
            row["owner"], label_en = roles[label]
            row["role"] = {"ja":label, "en":label_en}
        if len(rest)>1 and not DATE.search(rest[0]):
            row["desc"] = ml(rest[0])
            row["venue"] = ml(rest[-1].split(",")[0]) if "," in rest[-1] else ml("")
    return row


def same(key, a, b):
    if a["doi"] and a["doi"].casefold() == b.get("doi","").casefold():
        return True
    t = compact(a["title"]["ja"])
    def compatible(v):
        other = compact(v)
        return t == other or (key in ("education","career") and min(len(t),len(other)) >= 8
                              and (t.startswith(other) or other.startswith(t)))
    if not any(compatible(v) for v in b["title"].values()):
        return False
    if key in ("academic","committees","presentations","awards","social","media","teaching","projects","career","education","memberships"):
        precision = min(len(a["start"]),len(b["start"]))
        if precision and a["start"][:precision] != b["start"][:precision]:
            return False
        if key in ("academic", "committees") and a["venue"]["ja"] and b["venue"]["ja"]:
            return compact(a["venue"]["ja"]) == compact(b["venue"]["ja"])
        return True
    return True


def write(path, obj):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(obj, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(path)


def reconcile(data, groups, english, previous):
    """Compare every source record, not just titles first seen after the API cutoff."""
    added, audit, seen = {}, {}, {}
    review = {}
    fingerprints = {}
    def flag(key, reason, ident):
        review.setdefault(key, {}).setdefault(reason, []).append(ident)
    def code(r):
        return r["id"].split("/")[-1]
    for key, rows in groups.items():
        if key in ("keywords", "fields"):
            values = data.setdefault(key, [])
            source = [parts[-1].split(", ")[-1].strip() for parts, _ in rows]
            translations = english.get(key, [])
            n = 0
            for i, value in enumerate(source):
                if not value or any(compact(value) == compact(v["ja"]) for v in values):
                    continue
                en = value
                if len(translations) == len(source):
                    vals = translations[i][0]
                    en = vals[-1] if len(vals)>1 else vals[0].rsplit(", ",1)[-1]
                values.append(dict(ja=value, en=en))
                n += 1
            if n:
                added[key] = n
            for i, val in enumerate(values):
                if compact(val["ja"]) not in {compact(x) for x in source}:
                    flag(key, "stored_only", str(i))
            audit[key] = dict(source=len(rows), stored=len(values), matched=len(rows)-n, added=n,
                              review=sum(map(len,review.get(key,{}).values())))
            continue
        items = data.setdefault(key, [])
        originals = [r for r in items if r.get("source") != "hokudai"]
        items[:] = [r for r in items if r.get("source") != "hokudai"
                    or not any(same(key, r, o) for o in originals)]
        parsed = []
        for index, (parts, url) in enumerate(rows,1):
            try:
                r = record(key, parts, url)
            except (ValueError, IndexError):
                r = None
            if r:
                signature = code(r)
                content = json.dumps([parts,url],ensure_ascii=False)
                stamp = hashlib.sha256(content.encode()).hexdigest()[:24]
                prior = previous.get("fingerprints",{}).get(key,{}).get(signature)
                if prior and prior != stamp:
                    flag(key,"source_changed",signature)
                fingerprints.setdefault(key,{})[signature] = stamp
                parsed.append(r)
            else:
                flag(key, "parse", str(index))
        unmatched = set(range(len(items)))
        missing = []
        updated = 0
        for r in parsed:
            options = [i for i in sorted(unmatched) if same(key, r, items[i])]
            if not options:
                missing.append(r)
                continue
            best = max(options, key=lambda i: (items[i]["id"] == r["id"],
                       compact(items[i]["venue"]["ja"]) == compact(r["venue"]["ja"]),
                       items[i]["start"] == r["start"]))
            unmatched.remove(best)
            old = items[best]
            before = json.dumps(old,sort_keys=True)
            if key == "teaching":
                continue
            if old.get("source") == "hokudai":
                r["id"] = old["id"]
                for field, val in r.items():
                    if val and (not isinstance(val,dict) or val.get("ja")):
                        old[field] = val
            else:
                # Never discard more detailed API-only fields, costs or translations.
                for field in ("doi","end","owner"):
                    if not r.get(field):
                        continue
                    if not old.get(field):
                        old[field] = r[field]
                        if field == "owner":
                            old["role"] = r["role"]
                    elif old[field] != r[field] and not (
                        field == "end" and old[field].startswith(r[field])):
                        flag(key, "conflict_"+field, code(old))
                if not old.get("url") and r["url"] and key in ("academic","media","social"):
                    old["url"] = r["url"]
            if json.dumps(old,sort_keys=True) != before:
                updated += 1
        held, n = [], 0
        for r in missing:
            # Keep source fingerprints for comparison without republishing hidden records.
            if key == "academic" and code(r) in {"4287933760513200119809", "3979217026470872866417"}:
                continue
            # Syllabus listings alone do not establish who taught a course.
            # Keep the direct record authoritative. Never publish mirror-only classes.
            if key == "teaching":
                flag(key, "directory_only", code(r))
                continue
            if not r["start"] or any(x["id"] == r["id"] for x in items):
                held.append(r)
                continue
            # Avoid duplicate historical entries where the university describes the
            # same training/position with a shortened name or different date format.
            overlaps = [i for i in unmatched if items[i].get("start") and r["start"]
                        and items[i]["start"][:7] == r["start"][:7]]
            if (overlaps and len(rows) <= len(items)) or (
                    any(compact(x["title"]["ja"]) == compact(r["title"]["ja"])
                        for x in (items[i] for i in unmatched)) and len(rows) <= len(items)):
                held.append(r)
                continue
            items.append(r)
            n += 1
        for i in sorted(unmatched):
            flag(key, "stored_only", code(items[i]))
        if n:
            added[key] = n
            items.sort(key=lambda x:x.get("start",""), reverse=True)
        # Never infer a deletion from an incomplete mirror.
        seen[key] = sorted(code(r) for r in parsed)
        known = set(previous.get("seen",{}).get(key,[]))
        if previous.get("version") == 2:
            for removed in sorted(known-set(seen[key])):
                flag(key,"disappeared",removed)
        for x in held:
            flag(key,"ambiguous_or_undated",code(x))
        audit[key] = dict(source=len(rows), stored=len(items), matched=len(parsed)-len(missing),
                          added=n, updated=updated, review=sum(map(len,review.get(key,{}).values())))
        if held:
            print("[HU] review",key,[x["title"]["ja"][:75] for x in held])
    absent = [k for k, v in data.items() if v and k not in groups and k in HEADINGS.values()]
    print("[HU] audit", json.dumps(audit,ensure_ascii=False))
    if absent:
        raise ValueError("missing profile sections: "+", ".join(absent))
    return added, audit, seen, review, fingerprints


def load_doc(lang):
    url = URL.replace("lang=ja","lang="+lang)
    req = Request(url, headers={"User-Agent":"NatsuoOkada-Profile/1.0 (+https://uchinatsu.github.io/)"})
    with urlopen(req, timeout=35) as response:
        if urlsplit(response.url).hostname != urlsplit(URL).hostname:
            raise ValueError("unrecognized directory redirect")
        return read_profile(response.read(5_000_000).decode("utf-8"),lang=="en")


def biography(doc, lang, saved=""):
    marker = "研究者基本情報" if lang=="ja" else "Researcher basic information"
    name = "岡田夏男" if lang=="ja" else "OkadaNatsuo"
    for i,label in enumerate(doc.text):
        if label != marker:
            continue
        header = doc.text[max(i-14,0):i]
        if not any(name in re.sub(r"\s","",v) for v in header):
            continue
        # Header can include a long affiliation, job title and line breaks.
        # The biography is the last block before the basic-information heading.
        if saved and compact(" ".join(header)).endswith(compact(saved)):
            return saved
        text = (" " if lang=="en" else "").join(x for x in header if len(x)>70)
        if 100 <= len(text) <= 4000 and "@" not in text and "http" not in text:
            return text
    return ""


def refresh(directory):
    target = directory / "researchmap.json"
    data = json.loads(target.read_text(encoding="utf-8"))
    state = directory / "directorysync.json"
    previous = json.loads(state.read_text(encoding="utf-8")) if state.exists() else {}
    ja = load_doc("ja")
    profile_path = directory / "profile.json"
    profile = json.loads(profile_path.read_text(encoding="utf-8")) if profile_path.exists() else {}
    english = {}
    issues = []
    if profile:
        for lang in ("ja","en"):
            try:
                doc = ja if lang=="ja" else load_doc("en")
                if lang=="en":
                    english = doc.groups
                value = biography(doc,lang,profile["bio"].get(lang, ""))
                if value:
                    if compact(value) != compact(profile["bio"].get(lang, "")):
                        issues.append("bio-changed-"+lang)
                else:
                    issues.append("bio-"+lang)
            except Exception as exc:
                print("[HU] biography not updated",lang,type(exc).__name__)
                issues.append("bio-"+lang)
    before = json.dumps(data, sort_keys=True)
    changes, audit, observed, details, fingerprints = reconcile(data, ja.groups, english, previous)
    if sum(changes.values()) > 35 and previous:
        raise ValueError("large unexpected change, verify directory format before importing")
    for key,prior in previous.get("audit",{}).items():
        if prior["source"] >= 5 and audit.get(key,{}).get("source",0) < prior["source"] * .8:
            raise ValueError("unexpected decrease in "+key)
    for key, row in audit.items():
        if row["review"]:
            issues.append(key)
    print("[HU] additions",changes)
    now = datetime.now(JST).isoformat(timespec="seconds")
    changed = previous.get("changed_at", previous.get("at"))
    if json.dumps(data, sort_keys=True) != before:
        changed = now
        write(target, data)
    write(state, {"version":2, "at":now, "changed_at":changed, "source":URL, "added":changes,
                  "seen":observed, "audit":audit, "review":issues, "details":details, "fingerprints":fingerprints})
    if issues:
        print("::warning title=Partial public profile update::Review "+", ".join(issues))
    return changes
