#!/usr/bin/env python3
"""Replay SM-G9750 phase 3 from tracked inputs and exercise the patched Power HAL offline."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import textwrap
import xml.etree.ElementTree as ET

if not __debug__:
    raise RuntimeError("Run without -O")

HERE = Path(__file__).resolve().parent
PATCH = HERE.parent
ROOT = PATCH.parents[1]
SPEC = json.loads((PATCH / "source-index.json").read_text())
PROJECT = "device/samsung/beyond2qlte"
POWER = "android.hardware.power-service.beyond2qlte"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest() if path.exists() else None


def apply(tree, patch, *args):
    subprocess.run(["git", "apply", *args, patch], cwd=tree, check=True)


def replay(tree, spec):
    patch = PATCH / spec["patch"]
    assert sha(patch) == spec["sha256"]

    def verify(phase):
        for name, hashes in spec["files"].items():
            assert sha(tree / name) == hashes[phase], (name, phase)

    verify("before")
    apply(tree, patch, "--check", "--whitespace=error")
    apply(tree, patch, "--whitespace=error")
    verify("after")
    assert subprocess.run(["git", "apply", "--check", patch], cwd=tree,
                          stderr=subprocess.DEVNULL).returncode != 0
    apply(tree, patch, "--reverse")
    verify("before")
    apply(tree, patch, "--whitespace=error")
    verify("after")


def verify_packaging(stage, power, binary):
    files = (stage / "vendor-files.txt").read_text().splitlines()
    assert len(set(files)) == len(files) == 14
    hal, rc = f"/bin/hw/{POWER}", f"/etc/init/{POWER}.rc"
    assert all(name[1:] in files for name in (hal, rc))
    code = (stage / "finalize-target-files.py").read_text()
    compile(code, "finalize-target-files.py", "exec")
    check = textwrap.dedent(code[code.index("            power = '/bin/hw/"):
                                 code.index("            # Existing assertions")])
    init = power / (POWER + ".rc")
    cfg = init.read_text()
    for trigger, value in [("boot", 1), ("property:debug.beyondq.prefer_idle=0", 0),
                           ("property:debug.beyondq.prefer_idle=1", 1)]:
        assert f"on {trigger}\n    write /dev/stune/top-app/schedtune.prefer_idle {value}\n" in cfg
    assert "restart vendor.beyondq.power-default" in cfg
    assert "restorecon /sys/class/sec/tsp/input/enabled" in cfg
    contents = {hal: binary, rc: init}
    exec(check, dict(changed=list(contents), contents=contents))
    for paths, bad in [([hal], contents), ([rc], contents),
                       ([hal, rc], {hal: init, rc: init}), ([hal, rc], {hal: binary, rc: binary})]:
        try:
            exec(check, dict(changed=paths, contents=bad))
        except AssertionError:
            continue
        raise AssertionError("Invalid packaging accepted")


def host_test(temp, power, stage):
    # Types/functions are provided by host.cpp. Keep production includes intact.
    for name in ("aidl/android/hardware/power/Mode.h", "aidl/android/hardware/power/BnPower.h",
                 "android-base/file.h", "android-base/logging.h", "android-base/properties.h",
                 "android/binder_manager.h", "android/binder_process.h"):
        header = temp / name
        header.parent.mkdir(parents=True, exist_ok=True)
        header.touch()
    cxx = [os.getenv("CXX", "g++"), "-std=c++17", "-Wall", "-Wextra", "-Werror", "-pthread"]
    binary = temp / "test"
    subprocess.run([*cxx, "-I", temp, "-I", power, HERE / "host.cpp", "-rdynamic",
                    "-Wl,--wrap=clock_gettime", "-ldl", "-o", binary], check=True)
    verify_packaging(stage, power, binary)
    for api in (True, False):
        flags = [] if api else ["-DMISSING_RELEASE"]
        subprocess.run([*cxx, "-shared", "-fPIC", *flags, HERE / "fake-client.cpp",
                        "-o", temp / "libqti-perfd-client.so"], check=True)
        result = subprocess.run([binary, *flags], env={**os.environ, "LD_LIBRARY_PATH": str(temp)},
                                timeout=10, capture_output=True, text=True)
        assert result.returncode == 0, result.stderr
        if api:
            assert result.stderr.count("Failed to acquire timed perf lock") == 1
        else:
            assert "QTI perf lock API unavailable" in result.stderr


def main():
    manifest = PATCH / SPEC["manifest"]
    assert sha(manifest) == SPEC["manifest_sha256"]
    head = ET.parse(manifest).find(f".//project[@path='{PROJECT}']").get("revision")
    project = SPEC["projects"][PROJECT]
    assert head == project["head"]
    for test, digest in SPEC["tests"].items():
        assert sha(PATCH / test) == digest
    with tempfile.TemporaryDirectory() as tmp:
        temp = Path(tmp)
        device, stage = temp / "device", temp / "stage"
        for tree in (device, stage):
            subprocess.run(["git", "init", "-q", tree], check=True)
        apply(device, PATCH.parent / "los24-runtimefix8-nfc/device-samsung-beyond2qlte.patch",
              "--include=aidl/power/*")
        base = ROOT / "rebuild/SM-G9750-LOS24-runtimefix8-nfc-rebuildfix2-20261113/tools"
        hw = PATCH.parent / "los24-hw-features-sefix-20261130"
        shutil.copy2(base / "finalize-target-files.py", stage)
        shutil.copy2(hw / "vendor-files.txt", stage)
        apply(stage, hw / "finalize-target-files.patch")
        # Phase 1 records mode 0644, whereas the rebuild kit ships the script executable.
        finalizer = stage / "finalize-target-files.py"
        finalizer.chmod(0o644)
        apply(stage, PATCH.parent / "los24-runtime-opt-20261223/finalize-target-files.patch")
        finalizer.chmod(0o755)
        replay(device, project)
        replay(stage, SPEC["packaging"])
        host_test(temp, device / "aidl/power", stage)
    print("PASS: patch replay, HAL policy and worker, vendor fallback, init and packaging guards")


if __name__ == "__main__":
    main()
