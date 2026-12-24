"""Exercise the production layer verifier in the frozen replay's temporary source tree."""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from layers import HERE, KIT, PATCHES, apply, digest, plan, verify


def run(*cmd, **kw):
    subprocess.run(cmd, check=True, **kw)


def snapshot(work):
    return {str(f.relative_to(work)): (os.readlink(f) if f.is_symlink() else digest(f),
                                       f.lstat().st_mode & 0o111)
            for folder in ("stage", "source") for f in (work / folder).rglob("*")
            if ".git" not in f.parts and (f.is_symlink() or f.is_file())}


def exercise(tree):
    work = tree.parent
    stage = work / "stage"
    shutil.copytree(KIT / "recipe", stage)
    shutil.copyfile(KIT / "manifests/pinned.xml", stage / "pinned.xml")
    inputs = HERE / "offline-inputs"
    listing = HERE / "tests/inputs.sha256"
    for line in listing.read_text().splitlines():
        sha, name = line.split()
        src, dest = inputs / name, tree / name
        if not dest.exists():
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(src, dest)
        assert digest(dest) == sha, name

    # Restore exactly the pre-speaker state in which the new entry applies the layers.
    av = tree / "frameworks/av"
    audio = stage / "frameworks-av.patch"
    run("git", "-C", av, "apply", "-R", audio)
    run(sys.executable, KIT / "tools/check-tree.py", tree, "ims")
    for i, group in enumerate(PATCHES, 1):
        extra = {1: [tree, stage / "finalize-target-files.py"], 2: [tree],
                 4: [tree / "frameworks/native"]}.get(i, [])
        run(sys.executable, "-B", group / f"tests/check-phase{i}.py", *extra)

    before = snapshot(work)
    apply(work)
    verify(work, False)
    after = snapshot(work)
    changes = {p for p in before.keys() | after.keys() if before.get(p) != after.get(p)}
    assert changes == {str(folder / name) for folder, _, item in plan() for name in item["files"]}
    apply(work, reverse=True)
    assert snapshot(work) == before
    apply(work)
    verify(work, False)
    assert snapshot(work) == after
    run("git", "-C", av, "apply", "--whitespace=error", audio)
    verify(work, True)

    for file in (stage / "vendor-files.txt", stage / "finalize-target-files.py",
                 tree / "device/samsung/beyond2qlte/aidl/power/Boosts.h"):
        saved = file.read_bytes()
        file.write_bytes(saved + b"\n")
        try:
            verify(work, True)
        except AssertionError as error:
            assert error.args == (file,), error
        else:
            raise AssertionError(f"Undetected change: {file}")
        file.write_bytes(saved)
    verify(work, True)
    print("PASS: 11 patches, 17 files, forward/reverse/repeat, both audio states and tamper tests")


if __name__ == "__main__":
    os.umask(0o077)
    for file in (HERE / "tools").glob("*.sh"):
        run("bash", "-n", file)
    run(sys.executable, "-B", HERE / "tests/test_candidate.py")
    # The checked baseline deletes its own temporary tree upon return. Add just a
    # final callback inside its context without altering the file or skipping checks.
    script = KIT / "tools/replay-offline.py"
    code = script.read_text() + "\n exercise(tree)\n"
    with tempfile.TemporaryDirectory() as tmp:
        os.environ["TMPDIR"] = tmp
        tempfile.tempdir = tmp
        exec(compile(code, str(script), "exec"), dict(__file__=str(script), exercise=exercise))
