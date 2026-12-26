from pathlib import Path
import unittest

from music_core import MusicCore

ROOT = Path(__file__).resolve().parents[1]

class RuntimeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.core = MusicCore()

    def test_draft_funk_profile_hidden_by_default(self):
        result = self.core.search_knowledge("Funk")
        ids = [x["record_id"] for x in result["results"]]
        self.assertNotIn("style_profile:funk", ids)
        with self.assertRaises(PermissionError):
            self.core.get_style_profile("style_profile:funk")

    def test_exact_style_name_with_drafts_enabled(self):
        result = self.core.search_knowledge("Funk", include_draft=True)
        self.assertGreaterEqual(result["result_count"], 1)
        self.assertEqual(result["results"][0]["record_id"], "style_profile:funk")
        self.assertIn("exact_name", result["results"][0]["match_reasons"])

    def test_chinese_alias_retrieval(self):
        result = self.core.search_knowledge("切分", include_draft=True)
        ids = [x["record_id"] for x in result["results"]]
        self.assertIn("concept:syncopation", ids)

    def test_domain_filter(self):
        result = self.core.search_knowledge("Funk", filters={"domains":["D11"]}, include_draft=True)
        self.assertTrue(all("D11" in x["content"]["domains"] for x in result["results"]))

    def test_source_expansion(self):
        result = self.core.get_record("style_profile:funk", include_draft=True)
        self.assertTrue(result["source_refs"])
        self.assertTrue(all("title" in x for x in result["source_refs"]))

    def test_typed_related_lookup(self):
        related = self.core.get_related("style_profile:funk", ["related_to"], include_draft=True)
        self.assertEqual(len(related), 1)
        self.assertEqual(related[0]["target_id"], "concept:syncopation")

    def test_counterexample_toggle(self):
        full = self.core.get_record("style_profile:funk", include_draft=True)
        self.assertTrue(full["counterexamples"])
        reduced = self.core.search_knowledge("Funk", include_draft=True, include_counterexamples=False)
        self.assertNotIn("counterexamples", reduced["results"][0]["content"])

    def test_style_type_guard(self):
        with self.assertRaises(TypeError):
            self.core.get_style_profile("concept:syncopation", include_draft=True)

    def test_missing_record(self):
        with self.assertRaises(KeyError):
            self.core.get_record("style_profile:not-real", include_draft=True)

    def test_compare_requires_two_styles(self):
        with self.assertRaises(ValueError):
            self.core.compare_styles(["style_profile:funk"], include_draft=True)


    def test_reviewed_knowledge_visible_by_default(self):
        result = self.core.search_knowledge("meter")
        self.assertIn("concept:meter",[x["record_id"] for x in result["results"]])

    def test_reviewed_style_profile_visible(self):
        result = self.core.search_knowledge("Jazz")
        self.assertIn("style_profile:jazz",[x["record_id"] for x in result["results"]])

    def test_rule_search(self):
        result = self.core.search_rules("major scale")
        self.assertIn("rule:major-scale-interval-pattern",[x["record_id"] for x in result["results"]])

    def test_compare_two_styles(self):
        result = self.core.compare_styles(["style_profile:jazz","style_profile:blues"])
        self.assertEqual(len(result["style_ids"]),2)
        self.assertIn("rhythm",result["dimensions"])

    def test_query_requires_text(self):
        with self.assertRaises(ValueError):
            self.core.search_knowledge("   ")

if __name__ == "__main__":
    unittest.main()
