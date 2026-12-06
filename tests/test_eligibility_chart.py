import unittest
from screening_view import eligibility_chart
class EligibilityChartTests(unittest.TestCase):
    def test_counts(self):
        html=eligibility_chart([{"eligibility":"in_scope"}]*5+[{"eligibility":"out_of_scope"}])
        self.assertIn("83.3%",html)
        self.assertIn("通过5，未通过1，待确认0",html)
        self.assertIn('data-elig-filter="review"',html)
        self.assertIn('data-elig-filter="out_of_scope"',html)
    def test_empty_and_unknown(self):
        self.assertIn("0.0%",eligibility_chart([]))
        self.assertIn("通过0，未通过0，待确认1",eligibility_chart([{"eligibility":"review"}]))
