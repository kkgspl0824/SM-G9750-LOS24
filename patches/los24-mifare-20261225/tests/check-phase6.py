"""Exercise the two pinned NFC routines before and after applying the patch."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

if not __debug__:
    raise RuntimeError("Assertions required")
tests = Path(__file__).resolve().parent
project = tests.parent
spec = json.loads((project / "source-index.json").read_text())["projects"]["packages/modules/Nfc"]
main, = spec["files"]
encoder, = spec["dependencies"]


def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def routine(text, header):
    start = text.index(header)
    return text[start:text.index("\n}", start) + 2] + "\n"


with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp)
    for name in (main, encoder):
        dst = root / name
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(Path(sys.argv[1]) / name, dst)
    assert digest(root / encoder) == spec["dependencies"][encoder]
    patch = project / spec["patch"]
    assert digest(patch) == spec["sha256"]
    env = dict(os.environ, GIT_CEILING_DIRECTORIES=str(root.parent))
    for patched, state in enumerate(("before", "after")):
        if patched:
            subprocess.run(["git", "apply", "--whitespace=error", patch], cwd=root, env=env, check=True)
        assert digest(root / main) == spec["files"][main][state]
        code = (root / main).read_text()
        a = code.index("#if (NFC_RW_ONLY == FALSE)", code.index("tNFC_CB nfc_cb;"))
        table = code[a:code.index("\n};", a) + 3]
        send = routine((root / encoder).read_text(), "uint8_t nci_snd_discover_map_cmd(")
        mapper = routine(code, "tNFC_STATUS NFC_DiscoveryMap(")
        (root / "discovery.inc").write_text(table + "\n" + send + mapper)
        for rw in (0, 1):
            subprocess.run([os.getenv("CXX", "g++"), "-std=c++17", "-Wall", "-Wextra",
                            "-Werror", f"-DNFC_RW_ONLY={rw}", f"-DPATCHED={patched}",
                            "-I", root, tests / "host.cpp", "-o", root / "test"], check=True)
            subprocess.run([root / "test"], check=True)
    subprocess.run(["git", "apply", "-R", patch], cwd=root, env=env, check=True)
    assert digest(root / main) == spec["files"][main]["before"]
print("PASS: pinned discovery map + NCI encoder, baseline and fixed, both NFC_RW_ONLY modes")
