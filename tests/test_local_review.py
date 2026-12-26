"""Small synthetic inputs. No recordings, music annotations or external model outputs."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from music_core import MusicCore
from music_core.evidence_review import diagnose, review_context
from music_core.pair_pitch_review import review
from music_core.question_topics import route_topics
from music_core import source_review as sr
from music_core.window_view import window_view


ROOT = Path(__file__).resolve().parents[1]


def paired_input():
    def track(label, rows):
        return dict(recording="synthetic", id=label, label=label, kind="annotation",
                    ref="fixture:" + label, rows=rows)
    return dict(left=track("A", [[0, 440], [1, None], [2, 0], [4, 440]]),
                right=track("B", [[0, 880], [1, 440], [2, 440], [3, 220], [4, 220]]),
                start_s=0, end_s=5, hop_s=1)


def two_bars():
    grid = dict(observation_id="g", observation_type="bar_beat_annotation", unit="seconds",
                target="rhythmic_structure", time_start=0.5, time_end=4.5,
                value=dict(timeline_id="synthetic", meter=[4, 4], downbeat_basis="fixture_annotation",
                           beat_times_s=[i/2 for i in range(1, 10)], anchor_error_ms=0, first_bar=1))
    part = dict(observation_id="p", observation_type="note_event", target="rhythmic_part", unit="seconds",
                time_start=0, time_end=5, value=dict(timeline_id="synthetic", part_id="demo",
                identity_basis="synthetic", event_count=3, capture=dict(start=0, end=5, complete=True),
                events=[dict(onset_s=t) for t in (0.51, 1.5, 2.50)]))
    return dict(schema_version="1.2", bundle_id="demo", source_type="symbolic_material",
                producer=dict(name="synthetic", version="1"), timebase="seconds",
                granularity=dict(kind="event", resolution_ms=1), coverage=dict(start=0, end=5),
                uncertainty=[], limitations=[], derived_from=[], observations=[grid, part])


def synthetic_bundles():
    ref = "pcm-sha256:" + "a"*64
    base = dict(schema_version="1.2", media_ref=ref, timebase="seconds",
                granularity=dict(kind="frame", resolution_ms=500), coverage=dict(start=0, end=3),
                uncertainty=[], limitations=["Synthetic example."], derived_from=[ref])
    mix = dict(base, bundle_id="mix", source_type="engine_measurement",
               producer=dict(name="P30 offline mix analysis", version="1.0"), observations=[])
    classes = dict(base, bundle_id="classes", source_type="model_estimate",
                   producer=dict(name="P31 class RMS from demucs-onnx 0.3.5 htdemucs_6s", version="1.0"),
                   observations=[])
    for i in range(6):
        timing = dict(time_start=i/2, time_end=(i+1)/2)
        mix["observations"].append(dict(timing, observation_id=f"m{i}", observation_type="rms_frame",
            target="full_mix", unit="dBFS", value=-20, raw_ref=ref+f"#frames={i*22050}-{(i+1)*22050}"))
        for label in ("bass", "drums", "vocals", "guitar"):
            cls = dict(class_estimate=label, rms_dbfs=-30, above_threshold=True, threshold_dbfs=-50)
            classes["observations"].append(dict(timing, observation_id=f"{label}{i}",
                observation_type="layer_activity", target="musical_layers", value=cls,
                raw_ref="npz-sha256:"+"b"*64+"#"+label))
    return [mix, classes]


def synthetic_measurements(bundles):
    fake_hash = "d" * 64
    m = dict(format="A33.sources.1", clock="clip_relative_seconds", source_type="model_estimate",
             media_ref=bundles[0]["media_ref"], bundle_sha256=list(map(sr.digest_json, bundles)),
             npz_sha256="b"*64, rules_sha256=sr.RULES, models_sha256=sr.MODELS, parameters=sr.PARAMS,
             tag_order=list(sr.TAGS), roles=list(sr.ROLES), frames=6*22050,
             versions={k:"synthetic" for k in ("numpy", "librosa", "soxr", "onnxruntime", "scipy")},
             signals_f64le_sha256=dict.fromkeys(sr.ROLES, fake_hash),
             spleeter_f64le_sha256=dict.fromkeys(sr.STEMS, fake_hash),
             cells=[dict(dict.fromkeys(sr.LEVELS, -30), start_s=i/2, cosine=0.1) for i in range(6)],
             windows=[dict(start_s=0, end_s=3, logits={k:[0]*len(sr.TAGS) for k in sr.ROLES},
                           mel_f32le_sha256=dict.fromkeys(sr.ROLES, fake_hash))])
    m["payload_sha256"] = sr.digest_json(m)
    return m


class PitchTests(unittest.TestCase):
    def test_signed_octaves_and_gaps(self):
        out = review(**paired_input())
        self.assertEqual([f["left"]["state"] for f in out["frames"]], ["positive", "null", "zero", "no_row", "positive"])
        self.assertEqual(out["counts"]["paired"], 2)
        self.assertEqual(out["distribution"]["near_positive_octave"], 1)
        self.assertEqual(out["distribution"]["near_negative_octave"], 1)
        self.assertIsNone(out["segments"][-1]["adjacent_delta_cents"])

    def test_clock_mismatch(self):
        case = paired_input()
        case["right"]["recording"] = "unrelated"
        with self.assertRaises(ValueError):
            review(**case)
        case = paired_input()
        case["right"]["rows"][0][0] = 0.001
        with self.assertRaises(ValueError):
            review(**case)

    def test_cli_rejects_duplicate_keys(self):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "synthetic.json"
            cmd = [sys.executable, "-S", "-B", "-m", "music_core.pair_pitch_review", str(f)]
            f.write_text(json.dumps(paired_input()), encoding="utf-8")
            self.assertEqual(json.loads(subprocess.check_output(cmd, cwd=ROOT)), review(**paired_input()))
            f.write_text('{"left":1, "left":2}', encoding="utf-8")
            p = subprocess.run(cmd, capture_output=True, cwd=ROOT)
            self.assertEqual(p.returncode, 2)
            self.assertIn(b"duplicate JSON key", p.stderr)


class WindowTests(unittest.TestCase):
    def setUp(self):
        self.case = two_bars()
        self.args = dict(bundle_id="demo", grid_obs="g", first_bar=1, bars_per_window=1)

    def test_adjacent_windows(self):
        out = window_view(self.case, **self.args)
        self.assertEqual(out["claim_conclusion"], "not_assessed")
        beats = out["parts"][0]["beats"]
        self.assertEqual(beats[0]["bar_pairs"], {"both_hit": [[1, 2]]})
        self.assertEqual(beats[2]["bar_pairs"], {"left_only": [[1, 2]]})
        self.assertEqual(beats[1]["bar_pairs"], {"both_empty": [[1, 2]]})

    def test_unknown_capture(self):
        self.case["observations"][1]["value"]["capture"]["complete"] = False
        out = window_view(self.case, **self.args)
        self.assertTrue(all(b["bar_pairs"] == {"unknown": [[1, 2]]} for b in out["parts"][0]["beats"]))

    def test_expansion_requires_same_content(self):
        ref = window_view(self.case, **self.args)["view_ref"]
        out = window_view(self.case, **self.args, expand=True, expected_ref=ref)
        self.assertIn("cells", out["parts"][0])
        self.case["observations"][1]["value"]["events"][0]["onset_s"] = 0.52
        with self.assertRaises(ValueError):
            window_view(self.case, **self.args, expand=True, expected_ref=ref)


class LocalReviewTests(unittest.TestCase):
    def test_candidates_only(self):
        core = MusicCore()
        result = route_topics(core, "切分节奏")
        self.assertEqual(result["question_coverage"], "not_assessed")
        self.assertIn("concept:syncopation", result["knowledge_ids"])
        ctx = review_context(core, "切分节奏")
        self.assertIsNone(ctx["context"])
        self.assertEqual(ctx["route"], result)

    def test_mix_only_and_class_activity(self):
        data = synthetic_bundles()
        self.assertIsNone(diagnose(data[:1])["activity"])
        out = diagnose(data)
        self.assertEqual(out["claim_conclusion"], "not_assessed")
        self.assertEqual(out["activity"]["vocals"]["first_pair_s"], 0)
        data[1]["media_ref"] = "pcm-sha256:" + "c"*64
        with self.assertRaises(ValueError):
            diagnose(data)

    def test_relative_model_diagnostics(self):
        bundles = synthetic_bundles()
        measurements = synthetic_measurements(bundles)
        result = sr.review_sources(bundles, measurements)
        self.assertEqual(result["claim_conclusion"], "not_assessed")
        self.assertIn("low_waveform_similarity", result["cells"][0]["flags"])
        measurements["cells"][1]["cosine"] = 0.99
        with self.assertRaises(ValueError):
            sr.review_sources(bundles, measurements)
