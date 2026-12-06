import unittest
from screening_view import project,render_compact
from screening import profile
class CompactTests(unittest.TestCase):
    def test_mapping(self):
        fw=[{"id":"D3","dimension":"D","question":"Precision"},{"id":"G1","dimension":"G","question":"Comparison"}]
        r=project(fw,{}, {},[])
        self.assertEqual([x["state"] for x in r],["deferred","deferred"])
        m={"status":"computed","analysis_id":"AN000001","qc_median_rsd_percent":12,"url":"https://example.org","scope":"QC"}
        r=project(fw,{}, {},[m])
        self.assertEqual(r[0]["state"],"clue")
        self.assertTrue(r[0]["deferred"])
        self.assertNotIn("score",r[0])
    def test_compact(self):
        sid="ST123456"
        fw=[{"id":"C5","dimension":"C","question":"MS2"}]
        rec=[{"field":"ms comments","text":"MS/MS spectra of QC samples were acquired.","url":"https://example.org","scope":None}]
        s=profile(sid,rec,[],{"study_title":"<script>bad</script>"},{},[],fw)
        html=render_compact({"studies":[s],"framework":fw},"test")
        self.assertIn('data-original="C5"',html)
        self.assertIn('data-indicator="C5"',html)
        self.assertIn('https://example.org',html)
        self.assertNotIn('<script>bad</script>',html)
        self.assertIn('id="tab-detail" hidden',html)
