#!/usr/bin/env python3
"""Replay stages 3 and 5 and test the real service against the phase 3 fake vendor."""
import hashlib
import importlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from xml.etree import ElementTree

if not __debug__:
    raise RuntimeError("Assertions must be enabled")

PATCH = Path(__file__).resolve().parents[1]
BASE = PATCH.parent / "los24-boost-opt-20261224"
SPEC = json.loads((PATCH / "source-index.json").read_text())
PROJECT = "device/samsung/beyond2qlte"


def main():
    manifest = PATCH / SPEC["manifest"]
    assert hashlib.sha256(manifest.read_bytes()).hexdigest() == SPEC["manifest_sha256"]
    head = ElementTree.parse(manifest).find(f".//project[@path='{PROJECT}']").get("revision")
    assert head == SPEC["projects"][PROJECT]["head"]
    for name, digest in SPEC["tests"].items():
        assert hashlib.sha256((PATCH / name).read_bytes()).hexdigest() == digest, name
    assert hashlib.sha256((BASE / "SHA256SUMS").read_bytes()).hexdigest() == SPEC["phase3_sums"]
    subprocess.run(["sha256sum", "--quiet", "-c", "SHA256SUMS"], cwd=BASE, check=True)
    sys.path.insert(0, str(BASE / "tests"))
    phase3 = importlib.import_module("check-phase3")
    assert phase3.SPEC["projects"][PROJECT]["head"] == head

    with tempfile.TemporaryDirectory() as tmp:
        temp = Path(tmp)
        device, stage, tests = temp / "device", temp / "stage", temp / "tests"
        for tree in (device, stage, tests):
            subprocess.run(["git", "init", "-q", tree], check=True)
        phase3.apply(device, PATCH.parent / "los24-runtimefix8-nfc/device-samsung-beyond2qlte.patch",
                     "--include=aidl/power/*")
        hw = PATCH.parent / "los24-hw-features-sefix-20261130"
        tools = PATCH.parents[1] / "rebuild/SM-G9750-LOS24-runtimefix8-nfc-rebuildfix2-20261113/tools"
        finalizer = stage / "finalize-target-files.py"
        shutil.copy2(tools / finalizer.name, finalizer)
        shutil.copyfile(hw / "vendor-files.txt", stage / "vendor-files.txt")
        phase3.apply(stage, hw / "finalize-target-files.patch")
        finalizer.chmod(0o644)
        phase3.apply(stage, PATCH.parent / "los24-runtime-opt-20261223/finalize-target-files.patch")
        finalizer.chmod(0o755)
        phase3.replay(device, phase3.SPEC["projects"][PROJECT])
        phase3.replay(stage, phase3.SPEC["packaging"])
        power = device / "aidl/power"
        phase3.host_test(temp, power, stage)
        old = (temp / "test").rename(temp / "phase3")

        # Reuse the phase 3 checker and extend its harness only in the temporary tree.
        for file in ("host.cpp", "fake-client.cpp"):
            shutil.copyfile(phase3.HERE / file, tests / file)
        phase3.PATCH, phase3.HERE = PATCH, tests
        phase3.replay(device, SPEC["projects"][PROJECT])
        phase3.replay(stage, SPEC["packaging"])
        phase3.replay(tests, SPEC["host"])
        phase3.host_test(temp, power, stage)
        try:
            phase3.verify_packaging(stage, power, old)
        except AssertionError:
            pass
        else:
            raise AssertionError("Phase 5 packaging accepted the phase 3 binary")
    print("PASS: stages 3 + 5 replay, default/off/on, burst timing, cancellation, idle gates,"
          " launch isolation, vendor fallback and stale HAL rejection")


if __name__ == "__main__":
    main()
