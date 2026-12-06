import json
import re
import unittest
from accuracy_v11 import guard_positive,matrix_statistics,linked_literature
from pipeline_v1 import evaluate
from benchmark_v1 import compare

class AccuracyTests(unittest.TestCase):
    def test_negation_and_hedge(self):
        for text in ("No pooled QC was used.","Pooled QC may be used in future studies.","Pooled QC was not prepared."):
            m=re.search("pooled QC",text,re.I)
            self.assertIsNotNone(guard_positive("ms comments",text,m,"D1.1"))
        t="Pooled QC samples were injected."
        self.assertIsNone(guard_positive("ms comments",t,re.search("Pooled QC",t),"D1.1"))

    def test_integrated_rules(self):
        records=[{"field":"ms comments","text":"No pooled QC was used. MS/MS spectra were not acquired.","url":"fixture","scope":None},
                 {"field":"units","text":"peak area normalized","url":"fixture","scope":"AN000001"},
                 {"field":"collection summary","text":"Shanghai.","url":"fixture","scope":None}]
        rows={r["id"]:r for r in evaluate(records)}
        self.assertEqual(rows["D1.1"]["status"],"unknown")
        self.assertTrue(rows["D1.1"]["rejected_matches"])
        self.assertEqual(rows["C5.1"]["status"],"unknown")
        self.assertEqual(rows["E4.2"]["score"],0)
        self.assertEqual(rows["G6.1"]["status"],"unknown")

    def test_benchmark_gates(self):
        r=compare({"studies":[{"study_id":"ST123456","checks":[],"gates":{"lcms":"fail"}}]},
                  {"studies":{},"gate_reference":{"ST123456":{"lcms":"fail"}}})
        self.assertEqual(r["gate_matched"],1)
        self.assertEqual(r["gate_total"],1)

    def test_matrix(self):
        s="Samples\tClass\tf1\tf2\ns1\tQC\t10\t0\ns2\tQC\t12\tNA\ns3\tQC\t14\t2\n"
        r=matrix_statistics(s,["s1","s2","s3"],["s1","s2","s3"])
        self.assertEqual(r["status"],"computed")
        self.assertAlmostEqual(r["missing_percent"],16.6667)
        self.assertEqual(r["zero_cells"],1)
        self.assertEqual(r["qc_rsd_feature_count"],1)
        self.assertAlmostEqual(r["qc_median_rsd_percent"],16.6667)
        self.assertEqual(matrix_statistics("Samples\tClass\ns1\tQC",["s1"])["status"],"no_numeric_matrix")
        self.assertEqual(matrix_statistics(s,["s1"])["status"],"unmatched_samples")
        self.assertEqual(matrix_statistics(s+"s1\tQC\t1\t2\n",["s1","s2","s3"])["status"],"invalid_matrix")

    def test_accession_verification(self):
        def fake(url):
            if "search?" in url:return json.dumps({"resultList":{"result":[{"pmcid":"PMC123"}]}})
            return "<pmc-articleset><article><body><sec><title>Methods</title><p>Serum was collected.</p></sec></body><back><sec><p>Data deposited in Workbench ST123456.</p></sec></back></article></pmc-articleset>"
        rows,log=linked_literature("ST123456","x",[],fake)
        self.assertEqual(log["status"],"accession_linked_fulltext")
        self.assertEqual(rows[0]["text"],"Serum was collected.")
        rows,log=linked_literature("ST654321","x",[],fake)
        self.assertEqual(rows,[])
