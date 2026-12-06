import json
import unittest
from online_workbench import analyse, parse_fields


class OnlineTests(unittest.TestCase):
    def test_parse(self):
        self.assertEqual(parse_fields("<table><tr><td>Study ID</td><td>ST123456</td></tr></table>")["study id"],["ST123456"])

    def test_screening(self):
        sid="ST123456"
        def fake(url):
            if url.endswith("/summary"):
                return json.dumps({"study_id":sid,"species":"Homo sapiens","analysis_type":"LC-MS","number_of_samples":"12"})
            if url.endswith("/source"):
                return json.dumps({"Study ID":sid,"Sample source":"Blood"})
            if url.endswith("/analysis"):
                return json.dumps({"study_id":sid,"analysis_id":"AN1","ms_instrument_name":"Demo","column_name":"C18","units":"peak area"})
            return "<table><tr><td>Study ID</td><td>ST123456</td></tr><tr><td>Raw Data Available</td><td>Yes</td></tr><tr><td>MS Comments:</td><td>Full scan; fragmentor voltage 175 V.</td></tr></table>"
        r=analyse(sid,fake)
        self.assertTrue(all(x["status"]=="pass" for x in r["gates"].values()))
        rows={x["id"]:x for x in r["criteria"]}
        self.assertEqual(rows["C1"]["score"],2)
        self.assertIsNone(rows["C5"]["score"])
        self.assertEqual(rows["E4"]["score"],0)
        self.assertEqual(rows["F1"]["score"],1)
        self.assertEqual(r["raw_files_downloaded"],0)
        self.assertGreater(r["score"]["upper_bound_percent"],r["score"]["lower_bound_percent"])

    def test_failure_is_unknown(self):
        def fail(url):
            raise TimeoutError()
        r=analyse("ST123456",fail)
        self.assertEqual(r["score"]["coverage_percent"],0)
        self.assertEqual(r["score"]["upper_bound_percent"],100)
        self.assertIsNone(r["score"]["known_only_percent"])
        self.assertEqual(len(r["errors"]),4)


if __name__=="__main__":
    unittest.main()
