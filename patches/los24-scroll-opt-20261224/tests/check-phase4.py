#!/usr/bin/env python3
"""Replay offline. Optional argument: pristine pinned frameworks/native directory."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import tempfile
from xml.etree import ElementTree

HERE = Path(__file__).resolve().parent
PATCH = HERE.parent
SF = Path("services/surfaceflinger")
CPP = SF / "Scheduler/Scheduler.cpp"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_timer(tmp, native, cxx):
    # Adapt only Android logging, time types and systemTime to glibc.
    for rel, body in {
        "android-base/thread_annotations.h": "",
        "scheduler/Time.h": "namespace android { using Duration = std::chrono::nanoseconds; }",
        "utils/Log.h": """#include <cstdlib>
#define LOG_ALWAYS_FATAL_IF(x, ...) do { if (x) std::abort(); } while (false)
#define LOG_ALWAYS_FATAL(...) std::abort()
#define ALOGW(...) ((void)0)
""",
        "utils/Timers.h": """#include <linux/types.h>
using nsecs_t = int64_t;
inline nsecs_t systemTime(clockid_t clock) {
    timespec t{};
    if (clock_gettime(clock, &t)) std::abort();
    return t.tv_sec * 1000000000LL + t.tv_nsec;
}
""",
    }.items():
        path = tmp / rel
        path.parent.mkdir(exist_ok=True)
        path.write_text(body)
    source = native / SF
    subprocess.run([*cxx, "-DREAL_TIMER", "-include", "atomic", "-I", source,
                    source / "Scheduler/OneShotTimer.cpp", "-o", tmp / "real"], check=True)
    subprocess.run([tmp / "real"], check=True, timeout=10)
    print("PASS: pinned OneShotTimer startup, extension, repeated hint, expiry, disable and doze")


def main():
    if not __debug__:
        raise RuntimeError("Assertions must be enabled")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("native", type=Path, nargs="?")
    native = parser.parse_args().native
    spec = json.loads((PATCH / "source-index.json").read_text())
    manifest = PATCH / spec["manifest"]
    assert sha(manifest) == spec["manifest_sha256"]
    source = spec["projects"]["frameworks/native"]
    assert ElementTree.parse(manifest).find(".//project[@path='frameworks/native']").get(
        "revision") == source["head"]
    patch = PATCH / source["patch"]
    assert sha(patch) == source["sha256"]
    for name, digest in spec["tests"].items():
        assert sha(PATCH / name) == digest, name
    hashes = source["files"][str(CPP)]
    if native:
        native = native.resolve()
        for name, digest in source["dependencies"].items():
            assert sha(native / name) == digest, name
    with tempfile.TemporaryDirectory() as root:
        tmp = Path(root)
        dest = tmp / CPP
        dest.parent.mkdir(parents=True)
        shutil.copyfile(native / CPP if native else HERE / "Scheduler.cpp.in", dest)
        before = dest.read_bytes()
        if native:
            assert sha(dest) == hashes["before"]
        subprocess.run(["git", "init", "-q", tmp], check=True)
        cmd = ["git", "-C", tmp, "apply", "--whitespace=error"]
        subprocess.run([*cmd, "--check", patch], check=True)
        subprocess.run([*cmd, patch], check=True)
        assert subprocess.run([*cmd, "--check", patch], capture_output=True).returncode != 0
        if native:
            assert sha(dest) == hashes["after"]
        text = dest.read_text()
        start = text.index("void Scheduler::onTouchHint()")
        end = text.index("bool Scheduler::setDisplayPowerMode", start)
        (tmp / "hint.inc").write_text(text[start:end])
        subprocess.run([*cmd, "-R", patch], check=True)
        assert dest.read_bytes() == before
        cxx = [os.environ.get("CXX", "g++"), "-std=c++20", "-Wall", "-Wextra", "-Werror",
               "-pthread", *shlex.split(os.environ.get("CXXFLAGS", "")), "-UNDEBUG",
               "-I", tmp, HERE / "host.cpp"]
        subprocess.run([*cxx, "-o", tmp / "host"], check=True)
        for case in ("target", "model", "device", "chip", "override-off", "custom"):
            subprocess.run([tmp / "host", case], check=True, timeout=5)
        print("PASS:", "full" if native else "fixture", "patch replay, device/display gates,"
              " 200/800 ms windows, video timing and switch")
        if native:
            test_timer(tmp, native, cxx)


if __name__ == "__main__":
    main()
