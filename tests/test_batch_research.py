import unittest

from batch_research import make_chunks, run_batches


class BatchTests(unittest.TestCase):
    def setUp(self):
        self.indicators = [{"id": "X1", "dimension": "Demo", "question": "Matrix"}]

    def test_chunk_coverage_and_no_duplicate_page(self):
        pages = [{"source_id": "doc1", "page": 1, "text": "a" * 2100},
                 {"source_id": "doc1", "page": 2, "text": ""}]
        packs, blanks = make_chunks(pages, 600, 100)
        intervals = [(c["start"], c["end"]) for pack in packs for c in pack]
        self.assertEqual(intervals[0][0], 0)
        self.assertEqual(intervals[-1][1], 2100)
        self.assertTrue(all(b[0] <= a[1] for a, b in zip(intervals, intervals[1:])))
        self.assertEqual(blanks, [{"source_id": "doc1", "page": 2}])
        self.assertTrue(all(len({(c["source_id"], c["page"]) for c in p}) == len(p) for p in packs))

    def test_candidates_and_missing_coverage(self):
        pages = [{"source_id": "doc1", "page": 1, "text": "Plasma."},
                 {"source_id": "doc2", "page": 1, "text": "Urine."},
                 {"source_id": "doc2", "page": 2, "text": ""}]
        def fake(group, supplied, model):
            # Test multiple reported values across separate calls.
            pg = supplied[0]
            return {"results": [{"indicator_id": "X1", "status": "reported",
                "value": pg["text"], "source_id": pg["source_id"], "page": pg["page"],
                "quote": pg["text"]}]}, {}
        # Force chunks apart by adding sufficient text.
        pages[0]["text"] += " " * 490
        pages[1]["text"] += " " * 490
        results, metrics = run_batches(self.indicators, pages, max_chars=500, call_model=fake)
        self.assertEqual(results[0]["extraction_status"], "needs_review")
        self.assertEqual(len(results[0]["candidates"]), 2)
        self.assertFalse(results[0]["coverage_complete"])
        self.assertEqual(metrics["planned_calls"], 2)

    def test_invalid_quote_and_budget(self):
        pages = [{"source_id": "doc1", "page": 1, "text": "Plasma."}]
        def bad(group, supplied, model):
            return {"results": [{"indicator_id": "X1", "status": "reported",
                "value": "Urine", "source_id": "doc1", "page": 1, "quote": "Urine"}]}, {}
        rows, _ = run_batches(self.indicators, pages, call_model=bad)
        self.assertEqual(rows[0]["extraction_status"], "incomplete")
        self.assertFalse(rows[0]["coverage_complete"])
        with self.assertRaises(ValueError):
            run_batches(self.indicators, pages, max_calls=0, call_model=bad)

    def test_unknown_vs_failed(self):
        pages = [{"source_id": "doc1", "page": 1, "text": "Plasma."}]
        def unknown(group, supplied, model):
            return {"results": [{"indicator_id": "X1", "status": "unknown",
                "value": None, "source_id": None, "page": None, "quote": None}]}, {}
        rows, _ = run_batches(self.indicators, pages, call_model=unknown)
        self.assertEqual(rows[0]["extraction_status"], "unknown")
        def fail(*args):
            raise TimeoutError("test")
        rows, _ = run_batches(self.indicators, pages, call_model=fail)
        self.assertEqual(rows[0]["extraction_status"], "incomplete")


if __name__ == "__main__":
    unittest.main()
