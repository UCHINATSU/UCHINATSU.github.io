"""Refresh only explicitly configured public publisher/repository usage pages.

No sign-in, API keys, or private/blocked data are accessed. Failed or changed pages
retain their last verified snapshot. Social follower snapshots are edited manually.
"""
import json
import re
from datetime import timedelta, timezone
from email.utils import parsedate_to_datetime
from concurrent.futures import ThreadPoolExecutor
from bs4 import BeautifulSoup

JST = timezone(timedelta(hours=9))


def springer(html, previous):
    soup = BeautifulSoup(html, "html.parser")
    text = soup.get_text(" ", strip=True)
    access = re.search(r"(?<!\w)(\d[\d,.]*(?:[kKmM])?)\s+Accesses\b", text)
    updated = re.search(r"Last updated:\s*(.*?\bUTC)\b", text)
    if not access or not updated or "approximate count of unique views and downloads" not in text:
        raise ValueError("Springer metrics not found")
    day = parsedate_to_datetime(updated.group(1)).astimezone(JST).date().isoformat()
    result = dict(previous, accesses=access.group(1), date=day)
    readers = re.search(r"(?<!\w)([\d,]+)\s+Mendeley\b", text)
    score = re.search(r"(?<!\w)([\d,]+)\s+Altmetric\b", text)
    if readers:
        result["mendeley"] = int(readers.group(1).replace(",", ""))
    else:
        result.pop("mendeley", None)
    if score:
        result["score"] = int(score.group(1).replace(",", ""))
    else:
        result.pop("score", None)
    return result


def huscap(html, previous, doi):
    soup = BeautifulSoup(html, "html.parser")
    text = soup.get_text(" ", strip=True)
    if doi.lower() not in text.lower():
        raise ValueError("HUSCAP DOI not confirmed")
    visits = re.search(r"このアイテムのアクセス数\s*[:：]\s*([\d,]+)\s*件\s*[（(]\s*(\d{4}-\d{2}-\d{2})", text)
    if not visits:
        raise ValueError("HUSCAP item access count not found")
    pdfs = []
    for table in soup.find_all("table"):
        rows = table.find_all("tr")
        if not rows:
            continue
        headers = [x.get_text(" ", strip=True) for x in rows[0].find_all(["th","td"])]
        if "閲覧回数" not in headers or "フォーマット" not in headers:
            continue
        count_index = headers.index("閲覧回数")
        format_index = headers.index("フォーマット")
        for row in rows[1:]:
            cells = [x.get_text(" ", strip=True) for x in row.find_all(["th","td"])]
            if len(cells) > max(count_index,format_index) and cells[format_index].lower() == "pdf":
                if not re.fullmatch(r"[\d,]+", cells[count_index]):
                    raise ValueError("HUSCAP PDF count malformed")
                pdfs.append(int(cells[count_index].replace(",", "")))
    if len(pdfs) != 1:
        raise ValueError("Expected one article PDF; retaining prior snapshot")
    return dict(previous, date=visits.group(2), views=int(visits.group(1).replace(",", "")), pdf=pdfs[0])


def refresh(data_dir, fetch):
    path = data_dir / "impact.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    jobs = []
    for doi, row in data["papers"].items():
        pub = row.get("publisher", {})
        if pub.get("kind") == "springer" and pub.get("source") == f"https://link.springer.com/article/{doi}/metrics":
            jobs.append((doi, "publisher", pub, springer))
        repo = row.get("repository", {})
        if re.fullmatch(r"https://eprints\.lib\.hokudai\.ac\.jp/repo/huscap/all/\d+/", repo.get("source", "")):
            jobs.append((doi, "repository", repo, huscap))

    def check(job):
        doi, key, old, parse = job
        try:
            raw = fetch(old["source"])
            new = parse(raw, old, doi) if key == "repository" else parse(raw, old)
            if new["date"] < old["date"]:
                raise ValueError("older snapshot")
            print(f"[impact] {doi} {key}: {new['date']}")
            return doi, key, new, True
        except Exception as error:
            print(f"[impact] {doi} {key}: retaining snapshot ({str(error)[:130]})")
            return doi, key, old, False

    with ThreadPoolExecutor(max_workers=3) as pool:
        results = list(pool.map(check, jobs))
    changed = False
    for doi, key, new, ok in results:
        if data["papers"][doi][key] != new:
            data["papers"][doi][key] = new
            changed = True
    if changed:
        temp = path.with_suffix(".tmp")
        temp.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        temp.replace(path)
    return {kind: {"ok":sum(r[3] for r in results if r[1]==kind),
                   "cached":sum(not r[3] for r in results if r[1]==kind)}
            for kind in sorted({row[1] for row in results})}
