"""Pinned SM-G9750 increments. The original kit is strictly read-only."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
from xml.etree import ElementTree as ET

if not __debug__:
    raise RuntimeError("Assertions required")

HERE = Path(__file__).resolve().parents[1]
ROOT = HERE.parents[1]
KIT = HERE.parent / "SM-G9750-LOS24-VoLTE-speaker-20261223"
GROUPS = ("runtime-opt-20261223", "log-noise-opt-20261224", "boost-opt-20261224",
          "scroll-opt-20261224", "scroll-boost-20261224")
PATCHES = [ROOT / "patches" / ("los24-" + name) for name in GROUPS]
AUDIO = "frameworks/av/services/audiopolicy/managerdefault/AudioPolicyManager.cpp"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest() if path.exists() else None


def load(path):
    return json.loads(path.read_text())


def plan():
    manifest = KIT / "manifests/pinned.xml"
    pins = {x.get("path", x.get("name")): x.get("revision")
            for x in ET.parse(manifest).findall("project")}
    rom = load(KIT / "metadata/reproduction-contract.json")["latest_ROM_sha256"]
    previous = "patches/los24-speaker-20261222"
    steps = []
    for group in PATCHES:
        spec = load(group / "source-index.json")
        assert spec["base_patch_set"] == previous and spec["base_rom_sha256"] == rom
        previous = str(group.relative_to(ROOT))
        assert digest(manifest) == spec["manifest_sha256"] == digest(group / spec["manifest"])
        subprocess.run(["sha256sum", "--quiet", "-c", "SHA256SUMS"], cwd=group, check=True)
        for project, item in spec["projects"].items():
            assert pins[project] == item["head"]
            steps.append((Path("source") / project, group / item["patch"], item))
        if "packaging" in spec:
            item = spec["packaging"]
            steps.append((Path("stage"), group / item["patch"], item))
    assert len(steps) == 11
    for _, patch, item in steps:
        assert digest(patch) == item["sha256"], patch
    return steps


def check(path, expected):
    assert not path.is_symlink() and path.resolve() == path, path
    assert digest(path) == expected, path


def apply(work, reverse=False):
    steps = plan()
    for folder, patch, item in reversed(steps) if reverse else steps:
        base = work / folder
        old, new = ("after", "before") if reverse else ("before", "after")
        for name, hashes in item["files"].items():
            check(base / name, hashes[old])
        # The stage is not an Android Git project. Never discover a parent checkout.
        env = dict(os.environ, GIT_CEILING_DIRECTORIES=str(base.parent))
        cmd = ["git", "apply", "--whitespace=error"] + (["--reverse"] if reverse else [])
        subprocess.run([*cmd, "--check", patch], cwd=base, env=env, check=True)
        subprocess.run([*cmd, patch], cwd=base, env=env, check=True)
        for name, hashes in item["files"].items():
            check(base / name, hashes[new])
        assert subprocess.run([*cmd, "--check", patch], cwd=base, env=env,
                              capture_output=True).returncode != 0, patch
        print("reverse" if reverse else "apply", patch.parent.name, patch.name, flush=True)


def verify(work, speaker):
    tree, stage = work / "source", work / "stage"
    hashes = load(KIT / "metadata/source-hashes.json")
    assert len(hashes) == 1107
    if not speaker:
        hashes[AUDIO] = digest(KIT / "reference/AudioPolicyManager.cpp.before")
    expected = {Path("source") / name: sha for name, sha in hashes.items()}
    for path in (KIT / "recipe").rglob("*"):
        if path.is_file():
            expected[Path("stage") / path.relative_to(KIT / "recipe")] = digest(path)
    expected[Path("stage/pinned.xml")] = digest(KIT / "manifests/pinned.xml")
    affected = set()
    for folder, _, item in plan():
        for name, sha in item.get("dependencies", {}).items():
            check(work / folder / name, sha)
        for name, pair in item["files"].items():
            path = folder / name
            if path in expected:
                assert expected[path] == pair["before"], path
            expected[path] = pair["after"]
            affected.add(path)
    assert len(affected) == 17
    for path, sha in expected.items():
        check(work / path, sha)
    manifest = load(KIT / "metadata/restore-manifest.json")
    for name in manifest["deleted"]:
        assert not os.path.lexists(tree / name), name
    for name, meta in manifest["prebuilt_vendor_links"].items():
        link = tree / name
        assert link.is_symlink() and not os.path.isabs(os.readlink(link))
        assert link.resolve(strict=True) == KIT / meta["file"]
    assert os.access(stage / "finalize-target-files.py", os.X_OK)
    assert len(set((stage / "vendor-files.txt").read_text().splitlines())) == 14
    print("Verified", sum(p.parts[0] == "source" for p in expected),
          "sources, stage, deletions and vendor links. Speaker:", speaker)


if __name__ == "__main__":
    if sys.argv[1:] == ["check"]:
        plan()
    else:
        work = Path(os.environ["p"]).resolve()
        assert Path(os.environ["source_dir"]) == work / "source"
        assert Path(os.environ["stage"]) == work / "stage"
        action = sys.argv[1]
        assert action in ("apply", "ims", "speaker")
        if action == "apply":
            apply(work)
        verify(work, action == "speaker")
