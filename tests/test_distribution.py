"""Packaged entrypoints, source links and synthetic evidence checks."""
from collections import Counter
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import tomllib
import unittest

from music_core import DATA_ROOT, MusicCore, MusicBridge, assemble_context, __version__
from music_core.rpc import dispatch


ROOT = Path(__file__).resolve().parents[1]


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def run(module, *args, payload=None):
    return subprocess.run(
        [sys.executable, "-B", "-S", "-X", "utf8", "-m", "music_core." + module, *args],
        cwd=ROOT, capture_output=True, input=payload, encoding="utf-8", timeout=15,
    )


class DistributionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.core = MusicCore()
        cls.manifest = load(DATA_ROOT / "manifest.json")

    def test_version_and_counts(self):
        status = dispatch(self.core, {"operation": "status"})
        project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]
        self.assertEqual(project["version"], __version__)
        self.assertEqual(project["dependencies"], [])
        self.assertEqual(self.manifest["version"], status["manifest_version"])
        self.assertEqual(self.manifest["distribution_version"], __version__)
        self.assertEqual(status["review_status_counts"], self.manifest["review_status_counts"])
        self.assertEqual(status["source_record_count"], self.manifest["source_record_count"])
        self.assertEqual(self.manifest["host_adapters"], {})
        self.assertEqual(self.manifest["external_dependencies"], [])

    def test_source_index_and_rights(self):
        index = load(DATA_ROOT / "knowledge/indexes/source-index.json")["records"]
        self.assertEqual(len(index), len(self.core.sources))
        self.assertEqual({row["id"] for row in index}, set(self.core.sources))
        for row in index:
            src = self.core.get_source(row["id"])
            self.assertEqual(src["rights"]["status"], row["rights_status"])
            self.assertEqual(src["url"], row["url"])
            self.assertTrue(src["url"].startswith("https://"))
        status = Counter(row["rights_status"] for row in index)
        self.assertEqual(status, {"reference_only": 27, "open_license": 8, "unknown": 1})

    def test_record_references_resolve(self):
        for record in self.core.records.values():
            refs = [ref["source_id"] for ref in record["source_refs"]]
            for edge in record.get("relations", []):
                self.assertIn(edge["target_id"], self.core.records)
                refs.extend(edge.get("source_refs", []))
            for trait in record.get("identity_traits", []):
                refs.extend(trait.get("source_refs", []))
            self.assertTrue(refs)
            self.assertTrue(set(refs) <= self.core.sources.keys())
            self.assertTrue(set(record.get("related_styles", [])) <= self.core.records.keys())

    def test_default_cli_uses_bundled_knowledge(self):
        p = run("cli", "search", "切分", "--limit", "1")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual(json.loads(p.stdout)["results"][0]["record_id"], "concept:syncopation")

    def test_invalid_cli_request_is_actionable(self):
        p = run("cli", "get", "concept:unknown")
        self.assertNotEqual(p.returncode, 0)
        self.assertIn("concept:unknown", p.stderr)
        self.assertNotIn("Traceback", p.stderr)

    def test_missing_data_root_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            p = run("rpc", "--package", temp, payload='{"operation":"status"}\n')
            self.assertNotEqual(p.returncode, 0)
            self.assertFalse(json.loads(p.stdout)["ok"])
            p = run("cli", "--package", temp, "search", "meter")
            self.assertNotEqual(p.returncode, 0)
            self.assertNotIn("Traceback", p.stderr)

    def test_rpc_failure_protocol(self):
        for data, code in [("", 2), ("{}\n", 1), ("{\n", 1), (" " * 1048577, 2)]:
            with self.subTest(code=code, length=len(data)):
                p = run("rpc", payload=data)
                self.assertEqual(p.returncode, code)
                self.assertFalse(json.loads(p.stdout)["ok"])

    def test_context_same_clock_is_no_cross_bundle_alignment(self):
        a = load(ROOT / "tests/fixtures/meter-only.fixture.json")
        b = load(ROOT / "tests/fixtures/harmonic-cycle.fixture.json")
        out = assemble_context(MusicBridge(self.core), ["concept:syncopation"], [a, b])
        self.assertEqual(out["correspondence"]["cross_bundle_alignment"], "not_performed")
        self.assertEqual(out["claim_conclusion"], "not_assessed")
        self.assertEqual(len(out["bundle_packets"]), 2)

    def test_draft_cross_reference_is_not_a_visible_record(self):
        item = self.core.get_record("concept:syncopation")
        self.assertIn("style_profile:funk", {e["target_id"] for e in item["relations"]})
        with self.assertRaises(PermissionError):
            self.core.get_record("style_profile:funk")
        self.assertNotIn("style_profile:funk", {e["target_id"] for e in self.core.get_related(item["id"])})
