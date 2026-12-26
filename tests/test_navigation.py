import unittest,json
from pathlib import Path
from music_core.core import MusicCore
from music_core.navigation import navigate
from music_core.rpc import dispatch
ROOT=Path(__file__).resolve().parents[1]
class P12Tests(unittest.TestCase):
    def setUp(self):self.core=MusicCore()
    def test_phrase_hints(self):
        for q,r in [("为什么鼓和贝斯怎么配合会影响律动？","groove"),("两个声部互相回答有什么作用？","call-and-response"),("这段和弦怎么走才有结束感？","harmonic-function")]:
            x=navigate(self.core,q)
            self.assertIn("concept:"+r,[h["record_id"] for h in x["query_hints"]])
            self.assertEqual(x["claim_conclusion"],"not_assessed")
    def test_uncovered(self):
        x=navigate(self.core,"Carnatic tala jati korvai")
        self.assertFalse(x["query_hints"])
        self.assertFalse(x["direct_retrieval"]["results"])
    def test_strict_unchanged(self):
        q="两个声部互相回答有什么作用？"
        self.assertEqual(navigate(self.core,q)["direct_retrieval"],self.core.search_knowledge(q,max_results=5,abstain_on_low_coverage=True))
    def test_graph(self):
        x=navigate(self.core,"和声功能")
        self.assertIn("concept:cadence",[e["target_id"] for e in x["related_candidates"]])
        self.assertTrue(all(e["status"]=="navigation_only" for e in x["related_candidates"]))
    def test_index(self):
        for e in json.loads((ROOT/"music_core/data/knowledge/indexes/navigation-phrases.json").read_text(encoding="utf-8"))["entries"]:self.core.get_record(e["record_id"])
    def test_rpc(self):
        self.assertEqual(dispatch(self.core,{"operation":"navigate","arguments":{"query":"律动"}}),navigate(self.core,"律动"))
