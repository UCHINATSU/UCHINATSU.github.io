"""Supplement the last complete researchmap data with public HU directory records."""
import hashlib
import json
import os
import re
import unicodedata
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from html.parser import HTMLParser
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

URL = "https://researchers.general.hokudai.ac.jp/search/detail.html?lang=ja&systemId=8be54a95ef95b7dd520e17560c007669"
HEADINGS = {
    "論文": "papers", "その他活動・業績": "misc", "講演・口頭発表等": "presentations",
    "学術貢献活動": "academic", "社会貢献活動": "social", "メディア報道": "media",
    "共同研究・競争的資金等の研究課題": "projects", "受賞": "awards",
    "所属学協会": "memberships", "委員歴": "committees", "経歴": "career",
    "学歴": "education", "主な担当授業": "teaching",
}
DATE = re.compile(r"(20\d\d)年(?:(\d{1,2})月)?(?:(\d{1,2})日)?")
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


def parse(raw):
    doc = Profile()
    doc.feed(raw)
    doc.close()
    doc.finish()
    body = " ".join(doc.text)
    if ("51022446" not in body or "岡田夏男" not in re.sub(r"\s", "", body)
            or "https://researchmap.jp/okada_n" not in body + " ".join(doc.links)):
        raise ValueError("unexpected directory identity or unavailable page")
    print("[HU] list sizes", {k: len(v) for k, v in doc.groups.items()})
    if len(doc.groups["papers"]) < 10 or len(doc.groups["presentations"]) < 50 or not doc.groups["academic"]:
        raise ValueError("incomplete directory or markup change")
    return doc.groups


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
    if not when:
        return
    start = iso(when)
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
        venue = " ".join(rest).split(when[0])[0].removeprefix(author).strip(" ,")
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
    ident = "|".join((key, compact(title), start, compact(venue)))
    # Numeric suffix for the site's existing Hugo, statistics and permalink helpers.
    sid = str(int(hashlib.sha256(ident.encode()).hexdigest()[:18], 16))
    return dict(id="hu/"+sid, member="okada_n", source="hokudai", title=ml(title),
                authors=ml(author), venue=ml(venue), role=ml(role), desc=ml(desc),
                start=start, end=end, year=int(start[:4]), doi=doi, url=url,
                volume="", number="", page_start="", page_end="",
                peer_reviewed="査読有り" in full, invited="招待講演" in full)


def same(key, a, b):
    if a["doi"] and a["doi"].casefold() == b.get("doi","").casefold():
        return True
    t = compact(a["title"]["ja"])
    if not any(t == compact(v) for v in b["title"].values()):
        return False
    if key in ("academic","committees","presentations","awards","social","media","teaching"):
        return a["start"][:7] == b["start"][:7] and (
            a["start"] == b["start"] or min(len(a["start"]),len(b["start"])) < 10)
    return True


def merge(data, groups, since):
    changes = defaultdict(int)
    for key, rows in groups.items():
        items = data.setdefault(key, [])
        for parts, url in rows:
            row = record(key, parts, url)
            if not row or row["start"] < since[:len(row["start"])]:
                continue
            old = next((b for b in items if same(key, row, b)), None)
            if old:
                if old.get("source") == "hokudai":
                    row["id"] = old["id"]
                    old.update(row)
                continue
            items.append(row)
            changes[key] += 1
        if changes.get(key):
            items.sort(key=lambda x:x["start"], reverse=True)
    return dict(changes)


def write(path, obj):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(obj, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(path)


def refresh(directory):
    target = directory / "researchmap.json"
    data = json.loads(target.read_text(encoding="utf-8"))
    since = json.loads((directory/"lastsync.json").read_text())["at"][:10]
    req = Request(URL, headers={"User-Agent":"NatsuoOkada-Profile/1.0 (+https://uchinatsu.github.io/)"})
    with urlopen(req, timeout=35) as response:
        if urlsplit(response.url).hostname != urlsplit(URL).hostname:
            raise ValueError("unrecognized directory redirect")
        groups = parse(response.read(5_000_000).decode("utf-8"))
    changes = merge(data, groups, since)
    if sum(changes.values()) > 35:
        raise ValueError("unexpected number of additions; review the directory format")
    print("[HU] additions", changes, "academic records", len(data["academic"]))
    write(target, data)
    write(directory/"directorysync.json", {"at":datetime.now(JST).isoformat(timespec="seconds"),
                                          "source":URL, "added":changes})
    return changes
