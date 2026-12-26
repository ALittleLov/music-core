"""P26 deterministic retrieval contracts. No model, live host or audio test."""
from pathlib import Path
import json
import tempfile
import unittest

from music_core.core import MusicCore, _record_digest, _tokens
from music_core.rpc import dispatch

ROOT = Path(__file__).resolve().parents[1]


def put(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False), encoding="utf-8")


class TopicRetrieval(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.core = MusicCore()

    def test_no_function_word_or_substring_bonus(self):
        for q in ["the and in", "a", "unrelatedties", "的"]:
            self.assertEqual(self.core.search_knowledge(q)["results"], [], q)
        self.assertNotIn("embedded_term", self.core._score("triangular", "concept:triad")[1])
        self.assertIn("embedded_term", self.core._score("和声中的TRIAD？", "concept:triad")[1])
        self.assertEqual(_tokens("音阶表"), ["音阶", "阶表", "音阶表"])

    def test_regression_all_dictionary_entries(self):
        for rid,r in self.core.records.items():
            if r["review"]["status"] != "reviewed":
                continue
            for label in [r["canonical_name"], *r.get("aliases", [])]:
                with self.subTest(rid=rid, label=label):
                    result = self.core.search_knowledge(label, max_results=1, abstain_on_low_coverage=True,
                                                        min_lexical_coverage=1)
                    self.assertEqual(result["results"][0]["record_id"], rid)

    def test_gloss_bindings_valid(self):
        self.assertEqual(set(self.core._glosses), set(self.core.records))
        self.assertTrue(all(self.core._glosses.values()))

    def test_visibility_and_rpc(self):
        r = dispatch(self.core, {"operation":"search", "arguments":{"query":"灵魂乐", "max_results":50}})
        self.assertNotIn("style_profile:funk", [x["record_id"] for x in r["results"]])
        self.assertIn("style_profile:funk", [x["record_id"] for x in self.core.search_knowledge("灵魂乐", include_draft=True)["results"]])
        self.assertEqual(self.core.search_knowledge("美国南部",filters={"record_types":["rule"]})["results"], [])

    def test_stale_terms_and_isolated_coverage(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            f = root / "knowledge/records/fixture.json"
            obj = dict(id="concept:test", record_type="concept", canonical_name="Example", definition="Amber signal",
                       observation_cues=["Calibration dial"], review={"status":"reviewed"})
            put(f,obj)
            put(root/"runtime/music_core/retrieval-glosses.json", {obj["id"]:{"sha256":_record_digest(obj),"terms":"琥珀"}})
            c = MusicCore(root)
            top = c.search_knowledge("琥珀")["results"][0]
            self.assertEqual((top["relevance"], top["lexical_coverage"], top["matched_terms"]), ("low",0.0,[]))
            self.assertEqual(c.search_knowledge("琥珀", abstain_on_low_coverage=True, min_lexical_coverage=0)["result_count"],0)
            self.assertEqual(c.search_knowledge("calibration dial", abstain_on_low_coverage=True)["result_count"],0)
            self.assertEqual(c.search_knowledge("amber signal", abstain_on_low_coverage=True)["result_count"],1)
            put(f,dict(obj,definition="Changed"))
            self.assertEqual(MusicCore(root).search_knowledge("琥珀")["result_count"],0)

    def test_coverage_order_and_normalization(self):
        for q in ["ＪＡＺＺ", " Jazz "]:
            top = self.core.search_knowledge(q, abstain_on_low_coverage=True)["results"][0]
            self.assertEqual(top["record_id"], "style_profile:jazz")
            self.assertIn("exact_name",top["match_reasons"])
        a = self.core.search_knowledge("调性 声部 结构",max_results=50)
        b = self.core.search_knowledge("调性 声部 结构",max_results=50,abstain_on_low_coverage=True)
        self.assertEqual(a["result_count"], b["result_count"] + b["suppressed_candidate_count"])
        for r in b["results"]:
            self.assertGreaterEqual(r["lexical_coverage"],0.4)
            self.assertNotIn("context_only",r["match_reasons"])

if __name__ == "__main__":
    unittest.main()
