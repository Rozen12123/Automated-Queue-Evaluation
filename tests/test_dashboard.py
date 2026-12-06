import csv
import json
import tempfile
import unittest
from pathlib import Path

from dashboard import validate_input
from dashboard_report import render_report,write_csv,link,csvsafe


def fixture():
    scores={k:{"yes":1,"no":0,"unknown":1,"total":2,"coverage_percent":50,"known_only_percent":100,"lower_bound_percent":50,"upper_bound_percent":100} for k in ("documentation","fitness","quality")}
    return {"version":"v1.0-online-prototype","atomic_rule_count":1,"studies":[{"study_id":"ST123456","title":"<script>alert(1)</script>","scores":scores,"parents":[{"id":"A1","dimension":"Example","name":"Question","atomic_checks":1,"yes":1,"no":0,"unknown":0}],"gates":{},"checks":[{"id":"A1.1","parent":"A1","kind":"documentation","criterion":"Test","status":"yes","score":1,"reason":"Test","evidence":[{"url":"https://example.org/source?a=1&b=2","quote":"<script>bad</script>","field":"test"}]}]}]}


class DashboardTests(unittest.TestCase):
    def test_input(self):
        self.assertEqual(validate_input({"studies":"st123456, ST123456；ST654321","calls":2}),(["ST123456","ST654321"],2))
        for value in [{"studies":"../x","calls":2},{"studies":"ST123456","calls":True},{"studies":"ST123456","calls":11}]:
            with self.assertRaises(ValueError):validate_input(value)

    def test_report_escape_and_links(self):
        result=render_report(fixture(),"run",(".json",".csv"))
        self.assertIn("run.csv",result)
        self.assertIn("https://example.org/source?a=1&amp;b=2",result)
        self.assertIn("&lt;script&gt;bad&lt;/script&gt;",result)
        self.assertNotIn("<script>alert(1)</script>",result)
        self.assertNotIn("href=",link("javascript:alert(1)"))

    def test_csv(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"run.csv"
            write_csv(fixture(),p)
            with p.open(encoding="utf-8-sig",newline="") as f:r=list(csv.DictReader(f))
            self.assertEqual(r[0]["study_id"],"ST123456")
            self.assertEqual(r[0]["score"],"1")
            self.assertEqual(csvsafe("=1+1"),"'=1+1")


if __name__=="__main__":unittest.main()
