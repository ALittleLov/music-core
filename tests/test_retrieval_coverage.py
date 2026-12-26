from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from music_core.core import MusicCore

class RetrievalCoverageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.core = MusicCore()

    def test_specific_out_of_coverage_query_is_flagged(self):
        result = self.core.search_knowledge("sidechain compression attack and release settings")
        self.assertTrue(result["results"])
        self.assertTrue(any("Low lexical coverage" in w for w in result["warnings"]))
        self.assertEqual(result["results"][0]["relevance"], "low")

    def test_exact_alias_query_has_high_coverage(self):
        result = self.core.search_knowledge("pitch slides")
        self.assertEqual(result["results"][0]["record_id"],"concept:blue-notes")
        self.assertGreaterEqual(result["results"][0]["lexical_coverage"],0.5)

    def test_strict_abstention_suppresses_low_coverage_candidates(self):
        result = self.core.search_knowledge(
            "sidechain compression attack and release settings",
            abstain_on_low_coverage=True,
        )
        self.assertEqual(result["result_count"], 0)
        self.assertGreater(result["suppressed_candidate_count"], 0)
        self.assertTrue(any("Abstained:" in w for w in result["warnings"]))
        self.assertTrue(result["retrieval_policy"]["abstain_on_low_coverage"])

    def test_strict_abstention_preserves_exact_alias_matches(self):
        result = self.core.search_knowledge("pitch slides", abstain_on_low_coverage=True)
        self.assertIn("concept:blue-notes", [x["record_id"] for x in result["results"]])
        self.assertEqual(result["suppressed_candidate_count"], 0)

    def test_strict_abstention_rejects_invalid_coverage_threshold(self):
        with self.assertRaises(ValueError):
            self.core.search_knowledge("meter", abstain_on_low_coverage=True, min_lexical_coverage=1.5)

    def test_query_terms_are_exposed_for_audit(self):
        result = self.core.search_knowledge("different rhythmic cycles sounding simultaneously")
        top = result["results"][0]
        self.assertIn("matched_terms",top)
        self.assertIn("lexical_coverage",top)
        self.assertGreater(top["query_term_count"],0)

if __name__=="__main__":
    unittest.main()
