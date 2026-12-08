import unittest
from screening import apply_basic_presence
from screening_view import eligibility_chart
def r(k,v):
    return {"field":k,"text":v,"url":"https://example.org/api","scope":None}
class BasicPresenceTests(unittest.TestCase):
    def run_case(self,rr):
        return apply_basic_presence({"gates":{"human":"fail","blood":"fail","lcms":"fail"}},rr)
    def test_lcms_pass_other_platforms_fail(self):
        for species,matrix,platform in [("Homo sapiens","Placenta","LC-MS"),("Mus musculus","Liver","UHPLC-MS/MS"),("Human","Urine","HPLC-MS")]:
            p=self.run_case([r("species",species),r("sample type",matrix),r("analysis_type",platform)])
            self.assertEqual(p["eligibility"],"in_scope")
            self.assertEqual(p["basic_found"],3)
            self.assertEqual(p["legacy_scope_gates"]["blood"],"fail")
    def test_non_lcms_platform_has_information_but_fails(self):
        for platform in ("NMR","MS(Dir. Inf.)","GC-MS"):
            p=self.run_case([r("species","Human"),r("sample source","Blood"),r("analysis_type",platform)])
            self.assertEqual(p["eligibility"],"out_of_scope")
            self.assertEqual(p["basic_presence"]["platform"]["score"],1)
            self.assertEqual(p["lcms_gate"]["status"],"fail")
        p=self.run_case([r("species","Human"),r("sample source","Blood"),r("analysis_type","not LC-MS")])
        self.assertEqual(p["eligibility"],"out_of_scope")
        p=self.run_case([r("species","Human"),r("sample source","Blood"),r("analysis_type","LC-MS"),r("analysis_type","GC-MS")])
        self.assertEqual(p["eligibility"],"in_scope")
    def test_missing_and_placeholder(self):
        p=self.run_case([r("species","Homo sapiens"),r("sample source","Blood"),r("analysis_type","Unknown")])
        self.assertEqual(p["eligibility"],"out_of_scope");self.assertEqual(p["basic_found"],2)
        self.assertEqual(p["basic_presence"]["platform"]["score"],0)
        self.assertEqual(self.run_case([])["basic_found"],0)
    def test_source_fallback_and_evidence(self):
        p=self.run_case([r("species","Homo sapiens"),r("sample source","Placenta"),r("analysis_type","LC-MS")])
        self.assertEqual(p["basic_presence"]["matrix"]["values"],["Placenta"])
        self.assertTrue(all(v["evidence"] for v in p["basic_presence"].values()))
    def test_chart_new_policy(self):
        html=eligibility_chart([{"eligibility":"in_scope"}],basic=True)
        self.assertIn("100.0%",html);self.assertIn("不限人体",html)
        self.assertNotIn('data-elig-filter="review"',html)
