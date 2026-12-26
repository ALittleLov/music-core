"""Build and verify a wheel from a fresh sdist, without contacting a package index."""
import argparse
import email
import gzip
import hashlib
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
import tempfile
import tomllib
import venv
import zipfile


ROOT = Path(__file__).resolve().parents[1]
VERSION = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]["version"]
EPOCH = 946684800


def check(ok, message):
    if not ok:
        raise RuntimeError(message)


def run(cmd, cwd, text=None):
    env = {**os.environ, "PIP_NO_INDEX": "1", "PIP_DISABLE_PIP_VERSION_CHECK": "1",
           "PYTHONUTF8": "1", "PYTHONDONTWRITEBYTECODE": "1", "SOURCE_DATE_EPOCH": str(EPOCH)}
    for name in ("PYTHONHOME", "PYTHONPATH", "MUSIC_CORE_ROOT"):
        env.pop(name, None)
    p = subprocess.run(cmd, cwd=cwd, input=text, encoding="utf-8", env=env, capture_output=True)
    if p.returncode:
        raise RuntimeError(f"{cmd[0]} exited {p.returncode}\n{p.stdout}\n{p.stderr}")
    return p.stdout


def copy_tree(dest):
    # Limit source distribution input to the known source tree.
    for pattern in ("pyproject.toml", "README.md", "README.zh-CN.md", "MANIFEST.in", "requirements-dev.txt", ".gitignore",
                    ".gitattributes", ".github/workflows/checks.yml", "tools/*.py", "tests/test_*.py",
                    "tests/fixtures/*.fixture.json", "music_core/*.py", "music_core/data/**/*.json",
                    "music_core/data/SOURCES.md"):
        for path in sorted(ROOT.glob(pattern)):
            check(path.is_file() and not path.is_symlink(), "unexpected source object")
            out = dest / path.relative_to(ROOT)
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_bytes(path.read_bytes())


def normalize(archive):
    # Set uid, gid, names and timestamps for identical builds on clean workstations.
    result = io.BytesIO()
    with tarfile.open(archive, mode="r:gz") as src, tarfile.open(fileobj=result, mode="w") as dest:
        for item in sorted(src.getmembers(), key=lambda m: m.name):
            check(item.isdir() or item.isfile(), f"unsafe member {item.name}")
            item.mtime, item.uid, item.gid = EPOCH, 0, 0
            item.uname = item.gname = ""
            item.mode = 0o755 if item.isdir() else 0o644
            item.pax_headers = {}
            dest.addfile(item, src.extractfile(item) if item.isfile() else None)
    archive.write_bytes(gzip.compress(result.getvalue(), mtime=0))


def build_and_test(work, output):
    source = work / "source"
    copy_tree(source)
    dist = work / "artifacts"
    dist.mkdir()
    # The pinned backend and its dependencies are already in the build environment.
    run([sys.executable, "-c", "import setuptools.build_meta as b,sys;b.build_sdist(sys.argv[1])", str(dist)], source)
    (sdist,) = dist.glob("*.tar.gz")
    normalize(sdist)
    with tarfile.open(sdist) as src:
        src.extractall(work / "unpacked", filter="data")
    (unpacked,) = (work / "unpacked").iterdir()
    for path in source.rglob("*"):
        if path.is_file() and not any(p.endswith(".egg-info") for p in path.parts):
            check((unpacked / path.relative_to(source)).read_bytes() == path.read_bytes(), f"sdist drift {path.name}")
    run([sys.executable, "-S", "-B", "-m", "unittest", "discover", "-s", "tests"], unpacked)
    run([sys.executable, "-c", "import setuptools.build_meta as b,sys;b.build_wheel(sys.argv[1])", str(dist)], unpacked)
    (wheel,) = dist.glob("*.whl")
    check(wheel.name == f"music_core-{VERSION}-py3-none-any.whl", "wrong wheel name")
    with zipfile.ZipFile(wheel) as whl:
        members = whl.namelist()
        check(len(members) == len(set(members)), "duplicate wheel entry")
        metadata_dir = f"music_core-{VERSION}.dist-info/"
        payload = {name for name in members if not name.startswith(metadata_dir)}
        expected = {p.relative_to(source).as_posix() for p in (source / "music_core").rglob("*") if p.is_file()}
        check(payload == expected, "incorrect wheel content")
        for name in payload:
            check(whl.read(name) == (source / name).read_bytes(), f"wheel drift {name}")
        meta = email.message_from_bytes(whl.read(metadata_dir + "METADATA"))
        check("Development Status :: 3 - Alpha" in meta.get_all("Classifier", []), "missing alpha marker")
        check(not meta.get("License") and not meta.get("License-Expression"), "unexpected project license")
        check(meta["Version"] == VERSION and not meta.get_all("Requires-Dist"), "wheel metadata mismatch")
    virtual = work / "isolated"
    venv.EnvBuilder(with_pip=False).create(virtual)
    bindir = virtual / ("Scripts" if os.name == "nt" else "bin")
    py = bindir / ("python.exe" if os.name == "nt" else "python")
    pip = [sys.executable, "-m", "pip", "--python", str(py)]
    run(pip + ["install", "--no-index", "--no-deps", str(wheel)], work)
    run(pip + ["check"], work)
    # Start with no project checkout in the import path and no third-party runtime packages.
    status = json.loads(run([str(bindir / "music-core-rpc")], work, '{"operation":"status"}\n'))
    expected = json.loads((source / "music_core/data/manifest.json").read_text(encoding="utf-8"))
    check(status["ok"] and status["result"]["manifest_version"] == expected["version"], "wrong installed version")
    check(status["result"]["review_status_counts"] == expected["review_status_counts"], "wrong installed counts")
    found = json.loads(run([str(bindir / "music-core"), "search", "切分", "--limit", "1"], work))
    check(found["results"][0]["record_id"] == "concept:syncopation", "installed CLI lookup failed")
    smoke = """from importlib.metadata import version, distributions
import json, music_core
from music_core.rpc import dispatch
from music_core import window_view, pair_pitch_review, source_review, evidence_review, question_topics
core = music_core.MusicCore()
assert "concept:syncopation" in question_topics.route_topics(core, "切分节奏")["knowledge_ids"]
assert {x.metadata['Name'].lower().replace('_','-') for x in distributions()} == {'music-core'}
assert music_core.__version__ == version('music-core')
assert set(core.records) == set(core._glosses)
assert dispatch(core, {'operation':'navigate','arguments':{'query':'律动'}})['claim_conclusion']=='not_assessed'
assert music_core.MusicBridge(core).observation_registry_version == '1.0'
print(music_core.__version__)"""
    check(run([str(py), "-I", "-c", smoke], work).strip() == VERSION, "isolated import failed")
    if (source / "music_core/engine_note_import.py").exists():
        raw = {"algorithm": "dettato-static8-hann-v1", "schema": "polyphonic-notes/v1", "interval": [0, 1],
               "boundary_note": "synthetic", "diagnostics": {},
               "notes_json": [{"onset": 0.2, "offset": 0.5, "pitch": 60, "conf": 0.7, "slot": 1}]}
        (work / "synthetic.json").write_text(json.dumps(raw), encoding="utf-8")
        result = json.loads(run([str(py), "-I", "-m", "music_core.engine_note_import", "synthetic.json",
                                 "--media-ref", "demo", "--analyzed-audio-sha256", "a"*64], work))
        check(result["bundle"]["observations"][0]["target"] == "unknown", "note import failed")
        print("Synthetic note import OK.")
    print("Source archive tests, wheel file parity, isolated install, pip check, Python API, CLI and RPC OK.")
    print(json.dumps(status["result"], sort_keys=True))
    for path in (sdist, wheel):
        print(hashlib.sha256(path.read_bytes()).hexdigest(), path.name)
        if output:
            output.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(path, output / path.name)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, help="retain the verified wheel and source archive")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as d:
        build_and_test(Path(d), args.out)
