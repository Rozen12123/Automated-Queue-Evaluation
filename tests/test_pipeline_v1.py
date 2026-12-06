import json
import unittest
from pipeline_v1 import collect,evaluate,score,supplement,audit_factors
from v1_rules import RULES


class PipelineV1Tests(unittest.TestCase):
    def test_all_parents_and_unique_ids(self):
        self.assertEqual(len({r[0].split(".")[0] for r in RULES}),38)
        self.assertEqual(len({r[0] for r in RULES}),len(RULES))

    def test_unknown_not_zero(self):
        rows=evaluate([])
        self.assertTrue(all(r["score"] is None for r in rows))
        for s in score(rows).values():
            self.assertIsNone(s["known_only_percent"])
            self.assertEqual(s["upper_bound_percent"],100)

    def test_scope_ms2_and_relative(self):
        records=[{"field":"ms comments","text":"Full scan; fragmentor voltage 175 V.","url":"demo","scope":None},
                 {"field":"units","text":"peak area","url":"demo","scope":"AN1"},
                 {"field":"raw data available","text":"Yes","url":"demo","scope":None}]
        r={x["id"]:x for x in evaluate(records)}
        self.assertEqual(r["C4.1"]["status"],"yes")
        self.assertEqual(r["C5.1"]["status"],"unknown")
        self.assertEqual(r["C5.3"]["status"],"unknown")
        self.assertEqual(r["E4.2"]["score"],0)
        self.assertEqual(r["F1.1"]["score"],1)
        self.assertIsNone(r["F1.3"]["score"])

    def test_collect_shapes_and_private_fields(self):
        sid="ST123456"
        def fake(url):
            if url.endswith("/summary"):return json.dumps({"study_id":sid,"species":"Homo sapiens"})
            if url.endswith("/source"):return json.dumps({"Study ID":sid,"Sample source":"Blood"})
            if url.endswith("/analysis"):return json.dumps({"study_id":sid,"analysis_id":"AN1","ms_instrument_name":"demo"})
            return "<table><tr><td>Study ID</td><td>"+sid+"</td></tr><tr><td>Sample Type:</td><td>Blood (plasma)</td></tr><tr><td>SA123</td><td>Private test row</td></tr></table>"
        rec,logs,_=collect(sid,fake)
        self.assertTrue(all(l["status"]=="ok" for l in logs))
        self.assertTrue(any(x["field"]=="ms_instrument_name" for x in rec))
        self.assertFalse(any("Private test row" in x["text"] for x in rec))

    def test_factor_audit_aggregate(self):
        sid="ST123456"
        data={"1":{"study_id":sid,"mb_sample_id":"SA1","local_sample_id":"x","raw_data":"r1","factors":"Subject_ID:PooledQAQC | Group:NA"}}
        result=audit_factors(sid,1,lambda _:json.dumps(data))
        self.assertEqual(result["mapping_status"],"yes")
        self.assertEqual(result["counts"]["explicit_pooled_qc_labels"],1)
        self.assertNotIn("SA1",str(result))
        self.assertEqual(audit_factors(sid,2,lambda _:json.dumps(data))["mapping_status"],"unknown")
        data["1"]["raw_data"]=""
        self.assertEqual(audit_factors(sid,1,lambda _:json.dumps(data))["mapping_status"],"no")

    def test_supplement_strict_identity(self):
        def fake(url):return json.dumps({"resultList":{"result":[{"title":"Different article","abstractText":"wrong"}]}})
        e,log=supplement("Target",[],fake)
        self.assertEqual(e,[])
        self.assertEqual(log["status"],"no_unique_exact_match")


if __name__=="__main__":unittest.main()
