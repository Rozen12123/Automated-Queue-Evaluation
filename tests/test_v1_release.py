import unittest,tempfile
from pathlib import Path
from screening import profile,apply_basic_presence,export,VERSION
from presence import TOPICS
from openpyxl import load_workbook
def record(k,v):
    return {"field":k,"text":v,"url":"https://example.org/api","scope":None}
class V1ReleaseTests(unittest.TestCase):
    def test_gate_missing_does_not_suppress_indicators_or_export(self):
        fw=[{"id":i,"dimension":i[0],"question":i} for i in TOPICS]
        cases=[]
        for sid,rec in [("ST000001",[record("species","Mus musculus"),record("sample type","Liver"),record("analysis_type","LC-MS")]),
                        ("ST000002",[record("species","Homo sapiens"),record("sample source","Placenta"),record("analysis_type","Not specified")])]:
            p=profile(sid,rec,[],{"study_title":"test"}, {},[],fw)
            p=apply_basic_presence(p,rec);cases.append(p)
        self.assertEqual([s["basic_screening_result"] for s in cases],["pass","not_found"])
        self.assertEqual(cases[1]["basic_missing"],["platform"])
        self.assertTrue(all(len(s["original_indicators"])==38 for s in cases))
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"report.json";html=export({"version":VERSION,"framework":fw,"studies":cases},p).read_text(encoding="utf8")
            self.assertIn("基础信息存在性",html)
            self.assertIn("本次未通过",html)
            w=load_workbook(p.with_suffix(".xlsx"))
            self.assertEqual(w["1-0 matrix"].max_column,42)
            self.assertEqual(w["1-0 matrix"].max_row,3)
            self.assertEqual(w["Screening"].cell(3,27).value,"platform")
            self.assertTrue(all(c.value in (0,1) for row in w["1-0 matrix"].iter_rows(min_row=2,min_col=5) for c in row))
            w.close()
