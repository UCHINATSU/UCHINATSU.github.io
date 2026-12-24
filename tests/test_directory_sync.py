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
        data = {"academic":[{"id":"old","title":{"ja":"Special Issue Editor"},"start":"2025-06-01"}]}
        rows = hu.parse(sample)
        self.assertEqual(hu.merge(data,rows,"2026-12-21"),{"academic":1})
        self.assertEqual(hu.merge(data,rows,"2026-12-21"),{})
        self.assertEqual(data["academic"][0]["venue"]["en"],"Publisher")
        self.assertEqual(data["academic"][1]["id"],"old")
        self.assertEqual(len(data["academic"]),2)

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
