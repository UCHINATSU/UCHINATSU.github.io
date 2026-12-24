"""Small machine-readable sync summary and independent deployment check. No AI/API key."""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from hashlib import sha256
from html.parser import HTMLParser
import json
import os
from pathlib import Path
import sys
import time
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
PUBLIC = ROOT / "public"
DATA = ROOT / "data"
JST = timezone(timedelta(hours=9))
PROOF = "portal/site-health.json"
BASE = "https://uchinatsu.github.io/"
PAGES = ("index.html", "stats/index.html", "en/index.html", "en/stats/index.html",
         "teaching/index.html", "en/teaching/index.html")


def read(name):
    return json.loads((DATA / (name+".json")).read_text(encoding="utf-8"))


class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links = set()
        self.ids = set()

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "a":
            self.links.add(attrs.get("href"))
        if "id" in attrs:
            self.ids.add(attrs["id"])


def check_lists(data, root):
    checked = 0
    for lang in ("","en/"):
        for key, rows in data.items():
            if not rows:
                continue
            page = root / lang / key / "index.html"
            view = Links()
            view.feed(page.read_text(encoding="utf-8"))
            if key in ("keywords","fields"):
                for i in range(len(rows)):
                    if key[:-1]+"-"+str(i) not in view.ids:
                        raise ValueError(f"{lang}{key}: missing entry {i}")
                continue
            slugs = [row["id"].split("/")[-1] for row in rows]
            if len(set(slugs)) != len(rows):
                raise ValueError(f"{key}: duplicate permalink")
            for slug in slugs:
                path = f"{lang}records/{key}/{slug}/"
                if "/"+path not in view.links or not (root/path/"index.html").is_file():
                    raise ValueError(f"missing listing or detail: {path}")
                checked += 1
    return checked


def make_report(now, data):
    today = now.date().isoformat()
    direct = read("lastsync")["at"]
    mirror = read("directorysync") if (DATA/"directorysync.json").exists() else {}
    funding = read("fundingdigest")
    metrics = read("impact")
    news = read("labnews")
    partner = read("partners")
    paper_dates = [max((x.get("date","") for x in value.values() if isinstance(x,dict)),default="")
                   for value in metrics["papers"].values()]
    mineral_dates = [item["checked"] for group in read("minerals").values()
                     for item in group.values() if isinstance(item,dict) and "checked" in item]
    status = read("feedchecks") if (DATA/"feedchecks.json").exists() else {}
    totals = read("stats")["totals"]
    audit = mirror.get("audit",{})
    mirror_current = os.getenv("PROFILE_OUTCOME") == "success" and mirror.get("at","")[:10] == today
    report = {
        "built_jst": now.isoformat(timespec="seconds"),
        "run": os.getenv("GITHUB_RUN_ID","local"),
        "attempt": os.getenv("GITHUB_RUN_ATTEMPT","1"),
        "profile_step": os.getenv("PROFILE_OUTCOME","unknown"),
        "researchmap_direct": direct, "directory_checked": mirror.get("at"),
        "counts": {k:len(v) for k,v in data.items()},
        "directory_counts": {k:v["source"] for k,v in audit.items()},
        "added": mirror.get("added",{}) if mirror_current else {},
        "updated": {k:v["updated"] for k,v in audit.items() if v.get("updated") and mirror_current},
        "review": mirror.get("review",[]),
        "exceptions": {k:{reason:len(ids) for reason,ids in reasons.items()}
                       for k,reasons in mirror.get("details",{}).items()},
        "projects_with_amount": totals["available"],
        "amount_source_as_of": direct,
        "feeds":status,
        "news": {"count":len(news),"missing_bodies":sum(not i.get("body") for i in news)},
        "openalex_as_of": read("bibliometrics")[0]["date"],
        "partners":{"as_of":partner.get("date"),"matched":partner["n"],"total":partner["total"]},
        "impact_papers_dated_today":paper_dates.count(today),
        "social_as_of":{k:v.get("date") for k,v in metrics["social"].items()},
        "mineral_checks":{"today":mineral_dates.count(today),"total":len(mineral_dates)},
        "calls":{"at":funding["at"],"count":funding["count"],"fresh":funding["fresh"],
                 "retained":funding["count"]-funding["fresh"],
                 "sources":dict(Counter(i["state"] for i in funding["sources"]))},
    }
    return report


def digest(blob):
    return sha256(blob).hexdigest()


def build():
    data = read("researchmap")
    count = check_lists(data,PUBLIC)
    report = make_report(datetime.now(JST),data)
    report["detail_pages_checked"] = count
    summary = json.dumps(report,ensure_ascii=False,indent=1)+"\n"
    # A saved build is not proof of deployment. Keep the run number for validation.
    if os.getenv("PROFILE_OUTCOME") in ("failure","success"):
        (DATA/"sitehealth.json").write_text(summary, encoding="utf-8")
    report["pages"] = {page:digest((PUBLIC/page).read_bytes()) for page in PAGES}
    (PUBLIC/PROOF).write_text(json.dumps(report,ensure_ascii=False)+"\n",encoding="utf-8")
    print(summary)
    if os.getenv("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"],"a",encoding="utf-8") as out:
            out.write("### 更新確認（公開前）\n\n~~~json\n"+summary+"~~~\n")


def get_page(path, run):
    path = path.removesuffix("index.html")
    req = Request(BASE+path+"?check="+run,headers={"Cache-Control":"no-cache",
                  "User-Agent":"NatsuoOkada-site-health/1.0"})
    with urlopen(req,timeout=10) as res:
        if not res.url.startswith(BASE) or res.status!=200:
            raise ValueError("unexpected response")
        return res.read(8_000_000)


def verify():
    proof = (PUBLIC/PROOF).read_bytes()
    report = json.loads(proof)
    expected = {PROOF:digest(proof), **report["pages"]}
    def matches(path):
        try:
            return digest(get_page(path,report["run"]+"-"+report["attempt"])) == expected[path]
        except (OSError,ValueError) as exc:
            print(path,type(exc).__name__)
            return False
    pending = list(expected)
    for delay in (0,5,10,20,35,45):
        if delay:
            time.sleep(delay)
        with ThreadPoolExecutor(max_workers=3) as pool:
            pending = [p for p,ok in zip(pending,pool.map(matches,pending)) if not ok]
        if not pending:
            print("Public report, Japanese and English home, statistics and teaching match build",report["run"])
            if os.getenv("GITHUB_STEP_SUMMARY"):
                with open(os.environ["GITHUB_STEP_SUMMARY"],"a",encoding="utf-8") as out:
                    out.write("\n公開照合済み（日英トップ・統計・授業・更新記録）\n")
            return
        print("Still unverified:",pending)
    raise SystemExit("Public deployment not confirmed: "+", ".join(pending))


if __name__ == "__main__":
    {"build":build, "verify":verify}[sys.argv[1]]()
