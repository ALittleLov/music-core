from pathlib import Path
import json
import os
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from music_core.core import MusicCore
from music_core.rpc import dispatch

class RpcTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.core = MusicCore()

    def test_status_reports_counts_and_local_boundaries(self):
        result = dispatch(self.core, {"operation":"status","arguments":{}})
        self.assertEqual(result["product"], "music-core")
        self.assertEqual(result["knowledge_record_count"], 68)
        self.assertEqual(result["source_record_count"], 36)
        self.assertFalse(result["network_access"])
        self.assertFalse(result["audio_analysis"])

    def test_search_reviewed_concept(self):
        result = dispatch(self.core, {"operation":"search","arguments":{"query":"meter"}})
        ids = [x["record_id"] for x in result["results"]]
        self.assertIn("concept:meter", ids)

    def test_search_rpc_exposes_strict_abstention_policy(self):
        result = dispatch(self.core, {
            "operation": "search",
            "arguments": {
                "query": "stereo mid-side microphone placement",
                "abstain_on_low_coverage": True,
            },
        })
        self.assertEqual(result["result_count"], 0)
        self.assertGreater(result["suppressed_candidate_count"], 0)

    def test_draft_profile_not_retrievable(self):
        with self.assertRaises(PermissionError):
            dispatch(self.core, {"operation":"get_style_profile","arguments":{"style_id":"style_profile:funk"}})

    def test_related_hides_draft_targets(self):
        result = dispatch(self.core, {"operation":"get_related","arguments":{"record_id":"concept:syncopation"}})
        ids = [x["target_id"] for x in result]
        self.assertNotIn("style_profile:funk", ids)

    def test_style_comparison(self):
        result = dispatch(self.core, {"operation":"compare_styles","arguments":{"style_ids":["style_profile:jazz","style_profile:blues"]}})
        self.assertEqual(len(result["style_ids"]), 2)

    def test_rule_search_preserves_scoped_rule(self):
        result = dispatch(self.core, {"operation":"search_rules","arguments":{"query":"major scale"}})
        self.assertIn("rule:major-scale-interval-pattern", [x["record_id"] for x in result["results"]])

    def test_search_rules_rpc_accepts_strict_abstention_policy(self):
        result = dispatch(self.core, {
            "operation": "search_rules",
            "arguments": {
                "query": "sidechain compressor release time",
                "abstain_on_low_coverage": True,
            },
        })
        self.assertTrue(result["retrieval_policy"]["abstain_on_low_coverage"])

    def test_source_lookup(self):
        result = dispatch(self.core, {"operation":"get_source","arguments":{"source_id":"source:open-music-theory-2e"}})
        self.assertIn("rights", result)
        self.assertIn("url", result)

    def test_unknown_argument_rejected(self):
        with self.assertRaises(ValueError):
            dispatch(self.core, {"operation":"search","arguments":{"query":"meter","package_path":"C:/secret"}})

    def test_unknown_operation_rejected(self):
        with self.assertRaises(ValueError):
            dispatch(self.core, {"operation":"execute_shell","arguments":{"cmd":"whoami"}})

    def test_rpc_subprocess_round_trip(self):
        req = json.dumps({"operation":"search","arguments":{"query":"meter","max_results":3}}, ensure_ascii=False)
        p = subprocess.run(
            [sys.executable,"-m","music_core.rpc","--package",str(ROOT / "music_core/data")],
            input=req+"\n",text=True,capture_output=True,cwd=ROOT,timeout=10
        )
        self.assertEqual(p.returncode, 0, p.stderr+p.stdout)
        response = json.loads(p.stdout)
        self.assertTrue(response["ok"])
        self.assertIn("concept:meter", [x["record_id"] for x in response["result"]["results"]])

if __name__ == "__main__":
    unittest.main()
