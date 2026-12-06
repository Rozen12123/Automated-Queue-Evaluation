import json
import tempfile
import unittest
from pathlib import Path
from main import build_report


class BootstrapTests(unittest.TestCase):
    def test_demo(self):
        config = Path(__file__).resolve().parents[1] / "examples" / "task.json"
        report = build_report(config)
        self.assertEqual(report["sources"][0]["access_status"], "readable")
        self.assertEqual(len(report["sources"][0]["sha256"]), 64)
        self.assertEqual(len(report["results"]), 2)
        self.assertTrue(all(r["assessment_status"] == "not_evaluated" and
                            r["extracted_value"] is None and not r["evidence"]
                            for r in report["results"]))

    def test_missing_source_and_duplicate_indicator(self):
        with tempfile.TemporaryDirectory() as directory:
            config = Path(directory) / "task.json"
            task = {"schema_version": "0.1", "cohort": {"name": "Test"},
                    "indicators": [{"id": "X", "question": "Test?"}],
                    "sources": [{"id": "missing", "path": "missing.txt"}]}
            config.write_text(json.dumps(task), encoding="utf-8")
            self.assertEqual(build_report(config)["sources"][0]["access_status"], "unavailable")
            task["indicators"].append(task["indicators"][0])
            config.write_text(json.dumps(task), encoding="utf-8")
            with self.assertRaises(ValueError):
                build_report(config)


if __name__ == "__main__":
    unittest.main()
