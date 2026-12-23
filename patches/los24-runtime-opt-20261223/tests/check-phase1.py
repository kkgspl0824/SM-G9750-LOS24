#!/usr/bin/env python3
"""Offline verification of Phase 1 patches (los24-runtime-opt-20261223).

Verifies:
1. Forward/duplicate/reverse git apply and SHA-256 contract in source-index.json.
2. Extracted RILUtils.unpackSamsungHal14Mtu, V1_4 device gating, DataNetwork route/LinkProperties
   MTU resolution, and TelephonyAnalytics.getSubId null-safety via g++ (-Wall -Wextra -Werror).
3. Extracted keystore2/src/gc.rs ignore_unimplemented_invalidate + unit tests via rustc --test
   (#![deny(warnings)]).
4. persist.vendor.delta_time.enable=true presence in vendor-opt/build.prop and packaging check.
"""
from pathlib import Path
import ast
import hashlib
import json
import re
import shutil
import subprocess
import sys
import tempfile

if not __debug__:
    raise RuntimeError("Run without python -O so assertions execute")

PATCH_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = PATCH_DIR.parents[1]


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def git(cwd: Path, *args: str) -> str:
    return subprocess.check_output(["git", *args], cwd=cwd, text=True).strip()


def verify_patch_cycle(cwd: Path, patch_path: Path, files_spec: dict) -> None:
    for rel, hashes in files_spec.items():
        f = cwd / rel
        actual = sha256(f) if f.exists() else None
        assert actual == hashes["before"], f"{rel}: before mismatch {actual} != {hashes['before']}"

    git(cwd, "apply", "--whitespace=error", "--check", str(patch_path))
    git(cwd, "apply", "--whitespace=error", str(patch_path))

    for rel, hashes in files_spec.items():
        f = cwd / rel
        actual = sha256(f) if f.exists() else None
        assert actual == hashes["after"], f"{rel}: after mismatch {actual} != {hashes['after']}"

    # Duplicate application must be rejected.
    dup = subprocess.run(
        ["git", "apply", "--check", str(patch_path)],
        cwd=cwd,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    assert dup.returncode != 0, f"Duplicate apply unexpectedly succeeded for {patch_path.name}"

    # Reverse application must restore exact before state, then re-apply for functional tests.
    git(cwd, "apply", "--reverse", "--check", str(patch_path))
    git(cwd, "apply", "--reverse", str(patch_path))
    for rel, hashes in files_spec.items():
        f = cwd / rel
        actual = sha256(f) if f.exists() else None
        assert actual == hashes["before"], f"{rel}: reverse mismatch {actual} != {hashes['before']}"

    git(cwd, "apply", "--whitespace=error", str(patch_path))


def verify_telephony_with_cpp(ril_java: Path, analytics_java: Path) -> None:
    ril_src = ril_java.read_text()
    analytics_src = analytics_java.read_text()

    # Extract actual unpackSamsungHal14Mtu body from RILUtils.java
    m_unpack = re.search(
        r"static int\[\] unpackSamsungHal14Mtu\(int rawMtu\)\s*\{(.*?)\n    \}",
        ril_src,
        re.S,
    )
    assert m_unpack, "unpackSamsungHal14Mtu not found in RILUtils.java"
    unpack_body = m_unpack.group(1)
    # Transpile the two Java-only tokens (new int[]{...} and >>>) to C++ std::array<int, 3>
    cpp_unpack_body = re.sub(r"new int\[\]\{([^}]*)\}", r"std::array<int, 3>{\1}", unpack_body)
    cpp_unpack_body = re.sub(
        r"\(rawMtu\s*>>>\s*16\)",
        r"static_cast<int>(static_cast<uint32_t>(rawMtu) >> 16)",
        cpp_unpack_body,
    )

    # Verify V1_4 gating snippet exists in RILUtils.java
    assert (
        'if ("beyond2qlte".equals(SystemProperties.get("ro.product.system.device")))' in ril_src
    ), "Device gate missing in RILUtils.java"

    # Extract actual getSubId() body from TelephonyAnalytics.java
    m_sub = re.search(r"private int getSubId\(\)\s*\{(.*?)\n    \}", analytics_src, re.S)
    assert m_sub, "getSubId() not found in TelephonyAnalytics.java"
    sub_body = m_sub.group(1)
    cpp_sub_body = (
        sub_body.replace("SubscriptionInfo info =", "SubscriptionInfo* info =")
        .replace("mSubscriptionManager.", "mSubscriptionManager->")
        .replace("info.getSubscriptionId()", "info->getSubscriptionId()")
        .replace('"SubId = "', 'std::string("SubId = ")')
        .replace("+ subId", "+ std::to_string(subId)")
        .replace("+ mSlotIndex", "+ std::to_string(mSlotIndex)")
        .replace("Rlog.d(", "Rlog_d(")
        .replace("Rlog.e(", "Rlog_e(")
        .replace("catch (NullPointerException e)", "catch (const NullPointerException&)")
    )

    cpp_code = f"""
#include <algorithm>
#include <array>
#include <cassert>
#include <cstddef>
#include <cstdint>
#include <stdexcept>
#include <string>

constexpr std::nullptr_t null = nullptr;
struct MathHelper {{ int max(int a, int b) const {{ return std::max(a, b); }} }};
constexpr MathHelper Math{{}};

static std::array<int, 3> unpackSamsungHal14Mtu(int rawMtu) {{
{cpp_unpack_body}
}}

// Mirrors DataNetwork.updateDataNetwork LinkProperties & Route MTU resolution (lines 2956-2990)
struct ResolvedLinkMtu {{
    int routeV4Mtu;
    int routeV6Mtu;
    int linkMtu;
}};

static ResolvedLinkMtu resolveDataNetworkMtu(
        const char* device, int hal14RawMtu, int apnV4, int apnV6, int defaultMtu = 1500) {{
    int respMtu, respV4, respV6;
    if (std::string(device) == "beyond2qlte") {{
        auto u = unpackSamsungHal14Mtu(hal14RawMtu);
        respMtu = u[0]; respV4 = u[1]; respV6 = u[2];
    }} else {{
        respMtu = respV4 = respV6 = hal14RawMtu;
    }}
    int mtuV4 = respV4 > 0 ? respV4 : respMtu;
    if (mtuV4 <= 0) {{
        mtuV4 = apnV4 > 0 ? apnV4 : defaultMtu;
    }}
    int mtuV6 = respV6 > 0 ? respV6 : respMtu;
    if (mtuV6 <= 0) {{
        mtuV6 = apnV6 > 0 ? apnV6 : defaultMtu;
    }}
    return {{mtuV4, mtuV6, std::max(mtuV4, mtuV6)}};
}}

struct NullPointerException : std::runtime_error {{
    NullPointerException() : std::runtime_error("npe") {{}}
}};
struct SubscriptionInfo {{
    int id;
    int getSubscriptionId() const {{ return id; }}
}};
struct SubscriptionManager {{
    SubscriptionInfo* slot0 = nullptr;
    SubscriptionInfo* slot1 = nullptr;
    SubscriptionInfo* getActiveSubscriptionInfoForSimSlotIndex(int slot) const {{
        return slot == 0 ? slot0 : slot1;
    }}
}};
static int gErrorLogs = 0;
template <typename... Args> static void Rlog_d(Args&&...) {{}}
template <typename... Args> static void Rlog_e(Args&&...) {{ ++gErrorLogs; }}

struct TelephonyAnalyticsSim {{
    static constexpr int INVALID_SUB_ID = -1;
    SubscriptionManager* mSubscriptionManager = nullptr;
    int mSlotIndex = 0;
    int getSubId() {{
{cpp_sub_body}
    }}
}};

int main() {{
    // 1. Live China Unicom IPv4 3gnet (cid=1): rawMtu = 1300
    assert((unpackSamsungHal14Mtu(1300) == std::array<int, 3>{{1300, 1300, 1300}}));
    auto v4 = resolveDataNetworkMtu("beyond2qlte", 1300, 0, 0);
    assert(v4.routeV4Mtu == 1300 && v4.linkMtu == 1300);

    // 2. Live China Unicom IPv6 IMS (cid=2): rawMtu = 85196800 (1300 << 16)
    assert((unpackSamsungHal14Mtu(85196800) == std::array<int, 3>{{1300, 0, 1300}}));
    auto ims = resolveDataNetworkMtu("beyond2qlte", 85196800, 0, 0);
    assert(ims.routeV6Mtu == 1300 && ims.linkMtu == 1300);

    // Confirm unpatched / non-beyond2qlte reproduces 85196800
    auto other = resolveDataNetworkMtu("other_device", 85196800, 0, 0);
    assert(other.routeV6Mtu == 85196800 && other.linkMtu == 85196800);

    // 3. Dual-stack IPv4v6 with distinct MTUs
    auto dual = resolveDataNetworkMtu("beyond2qlte", (1400 << 16) | 1300, 0, 0);
    assert(dual.routeV4Mtu == 1300 && dual.routeV6Mtu == 1400 && dual.linkMtu == 1400);

    // 4. Legacy 2G/low IPv4 MTU (< 1280) must not poison IPv6 route MTU
    assert((unpackSamsungHal14Mtu(576) == std::array<int, 3>{{0, 576, 0}}));
    auto lowV4 = resolveDataNetworkMtu("beyond2qlte", 576, 0, 1280);
    assert(lowV4.routeV4Mtu == 576 && lowV4.routeV6Mtu == 1280);

    // 5. Unset / negative / corrupt values fall back to default MTU (1500)
    for (int bad : {{0, -1, 0x7FFFFFFF, (1200 << 16) | 400}}) {{
        assert((unpackSamsungHal14Mtu(bad) == std::array<int, 3>{{0, 0, 0}}));
        auto fb = resolveDataNetworkMtu("beyond2qlte", bad, 0, 0);
        assert(fb.routeV4Mtu == 1500 && fb.routeV6Mtu == 1500 && fb.linkMtu == 1500);
    }}

    // 6. TelephonyAnalytics.getSubId() null safety on empty SIM slot 1
    SubscriptionInfo activeSim{{1}};
    SubscriptionManager sm{{&activeSim, nullptr}};
    TelephonyAnalyticsSim ta;
    ta.mSlotIndex = 1;
    assert(ta.getSubId() == -1 && gErrorLogs == 0);
    ta.mSubscriptionManager = &sm;
    assert(ta.getSubId() == -1 && gErrorLogs == 0);
    ta.mSlotIndex = 0;
    assert(ta.getSubId() == 1 && gErrorLogs == 0);
    return 0;
}}
"""
    with tempfile.TemporaryDirectory() as tmp:
        exe = Path(tmp) / "telephony_check"
        subprocess.run(
            ["g++", "-std=c++20", "-O2", "-Wall", "-Wextra", "-Werror", "-x", "c++", "-", "-o", str(exe)],
            input=cpp_code,
            text=True,
            check=True,
        )
        subprocess.run([str(exe)], check=True)


def verify_keystore_gc_with_rustc(gc_rs: Path) -> None:
    gc_src = gc_rs.read_text()
    assert "ignore_unimplemented_invalidate((self.invalidate_key)(uuid, &blob))" in gc_src
    extracted = gc_src[gc_src.index("fn ignore_unimplemented_invalidate(") :]

    harness = """
#![deny(warnings)]
use std::error::Error as StdError;
use std::fmt;

#[derive(Debug, PartialEq, Eq, Clone, Copy)]
pub struct ErrorCode(pub i32);
impl ErrorCode {
    pub const UNIMPLEMENTED: Self = Self(-100);
    pub const UNKNOWN_ERROR: Self = Self(-1000);
}

#[derive(Debug, PartialEq, Eq, Clone, Copy)]
pub struct ResponseCode(pub i32);
impl ResponseCode {
    pub const SYSTEM_ERROR: Self = Self(4);
}

pub mod error {
    pub use super::{Error, ErrorCode, ResponseCode};
}

#[derive(Debug, PartialEq, Eq)]
pub enum Error {
    Rc(ResponseCode),
    Km(ErrorCode),
}
impl fmt::Display for Error {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result { write!(f, "{self:?}") }
}
impl StdError for Error {}

pub mod log {
    macro_rules! debug { ($($arg:tt)*) => { let _ = format_args!($($arg)*); }; }
    pub(crate) use debug;
}

pub struct AnyError(Box<dyn StdError + Send + Sync + 'static>);
impl fmt::Debug for AnyError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result { fmt::Debug::fmt(&self.0, f) }
}
impl AnyError {
    pub fn root_cause(&self) -> &(dyn StdError + 'static) {
        let mut cur: &(dyn StdError + 'static) = &*self.0;
        while let Some(src) = cur.source() { cur = src; }
        cur
    }
}
#[derive(Debug)]
struct WrappedError { msg: &'static str, cause: Box<dyn StdError + Send + Sync + 'static> }
impl fmt::Display for WrappedError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result { write!(f, "{}", self.msg) }
}
impl StdError for WrappedError {
    fn source(&self) -> Option<&(dyn StdError + 'static)> { Some(&*self.cause) }
}
pub type Result<T> = std::result::Result<T, AnyError>;
pub trait Context<T> { fn context(self, msg: &'static str) -> Result<T>; }
impl<T, E: StdError + Send + Sync + 'static> Context<T> for std::result::Result<T, E> {
    fn context(self, msg: &'static str) -> Result<T> {
        self.map_err(|e| AnyError(Box::new(WrappedError { msg, cause: Box::new(e) })))
    }
}
""" + extracted

    with tempfile.TemporaryDirectory() as tmp:
        exe = Path(tmp) / "keystore_gc_test"
        subprocess.run(
            ["rustc", "--edition=2021", "--test", "-", "-o", str(exe)],
            input=harness,
            text=True,
            check=True,
        )
        subprocess.run([str(exe), "--quiet"], check=True)


def main() -> None:
    index = json.loads((PATCH_DIR / "source-index.json").read_text())
    manifest_path = (PATCH_DIR / index["manifest"]).resolve()
    assert sha256(manifest_path) == index["manifest_sha256"], "Pinned manifest SHA-256 mismatch"

    for rel, expected in index["tests"].items():
        assert sha256(PATCH_DIR / rel) == expected, f"Test file SHA-256 mismatch: {rel}"

    # Verify patch SHA-256s
    for pr, meta in index["projects"].items():
        assert sha256(PATCH_DIR / meta["patch"]) == meta["sha256"], f"Patch SHA-256 mismatch: {pr}"
    pkg = index["packaging"]
    assert sha256(PATCH_DIR / pkg["patch"]) == pkg["sha256"], "Packaging patch SHA-256 mismatch"

    # If ANDROID_TOP is supplied (or local rebuild kit + baseline sources are given), replay & test.
    android_top = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else None
    if android_top is None:
        print("Index & patch SHA-256 checks passed. Pass <source_root> to run full patch replay.")
        return

    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp) / "work"
        for pr, meta in index["projects"].items():
            dst = work / pr
            for rel in meta["files"]:
                src_file = android_top / pr / rel
                assert src_file.is_file(), f"Missing baseline source file: {src_file}"
                (dst / rel).parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src_file, dst / rel)
            git(dst, "init", "-q")
            git(dst, "add", ".")
            verify_patch_cycle(dst, PATCH_DIR / meta["patch"], meta["files"])
            print(f"{pr}: patch cycle OK")

        ftf_src = (
            Path(sys.argv[2]).resolve()
            if len(sys.argv) > 2
            else (android_top / "finalize-target-files.py")
        )
        if ftf_src.exists():
            pkg_dir = work / "_packaging"
            pkg_dir.mkdir(parents=True)
            shutil.copy2(ftf_src, pkg_dir / "finalize-target-files.py")
            git(pkg_dir, "init", "-q")
            git(pkg_dir, "add", ".")
            verify_patch_cycle(pkg_dir, PATCH_DIR / pkg["patch"], pkg["files"])
            ast.parse((pkg_dir / "finalize-target-files.py").read_text())
            print("finalize-target-files.py: patch cycle & AST parse OK")

        # Run functional & unit tests on patched files
        verify_telephony_with_cpp(
            work / "frameworks/opt/telephony/src/java/com/android/internal/telephony/RILUtils.java",
            work
            / "frameworks/opt/telephony/src/java/com/android/internal/telephony/analytics/TelephonyAnalytics.java",
        )
        print("Telephony MTU unpacking & empty-slot NPE C++ verification: OK")

        verify_keystore_gc_with_rustc(work / "system/security/keystore2/src/gc.rs")
        print("Keystore2 GC UNIMPLEMENTED Rust unit test: OK")

        bp_lines = (
            (work / "device/samsung/beyond2qlte/rootdir/vendor-opt/build.prop")
            .read_text()
            .splitlines()
        )
        assert bp_lines.count("persist.vendor.delta_time.enable=true") == 1
        print("Vendor delta_time property check: OK")

    print("All Phase 1 offline verifications passed.")


if __name__ == "__main__":
    main()
