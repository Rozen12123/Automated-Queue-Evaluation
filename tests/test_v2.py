import unittest
from v2_discovery import query_terms,canonical,candidate,merge,search,SOURCES
from v2_pipeline import assess,gate_values,file_inventory,record
from v2_dashboard import validate
from screening import profile
from v2_report import render
class V2Tests(unittest.TestCase):
    def test_query_and_accession(self):
        self.assertIn("plasma",query_terms("human plasma metabolomics"))
        self.assertEqual(canonical("ST001430")[0],"workbench")
        self.assertEqual(canonical("10.5281/zenodo.123")[0],"doi")
        self.assertIsNone(canonical("10.bad")[0])
    def test_merge_exact_only(self):
        a=candidate("ST001430","Same title","workbench","https://example.org")
        b=candidate("ST001430","Same title","omicsdi","https://example.org/2")
        c=candidate("MTBLS123","Same title","metabolights","https://example.org/3")
        out=merge([a,b,c]);self.assertEqual(len(out),2)
        self.assertEqual(out[0]["sources"],["workbench","omicsdi"])
    def test_search_real_schema(self):
        def fetch(u,**kw):return {"1":{"study_id":"ST123456","study_title":"Plasma metabolomics in patients","species":"Homo sapiens","analysis_type":"LC-MS","number_of_samples":"40"}}
        cs,log=search("workbench","plasma metabolomics",2,fetch)
        self.assertEqual(cs[0]["id"],"ST123456");self.assertEqual(log["selected"],1)
    def test_indicator_status(self):
        def run(text,platform):
            rr=[record("ms comments",text,"https://example.org"),record("analysis_type",platform,"https://example.org")]
            p=profile("ST123456",rr,[],{"study_title":"Test"},{},[])
            return assess([{"id":"C5","dimension":"C","question":"MS2"}],rr,p)[0]
        self.assertEqual(run("MS/MS spectra of QC samples were acquired.","LC-MS")["status"],"1")
        self.assertEqual(run("MS/MS spectra were not acquired.","LC-MS")["status"],"0")
        self.assertEqual(run("Collision energy 20 NCE.","LC-MS")["status"],"Unknown")
        self.assertEqual(run("NMR analysis.","NMR")["status"],"N/A")
    def test_gates(self):
        rr=[record("species","Homo sapiens","https://example.org"),record("species","Mus musculus","https://example.org")]
        self.assertEqual(gate_values(rr,"species",r"^Homo sapiens$",r"^Mus musculus$"),"unknown")
        self.assertEqual(gate_values([],"species","human","mouse"),"unknown")
    def test_file_inventory(self):
        self.assertEqual(file_inventory(["one.mzML","two.MZML","data.csv"]),{".mzml":2,".csv":1})
    def test_input(self):
        r=validate({"query":"plasma metabolomics","sources":["workbench","metabolights"],"required":["human"],"limit":2,"ids":"ST001430"})
        self.assertEqual(r[4],["ST001430"])
        with self.assertRaises(ValueError):validate({"query":"plasma","sources":["unknown"],"required":["human"]})
