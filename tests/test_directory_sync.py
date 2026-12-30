import sys, os, json, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
import directory_sync as hu
import fetch_researchmap as rm

identity = '岡田　夏男 51022446 https://researchmap.jp/okada_n'
def listing(title,count):
    return '<h2>■ '+title+'</h2><ul>'+''.join('<li>Title'+str(i)+'<br>A; B<br>Journal, 2025年11月25日</li>' for i in range(count))+'</ul>'
sample = identity+listing('論文',18)+listing('講演・口頭発表等',101)+'''
<h3>学術貢献活動</h3><ul>
<li><a href="https://example.org/issue">Guest Editor</a><br>2026年12月23日 - 現在<br>審査・評価<br>査読等<br>Publisher</li>
<li>Special Issue Editor<br>2025年06月01日 - 2025年10月31日<br>監修<br>査読等<br>Journal</li></ul>'''

class Tests(unittest.TestCase):
    def test_merge(self):
        data = {"academic":[{"id":"old","title":{"ja":"Special Issue Editor"},"start":"2025-06-01","venue":{"ja":"Journal"}}]}
        rows = {"academic":hu.parse(sample)["academic"]}
        self.assertEqual(hu.reconcile(data,rows,{},{})[0],{"academic":1})
        self.assertEqual(hu.reconcile(data,rows,{},{})[0],{})
        self.assertEqual(data["academic"][0]["venue"]["en"],"Publisher")
        self.assertEqual(data["academic"][1]["id"],"old")
        self.assertEqual(len(data["academic"]),2)

    def test_academic_visibility(self):
        rows = hu.parse(sample)["academic"]
        data = {"academic":[]}
        original = hu.record
        def with_source_id(key, parts, url):
            row = original(key, parts, url)
            if parts[0] == "Guest Editor":
                row["id"] = "hu/4287933760513200119809"
            return row
        with patch.object(hu, "record", side_effect=with_source_id):
            hu.reconcile(data, {"academic":rows}, {}, {})
        self.assertEqual([r["title"]["ja"] for r in data["academic"]], ["Special Issue Editor"])
        self.assertTrue(hu.parse(sample.replace("学術貢献活動", "社会貢献活動"))["social"])

    def test_conference_year_is_not_event_date(self):
        title = "実験結果"
        parts = [title, "著者", "2026年度春季講演会, 2026年05月30日, 日本語"]
        row = hu.record("presentations",parts,"")
        self.assertEqual(row["start"],"2026-05-30")
        self.assertEqual(row["venue"]["ja"],"2026年度春季講演会")
        older = dict(row, start="2026", id="hu/old")
        original = dict(row, source="researchmap",id="official")
        data = {"presentations":[original,older]}
        hu.reconcile(data, {"presentations":[(parts,"")]}, {}, {})
        self.assertEqual(data["presentations"],[original])

    def test_backdated(self):
        rows = hu.parse(sample)
        data, seen = {}, {}
        hu.reconcile(data,rows,{},{})
        rows["papers"].append((["Late registration","Authors","Journal, 2025年06月"],""))
        self.assertEqual(hu.reconcile(data,rows,{},seen)[0],{"papers":1})
        self.assertEqual(hu.reconcile(data,rows,{},seen)[0],{})

    def test_no_change_keeps_modification_date(self):
        with tempfile.TemporaryDirectory() as tmp,patch.object(hu,'urlopen') as fetch:
            folder = Path(tmp)
            result = fetch.return_value.__enter__.return_value
            result.url = hu.URL
            result.read.return_value = sample.encode()
            (folder/'researchmap.json').write_text('{"academic":[]}')
            (folder/'lastsync.json').write_text('{"at":"2026-12-21T09:16:41+09:00"}')
            self.assertEqual(hu.refresh(folder), {"academic":2,"papers":18,"presentations":101})
            state = folder/'directorysync.json'
            prior = json.loads(state.read_text())
            prior["changed_at"] = "2026-12-24T09:59:25+09:00"
            hu.write(state,prior)
            self.assertEqual(hu.refresh(folder), {})
            self.assertEqual(json.loads(state.read_text())["changed_at"],prior["changed_at"])

    def test_unavailable(self):
        for invalid in ("",identity,sample.replace('51022446','000'),sample.replace("論文","")):
            with self.assertRaises(ValueError):
                hu.parse(invalid)

    def test_failed_sync(self):
        with tempfile.TemporaryDirectory() as tmp,patch.dict(os.environ,{'GITHUB_ACTIONS':'true','RESEARCHMAP_REGISTERED_IP':'0','GITHUB_STEP_SUMMARY':tmp+'/summary'}),patch.object(rm,'DATA',Path(tmp)),patch.object(hu,'urlopen',side_effect=TimeoutError()):
            p = Path(tmp)/"researchmap.json"
            p.write_text('{"academic":[]}')
            (Path(tmp)/'lastsync.json').write_text('{"at":"2026-12-21T09:16:41+09:00"}')
            self.assertEqual(rm.run(),1)
            self.assertEqual(p.read_text(),'{"academic":[]}')
            self.assertFalse((Path(tmp)/"directorysync.json").exists())
            self.assertIn('失敗',Path(tmp+'/summary').read_text())

if __name__ == "__main__":
    unittest.main()
