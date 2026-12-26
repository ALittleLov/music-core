"""Optional development check. No network or datasets required."""
from pathlib import Path
import json

from jsonschema import Draft202012Validator, FormatChecker


ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "music_core/data"


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def validate():
    validators = {}
    for path in sorted((DATA / "schemas").glob("*.schema.json")):
        schema = read(path)
        Draft202012Validator.check_schema(schema)
        validators[path.name.split(".")[0]] = Draft202012Validator(schema, format_checker=FormatChecker())
    files = sorted((DATA / "knowledge/records").glob("*.json"))
    files.extend(sorted((DATA / "knowledge/sources").glob("*.json")))
    for path in files:
        validators["knowledge-record"].validate(read(path))
    validators["observation-registry"].validate(read(DATA / "knowledge/indexes/observation-types.json"))
    fixtures = sorted((ROOT / "tests/fixtures").glob("*.json"))
    for path in fixtures:
        validators["evidence-bundle"].validate(read(path))
    # Import from this checkout only after resolving the development dependency.
    import sys
    sys.path.insert(0, str(ROOT))
    from music_core import MusicBridge, MusicCore
    bridge = MusicBridge(MusicCore())
    ids = ["concept:blue-notes"]
    bundle = read(ROOT / "tests/fixtures/pitch-inflection.fixture.json")
    validators["evidence-plan"].validate(bridge.build_evidence_plan(ids))
    validators["evidence-alignment"].validate(bridge.align_evidence(ids, bundle))
    sys.path.insert(0, str(ROOT / "tests"))
    from test_engine_note_import import imp
    validators["evidence-bundle"].validate(imp()["bundle"])
    print(f"OK. {len(validators)} schemas, {len(files)} records and sources, {len(fixtures)} synthetic bundles, plan and alignment.")


if __name__ == "__main__":
    validate()
