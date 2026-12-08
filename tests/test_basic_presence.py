import unittest
from screening import apply_basic_presence
from screening_view import eligibility_chart
def r(k,v):
    return {"field":k,"text":v,"url":"https://example.org/api","scope":None}
class BasicPresenceTests(unittest.TestCase):
    def run_case(self,rr):
        return apply_basic_presence({"gates":{"human":"fail","blood":"fail","lcms":"fail"}},rr)
    def test_any_reported_types_pass(self):
        for species,matrix,platform in [("Homo sapiens","Placenta","LC-MS"),("Mus musculus","Liver","NMR"),("Human","Urine","Direct infusion MS")]:
            p=self.run_case([r("species",species),r("sample type",matrix),r("analysis_type",platform)])
            self.assertEqual(p["eligibility"],"in_scope")
            self.assertEqual(p["basic_found"],3)
            self.assertEqual(p["legacy_scope_gates"]["blood"],"fail")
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
        self.assertIn("100.0%",html);self.assertIn("不限制" if False else "不限人体",html)
        self.assertNotIn('data-elig-filter="review"',html)
