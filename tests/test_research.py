import tempfile
import unittest
from pathlib import Path
from research import read_framework, read_document, verify, write_report


class ResearchTests(unittest.TestCase):
    def test_framework_and_pdf(self):
        from openpyxl import Workbook
        import pymupdf
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            workbook = Workbook()
            sheet = workbook.active
            sheet.title = "Sheet2"
            sheet.append(["A1", "Sample", "Sample matrix"])
            sheet.append([None, "Draft note", None])
            workbook.save(root / "framework.xlsx")
            rows, notes = read_framework(root / "framework.xlsx")
            self.assertEqual(len(rows), 1)
            self.assertEqual(len(notes), 1)
            with pymupdf.open() as pdf:
                pdf.new_page().insert_text((72, 72), "Plasma samples.")
                pdf.save(root / "source.pdf")
            self.assertIn("Plasma samples.", read_document(root / "source.pdf")[0]["text"])

    def test_verify_and_export(self):
        indicators = [{"id": "A1", "dimension": "Sample", "question": "Matrix"},
                      {"id": "A2", "dimension": "MS", "question": "MS2"},
                      {"id": "A3", "dimension": "QC", "question": "Precision"}]
        pages = [{"source_id": "doc1", "page": 1, "text": "Plasma samples."}]
        response = {"results": [
            {"indicator_id": "A1", "status": "reported", "value": "plasma", "source_id": "doc1",
             "page": 1, "quote": "Plasma samples."},
            {"indicator_id": "A2", "status": "unknown", "value": None, "source_id": None,
             "page": None, "quote": None},
            {"indicator_id": "A3", "status": "reported", "value": "10%", "source_id": "doc1",
             "page": 1, "quote": "fabricated"}]}
        rows = verify(indicators, pages, response)
        self.assertEqual([r["extraction_status"] for r in rows],
                         ["reported", "unknown", "invalid_or_missing"])
        self.assertTrue(all(r["assessment_status"] == "not_evaluated" for r in rows))
        self.assertIsNone(rows[2]["value"])
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "report.json"
            self.assertTrue(write_report({"results": rows}, out).exists())
            self.assertTrue(out.exists())
            with self.assertRaises(FileExistsError):
                write_report({"results": rows}, out)
        response["results"].append(response["results"][0])
        with self.assertRaises(ValueError):
            verify(indicators, pages, response)


if __name__ == "__main__":
    unittest.main()
