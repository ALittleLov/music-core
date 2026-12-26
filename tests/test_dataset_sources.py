import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
SOURCES = ROOT / "music_core/data/knowledge" / "sources"

def load(name):
    return json.loads((SOURCES/name).read_text(encoding="utf-8"))

class DatasetSourceTests(unittest.TestCase):
    def test_gmd_is_registered_with_attribution_and_performance_caveats(self):
        src = load("groove-midi-dataset.json")
        self.assertEqual(src["source_type"],"dataset")
        self.assertEqual(src["rights"]["license"],"CC BY 4.0")
        self.assertIn("Roland TD-11",src["reliability_notes"])
        self.assertIn("performer",src["reliability_notes"].lower())

    def test_slakh_uses_deduplicated_split_and_exact_per_stem_midi_pairing(self):
        src = load("slakh2100-redux.json")
        self.assertEqual(src["rights"]["license"],"CC BY 4.0")
        self.assertIn("1,710",src["reliability_notes"])
        self.assertIn("MIDI/SXX.mid",src["reliability_notes"])
        self.assertIn("stems/SXX.flac",src["reliability_notes"])

    def test_slakh_mirror_is_not_mistaken_for_the_authoritative_dataset(self):
        src = load("slakh2100-redux-hf-mirror.json")
        self.assertEqual(src["rights"]["status"], "unknown")
        self.assertEqual(src["rights"]["license"], None)
        self.assertIn("third-party", src["rights"]["redistribution_note"])

    def test_medleydb_is_not_treated_as_open_redistribution(self):
        src = load("medleydb.json")
        self.assertEqual(src["rights"]["status"],"reference_only")
        self.assertIn("noncommercial",src["rights"]["redistribution_note"].lower())

if __name__ == "__main__":
    unittest.main()
