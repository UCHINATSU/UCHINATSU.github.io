import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
import directory_sync as hu
import site_health as health


class DirectoryTests(unittest.TestCase):
    def test_bio_excludes_long_affiliation(self):
        doc = hu.Profile()
        bio = "First sentence. " * 12 + "Last sentence."
        doc.text = ["Okada Natsuo","Department of Applied Science " * 4,
                    "Assistant Professor",bio,"Researcher basic information"]
        self.assertEqual(hu.biography(doc,"en",bio),bio)
        self.assertNotEqual(hu.biography(doc,"en",bio+" appended text"),bio+" appended text")

    def test_syllabus_does_not_imply_teaching(self):
        rows = {"teaching":[(["Unconfirmed course, 2025年, 学部"],"")]}
        data = {"teaching":[]}
        for _ in range(2):
            changes,audit,_,details,_ = hu.reconcile(data,rows,{},{})
            self.assertEqual(changes,{})
            self.assertEqual(data["teaching"],[])
            self.assertEqual(len(details["teaching"]["directory_only"]),1)

    def test_keys_and_funding(self):
        group = {"projects":[(["Example project","Program","2025年03月 - 2027年03月","Institution, 研究代表者"],"")],
                 "keywords":[(["解析"],"")], "fields":[(["工学, 情報"],"")]}
        data = {}
        en = {"keywords":[(["Analysis"],"")]}
        hu.reconcile(data,group,en,{})
        self.assertEqual(data["keywords"],[{"ja":"解析","en":"Analysis"}])
        self.assertEqual(data["fields"][0]["ja"],"情報")
        project = data["projects"][0]
        self.assertEqual(project["owner"],"principal_investigator")
        self.assertNotIn("total_cost",project)
        project.update(source="researchmap",total_cost=200,owner="coinvestigator")
        change,audit,_,details,_ = hu.reconcile(data,group,en,{})
        self.assertFalse(change)
        self.assertIn("conflict_owner",details["projects"])
        self.assertEqual(project["total_cost"],200)
        self.assertEqual(project["owner"],"coinvestigator")

    def test_decline_undated_and_drop(self):
        with self.assertRaises(ValueError):
            hu.reconcile({"projects":[{"id":"s/1"}]}, {}, {}, {})
        added,audit,seen,details,_ = hu.reconcile({},{"media":[(["Article"],"")]},{},{})
        self.assertFalse(added)
        self.assertEqual(audit["media"]["review"],1)

    def test_disappeared_record_is_not_removed(self):
        data = {}
        _,_,seen,_,_ = hu.reconcile(data,{"media":[(["Article","2026年01月"],"")]},{},{})
        _,_,_,review,_ = hu.reconcile(data,{"media":[]},{},{"version":2,"seen":seen})
        self.assertEqual(review["media"]["disappeared"],seen["media"])
        self.assertEqual(len(data["media"]),1)


class PublishTests(unittest.TestCase):
    def test_incomplete_english(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for lang in ("","en/"):
                p = root/lang/"keywords"
                p.mkdir(parents=True)
                (p/"index.html").write_text('<span id=keyword-0>test</span>')
            data = {"keywords":[{"ja":"test","en":"test"}]}
            health.check_lists(data,root)
            (p/"index.html").write_text("missing")
            with self.assertRaises(ValueError):
                health.check_lists(data,root)

    def test_cache_mismatch(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(health,"PUBLIC",Path(tmp)), \
                patch.object(health,"get_page") as fetch,patch.object(health.time,"sleep"),patch.dict(health.os.environ,{"GITHUB_STEP_SUMMARY":""}):
            proof = Path(tmp)/health.PROOF
            proof.parent.mkdir()
            proof.write_text(json.dumps(dict(run="123",attempt="1",pages={"index.html":health.digest(b"new")})))
            fetch.side_effect = lambda path,run: proof.read_bytes() if path==health.PROOF else b"cached"
            with self.assertRaises(SystemExit):
                health.verify()
            fetch.side_effect = lambda path,run: proof.read_bytes() if path==health.PROOF else b"new"
            health.verify()
