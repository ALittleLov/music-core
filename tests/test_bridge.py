import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from music_core import MusicCore, MusicBridge


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


class MusicBridgeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.core = MusicCore()
        cls.bridge = MusicBridge(cls.core)
        cls.fixtures = ROOT / "tests" / "fixtures"

    def test_plan_translates_knowledge_to_observation_requirements(self):
        plan = self.bridge.build_evidence_plan(["rule:common-12-bar-blues-scheme"])
        self.assertEqual(len(plan["requirements"]), 1)
        req = plan["requirements"][0]
        self.assertEqual(req["required_target"], "harmonic_layer")
        self.assertEqual(req["coverage_requirement"], "complete_cycle")
        self.assertIn("chord_sequence", req["accepted_observation_types"])

    def test_unstructured_style_cues_are_not_fabricated_into_mappings(self):
        plan = self.bridge.build_evidence_plan(["style_profile:blues"])
        self.assertEqual(plan["requirements"], [])
        self.assertTrue(plan["unmapped_cues"])
        self.assertEqual(plan["scope_checks"][0]["status"], "not_assessed")
        self.assertTrue(any("no structured evidence mapping" in x for x in plan["warnings"]))

    def test_pitch_inflection_matches_declared_target_and_source(self):
        bundle = load(self.fixtures / "pitch-inflection.fixture.json")
        result = self.bridge.align_evidence(["concept:blue-notes"], bundle)
        self.assertEqual(result["alignment_status"], "mapped")
        self.assertEqual(result["requirements"][0]["status"], "matched")
        self.assertEqual(result["claim_conclusion"], "not_assessed")

    def test_aggregate_rms_does_not_satisfy_pitch_inflection(self):
        bundle = load(self.fixtures / "aggregate-rms.fixture.json")
        result = self.bridge.align_evidence(["concept:blue-notes"], bundle)
        self.assertEqual(result["alignment_status"], "insufficient")
        self.assertEqual(result["requirements"][0]["status"], "missing")
        self.assertEqual(result["unmapped_observation_ids"], ["obs-rms-001"])
        self.assertEqual(result["requirements"][0]["rejected_observations"][0]["reason"], "explicitly_not_sufficient")
        self.assertIn("not evidence of musical absence", result["warnings"][0])

    def test_unknown_target_is_candidate_only(self):
        bundle = load(self.fixtures / "pitch-inflection-unknown-target.fixture.json")
        result = self.bridge.align_evidence(["concept:blue-notes"], bundle)
        self.assertEqual(result["alignment_status"], "partial")
        self.assertEqual(result["requirements"][0]["status"], "candidate_only")
        self.assertIn("obs-pitch-unknown", result["requirements"][0]["candidate_observation_ids"])

    def test_wrong_source_type_is_not_accepted(self):
        bundle = load(self.fixtures / "pitch-inflection.fixture.json")
        bundle["source_type"] = "model_estimate"
        result = self.bridge.align_evidence(["concept:blue-notes"], bundle)
        self.assertEqual(result["requirements"][0]["status"], "source_incompatible")

    def test_wrong_granularity_is_not_accepted(self):
        bundle = load(self.fixtures / "pitch-inflection.fixture.json")
        bundle["granularity"]["kind"] = "section"
        result = self.bridge.align_evidence(["concept:blue-notes"], bundle)
        self.assertEqual(result["requirements"][0]["status"], "granularity_incompatible")

    def test_syncopation_requires_both_metrical_reference_and_event_placement(self):
        bundle = load(self.fixtures / "meter-only.fixture.json")
        result = self.bridge.align_evidence(["concept:syncopation"], bundle)
        self.assertEqual(result["alignment_status"], "partial")
        statuses = {x["requirement_id"]: x["status"] for x in result["requirements"]}
        self.assertEqual(statuses["metrical-reference"], "matched")
        self.assertEqual(statuses["accented-event-placement"], "missing")

    def test_missing_evidence_is_never_returned_as_contradiction(self):
        bundle = load(self.fixtures / "aggregate-rms.fixture.json")
        result = self.bridge.align_evidence(["rule:common-12-bar-blues-scheme"], bundle)
        self.assertEqual(result["requirements"][0]["status"], "missing")
        self.assertEqual(result["claim_conclusion"], "not_assessed")
        self.assertNotIn("contradicts", json.dumps(result))

    def test_scope_mismatch_requests_review_not_automatic_rejection(self):
        bundle = load(self.fixtures / "harmonic-cycle.fixture.json")
        result = self.bridge.align_evidence(
            ["rule:common-12-bar-blues-scheme"],
            bundle,
            task_context={"traditions":["Carnatic"]}
        )
        self.assertEqual(result["alignment_status"], "mapped")
        self.assertEqual(result["scope_checks"][0]["status"], "review_needed")
        self.assertTrue(any("scope dimension needs Agent review" in x for x in result["warnings"]))

    def test_complete_cycle_coverage_is_left_for_agent_review(self):
        bundle = load(self.fixtures / "harmonic-cycle.fixture.json")
        result = self.bridge.align_evidence(["rule:common-12-bar-blues-scheme"], bundle)
        req = result["requirements"][0]
        self.assertEqual(req["status"], "matched")
        self.assertEqual(req["coverage_review"], "agent_review_required")
        self.assertIn("cannot determine phrase/cycle completeness", req["notes"])

    def test_provenance_uncertainty_and_limitations_are_preserved(self):
        bundle = load(self.fixtures / "pitch-inflection.fixture.json")
        result = self.bridge.align_evidence(["concept:blue-notes"], bundle)
        self.assertEqual(result["provenance"]["source_type"], bundle["source_type"])
        self.assertEqual(result["provenance"]["producer"], bundle["producer"])
        self.assertEqual(result["provenance"]["uncertainty"], bundle["uncertainty"])
        self.assertEqual(result["provenance"]["limitations"], bundle["limitations"])

    def test_draft_knowledge_is_not_exposed_by_bridge(self):
        with self.assertRaises(PermissionError):
            self.bridge.build_evidence_plan(["style_profile:funk"])

    def test_duplicate_observation_ids_are_rejected(self):
        bundle = load(self.fixtures / "pitch-inflection.fixture.json")
        bundle["observations"].append(dict(bundle["observations"][0]))
        with self.assertRaisesRegex(ValueError, "duplicate observation_id"):
            self.bridge.align_evidence(["concept:blue-notes"], bundle)


    def test_observation_registry_rejects_unknown_type_from_mapping(self):
        bundle = load(self.fixtures / "pitch-inflection.fixture.json")
        bundle["observations"][0]["observation_type"] = "unregistered_pitch_magic"
        result = self.bridge.align_evidence(["concept:blue-notes"], bundle)
        self.assertEqual(result["alignment_status"], "insufficient")
        self.assertEqual(result["unregistered_observation_ids"], ["obs-pitch-001"])
        self.assertTrue(any("not in the Core vocabulary" in x for x in result["warnings"]))

    def test_registered_observation_type_rejects_incompatible_target_class(self):
        bundle = load(self.fixtures / "pitch-inflection.fixture.json")
        bundle["observations"][0]["target"] = "harmonic_layer"
        result = self.bridge.align_evidence(["concept:blue-notes"], bundle)
        self.assertEqual(result["requirements"][0]["status"], "target_mismatch")
        self.assertEqual(
            result["requirements"][0]["rejected_observations"][0]["reason"],
            "observation_type_target_incompatible"
        )

    def test_all_rhythm_vertical_slice_mappings_align_synthetic_bundle(self):
        bundle = load(self.fixtures / "rhythmic-organization-slice.fixture.json")
        cases = [
            ("concept:rhythm","rhythmic-event-organization"),
            ("concept:meter","metrical-grouping"),
            ("concept:syncopation","metrical-reference"),
            ("concept:swing","swing-subdivision-and-performance"),
            ("concept:groove","separate-rhythmic-part-events"),
            ("concept:groove","multi-layer-groove-organization"),
            ("concept:polyrhythm","simultaneous-rhythm-patterns"),
            ("concept:ostinato","recurring-pattern-identity"),
            ("concept:texture","layer-activity-and-relations"),
            ("concept:form","section-and-formal-events"),
            ("concept:phrase","phrase-boundaries-and-gesture"),
            ("concept:call-and-response","initiating-and-answering-phrases"),
        ]
        for knowledge_id, requirement_id in cases:
            with self.subTest(knowledge_id=knowledge_id):
                result = self.bridge.align_evidence([knowledge_id], bundle)
                statuses = {x["requirement_id"]:x["status"] for x in result["requirements"]}
                self.assertEqual(statuses[requirement_id],"matched")
                self.assertEqual(result["claim_conclusion"],"not_assessed")

    def test_prototype_mapping_status_is_exposed_to_agent(self):
        plan = self.bridge.build_evidence_plan(["concept:groove"])
        self.assertEqual(plan["requirements"][0]["mapping_status"],"prototype")
        self.assertEqual(plan["observation_registry_version"],"1.0")
        self.assertTrue(any("not domain-approved" in x for x in plan["warnings"]))


if __name__ == "__main__":
    unittest.main()
