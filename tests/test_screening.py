import json
import tempfile
import unittest
from pathlib import Path
from screening import profile, render, export

class ScreeningTests(unittest.TestCase):
    def case(self, matrix=None):
        sid="ST123456"
        rec=[{"field":f,"text":v,"scope":None,"url":"https://example.org"} for f,v in [
          ("species","Homo sapiens"),("analysis_type","LC-MS"),("sample source","Blood"),("sample type","Blood (plasma)"),("raw data available","Yes"),("units","peak area"),("ms comments","MS/MS spectra of QC samples were acquired.")]]
        factors={"status":"ok","mapping_status":"yes","url":"https://example.org/factors","counts":{"rows":2,"expected_repository_sample_count":2,"nonempty_raw_mapping_fields":2}}
        return profile(sid,rec,[],{"study_title":"Test <script>","number_of_samples":"2"},factors,matrix or [])

    def test_listing_not_access(self):
        s=self.case()
        self.assertEqual(s["eligibility"],"in_scope")
        self.assertEqual(s["resources"]["raw_listing"]["status"],"reported")
        self.assertEqual(s["resources"]["raw_access"]["status"],"unknown")
        self.assertEqual(s["resources"]["raw_ms2"]["status"],"unknown")
        self.assertEqual(s["resources"]["ms2"]["status"],"reported")
        self.assertEqual(s["resources"]["absolute"]["status"],"absent")
        self.assertEqual(s["resources"]["processed"]["status"],"unknown")

    def test_numeric_processing(self):
        s=self.case([{"status":"computed","analysis_id":"AN123456","url":"https://example.org/data","rows":2,"features":4,"scope":"processed table"}])
        self.assertEqual(s["resources"]["processed"]["status"],"verified")
        self.assertEqual(s["capabilities"][2]["state"],"ready")
        self.assertEqual(s["capabilities"][4]["state"],"unknown")

    def test_export(self):
        report={"version":"v1.2-screening","studies":[self.case()]}
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/"screen.json"
            result=export(report,path)
            self.assertTrue(all(path.with_suffix(x).exists() for x in [".json",".html",".csv",".xlsx"]))
            text=result.read_text(encoding="utf8")
            self.assertIn("ST123456",text)
            self.assertIn("https://www.metabolomicsworkbench.org",text)
            self.assertIn("Test &lt;script&gt;",text)
            self.assertIn("screen-table",text)
