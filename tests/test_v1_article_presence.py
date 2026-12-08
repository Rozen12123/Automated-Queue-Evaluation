import unittest
from v1_article_presence import article_presence,merge_presence
def paragraph(section,text):
    return {"scope":section+"; article explicitly links ST000001; verify analysis scope","url":"https://example.org/article","text":text}
class ArticlePresenceTests(unittest.TestCase):
    def test_verified_scope_and_negative(self):
        paragraphs=[paragraph("Cohort description","Women recruited from University hospitals. The cohort consisted of 35 women."),
          paragraph("Placental tissue processing","Samples had blinded identifiers and were stored at -80 C."),
          paragraph("Non-targeted analysis via HRMS","Each sample was analyzed in full scan mode (MS1). Data-dependent acquisition MS2 (DDA) was also performed. A randomized run sequence included pooled QC samples."),
          paragraph("Transcriptomic and epigenomic profiling","QC RSD was reported. A cross-validation was performed."),
          paragraph("MS1 data processing","The coefficient-of-variation (CV) of intensity values was calculated."),
          paragraph("Statistical analysis","False discovery rate was applied.")]
        e,log=article_presence("ST000001","example",[],lambda *a:(paragraphs,{"status":"accession_linked_fulltext"}))
        self.assertTrue({"A2","A3","B3","B4","C4","C5","C6","D1","D3","H2","G1","G6"}.issubset(e))
        self.assertNotIn("H3",e)
        self.assertNotIn("G5",e)
        self.assertEqual(article_presence("ST000001","example",[],lambda *a:(paragraphs,{"status":"no_verified_accession_fulltext"}))[0],{})
    def test_merge_preserves_not_applicable_and_other_zeros(self):
        e={"C5":[{"url":"https://example.org","quote":"acquisition"}],"C4":[{"url":"https://example.org","quote":"full scan"}]}
        x=[{"id":"C5","score":0,"state":"0","status":"0","evidence":[],"zero_reason":"not_applicable"},{"id":"C4","score":0,"state":"0","status":"0","evidence":[],"zero_reason":"not_found"},{"id":"A4","score":0,"state":"0","status":"0","evidence":[],"zero_reason":"not_found"}]
        merge_presence(x,e,{})
        self.assertEqual([r["score"] for r in x],[0,1,0])
