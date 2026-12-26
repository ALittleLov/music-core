# Music Core

Search a small, source-linked music reference in Chinese and English. Check which observations an analysis would need and where the evidence falls short. Works offline with Python 3.12 or later. No third-party runtime dependencies.

**Developer preview · 0.1.30a1** · [简体中文](README.zh-CN.md)

Music Core is a standalone library. It can optionally import note estimates from [Music Evidence Engine](https://github.com/ALittleLov/music-evidence-engine) 0.1.6. You can use the reference, Python API, CLI and RPC without installing Engine or DSH.

The P43 data snapshot includes 67 internally reviewed records, one draft and 36 bibliographic entries. No project license is included for the code or knowledge pack.

## Try a question

From the repository root, run these commands without installing anything.

```sh
python -m music_core.cli search "切分" --limit 1
python -m music_core.cli get concept:syncopation
python -m music_core.cli related concept:syncopation
python -m music_core.cli search "sidechain compression attack and release settings" --strict-abstention
```

The first query returns `concept:syncopation`. The last returns no records. Strict search suppresses weak lexical candidates and can miss relevant material. Broader search can surface tangential hits. Inspect each result's scope, supporting references and limitations.

```python
from music_core import MusicCore, MusicBridge

core = MusicCore()
record = core.search_knowledge("切分", max_results=1)["results"][0]
print(record["record_id"], record["content"]["source_refs"][0]["title"])
bridge = MusicBridge(core)
plan = bridge.build_evidence_plan([record["record_id"]])
print([r["requirement_id"] for r in plan["requirements"]])
```

The two requirements concern a metrical reference and the placement of accented events. For a worked example, supply just the metrical reference from the included synthetic test fixture.

```python
import json
from pathlib import Path
from music_core import MusicBridge, MusicCore

bundle = json.loads(Path("tests/fixtures/meter-only.fixture.json").read_text(encoding="utf-8"))
alignment = MusicBridge(MusicCore()).align_evidence(["concept:syncopation"], bundle)
print(alignment["alignment_status"], alignment["claim_conclusion"])
# partial not_assessed
```

An evidence match describes compatibility with declared requirements. Establishing actual syncopation needs a musical judgment about event placement against a credible meter. A missing observation cannot establish absence.

## Install locally

Use a clean virtual environment. For a supplied wheel, run the following in its directory. This command works without a package index.

```sh
python -m pip install --no-index --no-deps music_core-0.1.30a1-py3-none-any.whl
music-core search "meter" --limit 1
```

To install from this checkout instead, use `python -m pip install .` with access to the pinned build backend. If that backend is already installed, use `python -m pip install --no-build-isolation --no-index --no-deps .`. The package ships its data, so installed commands run from any directory.

## Integrate

The `music-core-rpc` command reads **one JSON line per process** from standard input. From source, use `python -m music_core.rpc`. Try the following in a POSIX shell.

```sh
printf '%s\n' '{"operation":"search","arguments":{"query":"meter","max_results":2}}' | python -m music_core.rpc
```

A successful response contains `ok` and `result`. Errors contain `ok: false` and an `error` object. Exit codes are 0 for success, 1 for invalid requests or operation errors and 2 for empty or oversized input. Requests are bounded at 1,048,576 characters including the newline. Use UTF-8. RPC supports these operations.

| Purpose | Operations |
| --- | --- |
| Inventory | `status` |
| Lookup | `search`, `search_rules`, `get_record`, `get_related`, `get_source`, `navigate` |
| Styles | `get_style_profile`, `compare_styles` |
| Evidence | `reasoning_context`, `get_relation_guides`, `assemble_context` |

Use `{"operation":"status"}` to check the loaded snapshot. `--package` switches the CLI or RPC to a trusted local data directory containing `knowledge/`. RPC also accepts `MUSIC_CORE_ROOT` from the launching environment. Leave both unset to use the installed data. See [RPC dispatch](music_core/rpc.py) and [schemas](music_core/data/schemas/) for exact arguments and evidence structures.

Standard search and RPC hide draft profiles. A reviewed record may still refer to a draft ID in raw `relations` or `related_styles`. Use `get_related` for filtered targets. The explicit CLI `--include-draft` switch and Python `include_draft=True` expose drafts for review.

## Optional note estimates

This import accepts an existing full `polyphonic-notes/v1` JSON result from the `dettato-static8-hann-v1` algorithm. It requires no Engine installation. Supply a local file and the SHA-256 of the audio actually analyzed.

```sh
python -m music_core.engine_note_import notes.json \
  --analyzed-audio-sha256 "$AUDIO_SHA256" --media-ref demo \
  --input-kind mixture --media-offset-s 0
```

Use the crop start in seconds for `--media-offset-s` when the analyzed file is a crop. Engine event times already include the analysis interval origin. Adding that origin again would shift the events twice. The importer hashes the JSON bytes itself. It accepts the supplied audio digest and input label as declarations.

The output contains `bundle`, `boundary_candidates` and `audit`. Only events fully contained in the interval enter the bundle. Others retain their input indices and times in the boundary list. Events remain model estimates with an unknown target. A slot or a label on a stem cannot establish which instrument produced a particular note. A missing event can be a missed detection. For large bundles use Python directly, selecting a relevant passage before evidence assembly.

```python
from music_core.engine_note_import import import_engine_note_events
import json

# Synthetic JSON and a stand-in audio digest for this example only.
example = {
    "schema": "polyphonic-notes/v1", "algorithm": "dettato-static8-hann-v1",
    "interval": [0, 1], "boundary_note": "synthetic", "diagnostics": {},
    "notes_json": [{"onset": 0.1, "offset": 0.5, "pitch": 60, "conf": 0.7, "slot": 1}],
}
packet = import_engine_note_events(json.dumps(example).encode(),
                                   analyzed_audio_sha256="a" * 64, media_ref="demo")
print(packet["bundle"]["observations"][0]["target"])  # unknown
```

## Optional local checks

These Python modules read supplied data. The examples in [test_local_review.py](tests/test_local_review.py) construct small synthetic inputs for every interface.

| Module and function | Input and limits |
| --- | --- |
| `pair_pitch_review.review` | Two identified frequency tracks on one declared recording clock. Compares only positive Hz pairs at identical ticks. Zero, null and absent rows stay distinct. Candidate changes cannot establish note attacks. |
| `window_view.window_view` | Two adjacent equal windows of 1–8 bars each on a declared 4/4 grid. Compares event occupancy for known rhythmic parts. Incomplete capture stays unknown. Expansion requires an unchanged `view_ref`. |
| `question_topics.route_topics` | Experimental Chinese topic cues, returned separately from strict search. A matching cue supplies a topic to inspect. |
| `evidence_review.diagnose` | Experimental half-second, PCM-linked level summaries. Optional class estimates must share a clock and declared provenance. |
| `source_review.review_sources` | Experimental comparison for a specific two-separator and tagger measurement format. Requires precomputed measurements with matching producer names, rule and model hashes, levels and tag order. It flags disagreements without choosing a ground truth. |

The two experimental measurement formats are separate from note estimates. No model, media, external measurement generator or dataset adapter ships here. Model identifiers in the code specify input compatibility. To compare two supplied frequency tracks, use Python or pass the same arguments as a JSON object to `python -m music_core.pair_pitch_review tracks.json`.

```python
from music_core.pair_pitch_review import review

common = dict(recording="demo", kind="annotation")
a = dict(common, id="A", label="first", ref="demo:a", rows=[[0, 220], [1, None]])
b = dict(common, id="B", label="second", ref="demo:b", rows=[[0, 440], [1, 330]])
out = review(a, b, start_s=0, end_s=2, hop_s=1)
print(out["counts"]["paired"], out["distribution"]["near_positive_octave"])  # 1 1
```

## Scope and sources

Music Core does no audio analysis, network access, model inference or hosting. No dataset, model weights, host adapter, installer script for another application or private evaluation inputs are included. Input annotations, provenance and timestamps come from the caller. Independent recordings require separate alignment.

See [source and rights notes](music_core/data/SOURCES.md). Source rights labels describe the referenced works. They do not grant reuse rights in this package. Reviewer names have been generalized to project roles. Review status, scope and source attribution are retained, and the bilingual index is bound to these distributed records by SHA-256.

## Check the build

```sh
python -B -S -m unittest discover -s tests
python -m pip install -r requirements-dev.txt
python -B tools/validate_schemas.py
python -B tools/check_install.py --out dist
```

The first command requires only Python. The last two require the development dependencies and pip. The install check builds a source distribution, reruns the tests from that archive, builds and inspects its wheel, installs it into a fresh virtual environment without network access and exercises the installed interfaces. The workflow in `.github/workflows/` runs these checks without publishing.
