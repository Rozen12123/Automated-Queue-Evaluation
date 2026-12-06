import unittest
from v2_pipeline import assess, record
from v2_dimensions import dimension_summary
from screening import profile
class DimensionTests(unittest.TestCase):
    def check(self, ident, fields, matrices=None, primary=False):
        records=[record(k,v,"https://example.org",s) for k,v,s in fields]
        records=[r for r in records if r is not None]
        p=profile("ST123456",records,[],{"study_title":"test","number_of_samples":100},{},matrices or [])
        p["verification_level"]="primary_metadata" if primary else "catalog"
        return assess([{"id":ident,"dimension":ident[0],"question":ident}],records,p)[0]
    def test_qc_threshold_not_observation(self):
        fields=[("ms comments","Features with a relative standard deviation (RSD) greater than 50% were filtered out. QC samples were used.",None)]
        self.assertEqual(self.check("D3",fields)["status"],"Unknown")
        fields=[("ms comments","The median QC RSD was 12%.",None)]
        self.assertEqual(self.check("D3",fields)["status"],"1")
    def test_missing_threshold_not_observation(self):
        self.assertEqual(self.check("D5",[("ms comments","Features with more than 50% missing values were removed.",None)])["status"],"Unknown")
        m={"status":"computed","analysis_id":"AN123456","url":"https://example.org","missing_percent":0.0,"rows":5,"features":10,"scope":"processed table"}
        r=self.check("D5",[],[m]);self.assertEqual(r["status"],"1");self.assertEqual(r["evidence_level"],"computed")
    def test_ms2_acquisition_and_scope(self):
        self.assertEqual(self.check("C5",[("ms comments","MS/MS data were acquired using segmented acquisition.",None)])["status"],"1")
        self.assertEqual(self.check("C5",[("ms comments","In previous studies MS/MS spectra were not acquired.",None)])["status"],"Unknown")
        self.assertEqual(self.check("C5",[("analysis_type","LC-MS","AN1"),("analysis_type","LC-MS","AN2"),("ms comments","MS/MS spectra were not acquired.","AN1")])["status"],"Unknown")
        self.assertEqual(self.check("C5",[("ms comments","MS/MS spectra were not acquired.",None)])["status"],"0")
    def test_applicability(self):
        for i in ("C2","C3","C4","C5"):
            self.assertEqual(self.check(i,[("analysis_type","NMR",None)])["status"],"N/A")
        self.assertEqual(self.check("C2",[("analysis_type","MS(Dir. Inf.)",None)])["status"],"N/A")
        self.assertEqual(self.check("C5",[("analysis_type","MS(Dir. Inf.)",None)])["status"],"Unknown")
    def test_license_not_data_access(self):
        self.assertEqual(self.check("F1",[("license","CC0",None)],primary=True)["status"],"Unknown")
    def test_sample_count_and_scale(self):
        self.assertEqual(self.check("A3",[])["status"],"Unknown")
        self.assertEqual(self.check("A3",[("collection summary","A total of 30 women were assigned to groups.",None)])["status"],"1")
        self.assertEqual(self.check("B1",[("sample source","Blood",None)])["status"],"Unknown")
        self.assertEqual(self.check("B1",[("sample source","urine",None)])["status"],"1")
        self.assertEqual(self.check("E4",[("units","nmol/ml",None)])["status"],"1")
        self.assertEqual(self.check("E4",[("units","unknown",None)])["status"],"Unknown")
    def test_dimension_summary_no_quality_rank(self):
        items=[{"id":"C1","dimension":"platform","status":"1"},{"id":"C2","dimension":"platform","status":"N/A"},{"id":"C5","dimension":"platform","status":"Unknown"},{"id":"G1","dimension":"integration","status":"Unknown"}]
        d={x["id"]:x for x in dimension_summary(items)}
        self.assertEqual(d["C"]["coverage"],50.0)
        self.assertIsNone(d["G"]["coverage"])
        self.assertEqual(sum(x["total"] for x in d.values()),4)
        self.assertEqual(self.check("G6",[("collection summary","Participants were recruited in Shanghai.",None)])["status"],"Unknown")
