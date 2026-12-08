import unittest
from presence import assess_presence,dimensions,totals,TOPICS
from pipeline_v1 import evaluate
def r(field,text,scope=None):
    return {"field":field,"text":text,"url":"https://example.org/study","scope":scope}
def run(records,p=None):
    fw=[{"id":i,"dimension":i[0],"question":i} for i in TOPICS]
    return {x["id"]:x for x in assess_presence(fw,records,p or {})}
class PresenceTests(unittest.TestCase):
    def test_empty_is_binary_zero(self):
        out=run([])
        self.assertEqual(len(out),38)
        self.assertTrue(all(x["score"]==0 and x["zero_reason"]=="not_found" for x in out.values()))
        self.assertEqual(totals(list(out.values()))["coverage"],0)
    def test_partial_information_not_quality_gate(self):
        out=run([r("sample type","urine"),r("units","peak area"),r("column_name","C18"),r("storage conditions","-80 C"),r("ms comments","Samples were randomized.")])
        for i in ("B1","E4","C2","B3","C6","F2","G2","G4"):
            self.assertEqual(out[i]["score"],1,i)
        self.assertEqual(out["G5"]["score"],0)
        self.assertEqual(out["C5"]["score"],0)
    def test_ms2_and_explicit_absence(self):
        self.assertEqual(run([r("ms comments","MS/MS spectra of QC samples were acquired.")])["C5"]["score"],1)
        self.assertEqual(run([r("ms comments","No MS/MS spectra were acquired.")])["C5"]["score"],0)
        self.assertEqual(run([r("collision energy","30")])["C5"]["score"],0)
        self.assertEqual(run([r("analysis_type","NMR")],{"analysis_type":["NMR"]})["C5"]["zero_reason"],"not_applicable")
    def test_numeric_zero_value_is_information(self):
        p={"matrix_audit":[{"status":"computed","missing_percent":0.0,"qc_median_rsd_percent":None,"url":"https://example.org/table","scope":"processed"}]}
        x=run([],p);self.assertEqual(x["D5"]["score"],1);self.assertEqual(x["D3"]["score"],0)
    def test_error_not_scientific_absence(self):
        x=run([],{"fetch_log":[{"status":"error"}]})
        self.assertEqual(x["A1"]["zero_reason"],"not_found_with_access_errors")
    def test_all_dimensions_and_denom(self):
        x=run([r("units","peak area")]);d=dimensions(list(x.values()))
        self.assertEqual(sum(t["total"] for t in d),38);self.assertEqual(sum(t["counts"]["1"] for t in d),totals(list(x.values()))["found"])
        self.assertEqual(next(t for t in d if t["id"]=="G")["coverage"],16.7)
