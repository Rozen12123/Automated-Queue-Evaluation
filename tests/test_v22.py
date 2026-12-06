import unittest
from v2_pipeline import assess,record
from screening import profile
from v22_evidence import linked_sources
class V22Tests(unittest.TestCase):
    def check(self,i,fields):
        rr=[record(k,v,"https://example.org",s) for k,v,s in fields];rr=[x for x in rr if x]
        p=profile("ST123456",rr,[],{"study_title":"Synthetic"},{},[])
        return assess([{"id":i,"dimension":i[0],"question":i}],rr,p)[0]
    def test_prior_false_positives(self):
        cases=[
          ("B3",[("sampleprep summary","Samples were incubated at -20 C for 10 min and centrifuged. Storage conditions were not recorded.",None)]),
          ("C2",[("column_name","Agilent C18","AN1"),("flow gradient","Gradient: 0 to 100% B over 10 min","AN2")]),
          ("A2",[("collection summary","Participants were recruited. Eligibility was assessed.",None)]),
          ("C6",[("ms comments","Sample order was randomized.",None)]),
          ("D4",[("ms comments","Mass calibration was performed before the run.",None)]),
          ("F3",[("ms comments","Raw files were exported using MSConvert.",None)])]
        for i,rr in cases:
            with self.subTest(i=i):self.assertEqual(self.check(i,rr)["status"],"Unknown")
    def test_true_evidence(self):
        self.assertEqual(self.check("B3",[("storage conditions","-80 C",None),("sampleprep summary","Samples were centrifuged.",None)])["status"],"1")
        self.assertEqual(self.check("C2",[("column_name","Agilent C18","AN1"),("flow gradient","Gradient: 0 to 100% B over 10 min","AN1")])["status"],"1")
        self.assertEqual(self.check("E4",[("units","micromolar","AN1")])["status"],"1")
        self.assertEqual(self.check("C5",[("ms comments","MS/MS data were acquired for pooled QC only.",None)])["sample_scope"],"QC-only described")
    def test_link_requires_native_verification(self):
        mid="MSV000082744";sid="ST000763";title="Metabolomics Workbench "+sid+" - GNPS - study";desc="The samples were processed to plasma and stored at -80 in the Biorepository."
        native="https://massive.ucsd.edu/ProteoSAFe/dataset.jsp?task="+"a"*32
        def f(u):
            if "/search?" in u:return {"datasets":[{"id":mid,"source":"gnps","title":title}]}
            return {"accession":mid,"name":title,"description":desc,"additional":{"full_dataset_link":[native]}}
        self.assertFalse(linked_sources(sid,[],f,lambda u:"unrelated")[1])
        extra,links,_,_=linked_sources(sid,[],f,lambda u:"<p>"+mid+" "+title+"</p><p>"+desc+"</p>")
        self.assertEqual(len(links),1);self.assertTrue(any(x["field"]=="sample type" and x["text"]=="plasma" for x in extra))
