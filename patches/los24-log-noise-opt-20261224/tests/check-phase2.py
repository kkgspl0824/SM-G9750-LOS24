#!/usr/bin/env python3
"""Offline verification of Phase 2 log-noise patches (los24-log-noise-opt-20261224).

Verifies:
1. Forward/duplicate/reverse git apply and SHA-256 contract in source-index.json.
2. Extracted 4.14 kernel functions (pet_watchdog, max77705_muic_print_reg_log,
   qbt2000_work_func_debug) compiled in strict gnu89 kernel mode (-Wall -Wextra -Werror
   -Wdeclaration-after-statement) for both normal and error-counter paths.
3. Patched libdmabufinfo (dmabuf_bpf_stats.cpp + dmabuf_sysfs_stats.cpp) compiled with
   g++ (-std=c++20 -Wall -Wextra -Werror), verifying one-shot INFO on ENOENT, preserved
   ERROR on EACCES / custom paths, and accurate sysfs buffer parsing.
"""
from pathlib import Path
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile

if not __debug__:
    raise RuntimeError("Run without python -O so assertions execute")

PATCH_DIR = Path(__file__).resolve().parents[1]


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

    dup = subprocess.run(
        ["git", "apply", "--check", str(patch_path)],
        cwd=cwd,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    assert dup.returncode != 0, f"Duplicate apply unexpectedly succeeded for {patch_path.name}"

    git(cwd, "apply", "--reverse", "--check", str(patch_path))
    git(cwd, "apply", "--reverse", str(patch_path))
    for rel, hashes in files_spec.items():
        f = cwd / rel
        actual = sha256(f) if f.exists() else None
        assert actual == hashes["before"], f"{rel}: reverse mismatch {actual} != {hashes['before']}"

    git(cwd, "apply", "--whitespace=error", str(patch_path))


def extract_c_function(src: str, signature_prefix: str) -> str:
    start = src.index(signature_prefix)
    brace_open = src.index("{", start)
    depth = 0
    for idx in range(brace_open, len(src)):
        ch = src[idx]
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return src[start : idx + 1]
    raise AssertionError(f"Unclosed function: {signature_prefix}")


def verify_kernel_drivers_with_gcc(
    watchdog_c: Path, muic_c: Path, qbt_c: Path, avoid_noise: bool = False
) -> None:
    pet_fn = extract_c_function(
        watchdog_c.read_text(), "static void pet_watchdog(struct msm_watchdog_data *wdog_dd)"
    )
    muic_fn = extract_c_function(
        muic_c.read_text(), "static void max77705_muic_print_reg_log(struct work_struct *work)"
    )
    qbt_fn = extract_c_function(
        qbt_c.read_text(), "static void qbt2000_work_func_debug(struct work_struct *work)"
    )

    define_noise = "#define QBT2000_AVOID_NOISE 1" if avoid_noise else ""
    c_code = f"""
#include <assert.h>
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>

#define CONFIG_SEC_DEBUG 1
{define_noise}

typedef uint8_t u8;
struct work_struct {{ int dummy; }};
struct delayed_work {{ struct work_struct work; }};
struct i2c_client {{ int dummy; }};

#define container_of(ptr, type, member) \\
    ((type *)((char *)(ptr) - offsetof(type, member)))

static int g_err_cnt = 0;
static int g_info_cnt = 0;
static int g_dbg_cnt = 0;

static void record_log(int *counter, const char *fmt, ...) {{
    (void)fmt;
    (*counter)++;
}}

#define pr_err(fmt, ...) record_log(&g_err_cnt, fmt, ##__VA_ARGS__)
#define pr_info(fmt, ...) record_log(&g_info_cnt, fmt, ##__VA_ARGS__)
#define pr_debug(fmt, ...) record_log(&g_dbg_cnt, fmt, ##__VA_ARGS__)

/* watchdog_v2 stubs */
#define WDT_HZ 32765
#define WDT0_STS 0
#define WDT0_RST 4
#define WDT0_BARK_TIME 8
#define WDT0_BITE_TIME 12
struct msm_watchdog_data {{
    char *base;
    unsigned int bark_time;
    int min_slack_ticks;
    unsigned long long last_pet;
    unsigned long long min_slack_ns;
}};
static uint32_t __raw_readl(const void *addr) {{ return *(const uint32_t *)addr; }}
static void __raw_writel(uint32_t v, void *addr) {{ *(uint32_t *)addr = v; }}
static unsigned long long sched_clock(void) {{ return 1000000ULL; }}
static unsigned long long g_saved_pet = 0;
static void sec_debug_save_last_pet(unsigned long long t) {{ g_saved_pet = t; }}

{pet_fn}

/* max77705-muic stubs */
#define MUIC_DEV_NAME "muic-max77705"
#define MAX77705_USBC_REG_USBC_STATUS1 0
#define MAX77705_USBC_REG_USBC_STATUS2 1
#define MAX77705_USBC_REG_BC_STATUS 2
#define MAX77705_USBC_REG_UIC_INT_M 3
#define MAX77705_USBC_REG_CC_STATUS0 4
#define MAX77705_USBC_REG_CC_STATUS1 5
#define MAX77705_USBC_REG_PD_STATUS0 6
#define MAX77705_USBC_REG_PD_STATUS1 7

enum max77705_muic_irq_info {{
    MAX77705_MUIC_IRQ_UIADC,
    MAX77705_MUIC_IRQ_CHGTYP,
    MAX77705_MUIC_IRQ_SPR,
    MAX77705_MUIC_IRQ_DCDTMO,
    MAX77705_MUIC_IRQ_VBADC,
    MAX77705_MUIC_IRQ_VBUSDET,
    MAX77705_MUIC_IRQ_UNKNOWN,
    MAX77705_MUIC_IRQ_SIZE
}};
struct max77705_usbc_platform_data {{ int watchdog_count; int por_count; }};
struct max77705_muic_data {{
    struct i2c_client *i2c;
    struct max77705_usbc_platform_data *usbc_pdata;
    int attached_dev;
    int irq_fail_count[MAX77705_MUIC_IRQ_SIZE];
    struct delayed_work debug_work;
}};
static int max77705_muic_read_reg(struct i2c_client *i2c, u8 reg, u8 *val) {{
    (void)i2c;
    *val = reg;
    return 0;
}}
static unsigned long msecs_to_jiffies(unsigned int m) {{ return m; }}
static int g_scheduled = 0;
static void schedule_delayed_work(struct delayed_work *dwork, unsigned long delay) {{
    (void)dwork;
    (void)delay;
    g_scheduled++;
}}

{muic_fn}

/* qbt2000 stubs */
static const char *sensor_status[12] = {{
    "ooo", "unknown", "failed", "viper", "raptor", "egis",
    "viper_wog", "namsan", "goodix", "qbt2000", "et7xx", "goodixopt"
}};
struct qbt2000_drvdata {{
    bool enabled_ldo;
    bool enabled_ipc;
    bool enabled_wuhb;
    bool tz_mode;
    int sensortype;
    int cbge_count;
    int ignored_cbge_count;
    int wuhb_count;
    int i2c_error_set;
    int i2c_error_get;
    int i2c_charging;
    int noise_onoff_flag;
}};
static struct qbt2000_drvdata g_qbt = {{1, 1, 1, 1, 7, 1, 0, 21, 0, 0, 0, 0}};
static struct qbt2000_drvdata *g_data = &g_qbt;

{qbt_fn}

int main(void) {{
    uint32_t regs[4] = {{0x4a << 1, 0, 0x57fdf, 0x6ffd6}};
    struct msm_watchdog_data wdog = {{(char *)regs, 11000, 0x7fffffff, 0, 0xffffffffffffffffULL}};
    struct max77705_usbc_platform_data usbc = {{0, 0}};
    struct max77705_muic_data muic;
    struct work_struct dummy_work = {{0}};

    /* 1. Normal watchdog pet: 0 pr_err, 1 pr_debug, state saved */
    pet_watchdog(&wdog);
    assert(g_err_cnt == 0 && g_info_cnt == 0 && g_dbg_cnt == 1);
    assert(g_saved_pet == 1000000ULL && regs[1] == 1);

    /* 2. Normal MUIC reg log with zero IRQ read failures: 0 pr_info, 3 pr_debug */
    memset(&muic, 0, sizeof(muic));
    muic.usbc_pdata = &usbc;
    g_dbg_cnt = 0;
    max77705_muic_print_reg_log(&muic.debug_work.work);
    assert(g_err_cnt == 0 && g_info_cnt == 0 && g_dbg_cnt == 3 && g_scheduled == 1);

    /* 3. MUIC reg log with non-zero IRQ failure: preserves 1 pr_info alert + 2 pr_debug */
    muic.irq_fail_count[MAX77705_MUIC_IRQ_VBUSDET] = 2;
    g_dbg_cnt = 0;
    max77705_muic_print_reg_log(&muic.debug_work.work);
    assert(g_err_cnt == 0 && g_info_cnt == 1 && g_dbg_cnt == 2 && g_scheduled == 2);

    /* 4. QBT2000 10s debug timer: 0 pr_info when healthy */
    g_info_cnt = 0;
    g_dbg_cnt = 0;
    qbt2000_work_func_debug(&dummy_work);
    assert(g_err_cnt == 0 && g_info_cnt == 0 && g_dbg_cnt == 1);
#ifdef QBT2000_AVOID_NOISE
    g_qbt.i2c_error_get = 1;
    g_dbg_cnt = 0;
    qbt2000_work_func_debug(&dummy_work);
    assert(g_info_cnt == 1 && g_dbg_cnt == 0);
#endif
    return 0;
}}
"""
    with tempfile.TemporaryDirectory() as tmp:
        exe = Path(tmp) / "kernel_log_test"
        subprocess.run(
            [
                "gcc",
                "-std=gnu89",
                "-O2",
                "-Wall",
                "-Wextra",
                "-Werror",
                "-Wdeclaration-after-statement",
                "-Wno-unused-parameter",
                "-x",
                "c",
                "-",
                "-o",
                str(exe),
            ],
            input=c_code,
            text=True,
            check=True,
        )
        subprocess.run([str(exe)], check=True)


def verify_libdmabufinfo_with_gpp(libmeminfo_dir: Path) -> None:
    dmabuf_dir = libmeminfo_dir / "libdmabufinfo"
    with tempfile.TemporaryDirectory() as tmp:
        t = Path(tmp)
        ab = t / "android-base"
        ab.mkdir()

        # Minimal android-base headers capturing LOG/PLOG counts for unit verification
        (ab / "logging.h").write_text(
            """#pragma once
#include <cerrno>
#include <cstring>
#include <sstream>
#include <string>
#include <vector>

enum LogSev { INFO = 0, WARNING = 1, ERROR = 2 };
struct CapturedLog { LogSev sev; std::string msg; };
inline std::vector<CapturedLog>& GetCapturedLogs() {
    static std::vector<CapturedLog> logs;
    return logs;
}
class LogStream {
  public:
    LogStream(LogSev sev, bool plog) : sev_(sev), plog_(plog), err_(errno) {}
    ~LogStream() {
        if (plog_) ss_ << ": " << strerror(err_);
        GetCapturedLogs().push_back({sev_, ss_.str()});
    }
    std::ostream& stream() { return ss_; }
  private:
    LogSev sev_;
    bool plog_;
    int err_;
    std::ostringstream ss_;
};
#define LOG(sev) LogStream(sev, false).stream()
#define PLOG(sev) LogStream(sev, true).stream()
"""
        )
        (ab / "file.h").write_text(
            """#pragma once
#include <fstream>
#include <sstream>
#include <string>
namespace android::base {
inline bool ReadFileToString(const std::string& path, std::string* out) {
    std::ifstream in(path);
    if (!in) return false;
    std::ostringstream ss;
    ss << in.rdbuf();
    *out = ss.str();
    return true;
}
}
"""
        )
        (ab / "parseint.h").write_text(
            """#pragma once
#include <charconv>
#include <cstdint>
#include <string>
namespace android::base {
template <typename T>
inline bool ParseUint(const std::string& s, T* out) {
    if (s.empty()) return false;
    T v = 0;
    auto [p, ec] = std::from_chars(s.data(), s.data() + s.size(), v);
    if (ec != std::errc() || p != s.data() + s.size()) return false;
    *out = v;
    return true;
}
}
"""
        )
        (ab / "stringprintf.h").write_text(
            """#pragma once
#include <cstdarg>
#include <cstdio>
#include <string>
namespace android::base {
inline std::string StringPrintf(const char* fmt, ...) {
    char buf[1024];
    va_list ap;
    va_start(ap, fmt);
    vsnprintf(buf, sizeof(buf), fmt, ap);
    va_end(ap);
    return std::string(buf);
}
}
"""
        )
        (ab / "strings.h").write_text(
            """#pragma once
#include <string>
namespace android::base {
inline std::string Trim(const std::string& s) {
    const auto a = s.find_first_not_of(" \\t\\r\\n");
    if (a == std::string::npos) return "";
    const auto b = s.find_last_not_of(" \\t\\r\\n");
    return s.substr(a, b - a + 1);
}
}
"""
        )

        #Minimal dmabufinfo.h stub for deprecated wrappers in dmabuf_sysfs_stats.cpp
        inc_dmabuf = t / "include_shim/dmabufinfo"
        inc_dmabuf.mkdir(parents=True)
        shutil.copy2(
            dmabuf_dir / "include/dmabufinfo/dmabuf_per_buffer_stats.h",
            inc_dmabuf / "dmabuf_per_buffer_stats.h",
        )

        test_main = t / "test_main.cpp"
        test_main.write_text(
            """#include <cassert>
#include <filesystem>
#include <fstream>
#include <sys/stat.h>
#include <unistd.h>

#include <android-base/logging.h>
#include "dmabuf_bpf_stats.h"
#include "dmabuf_sysfs_stats.h"
#include <dmabufinfo/dmabuf_per_buffer_stats.h>

using namespace android::dmabufinfo;
namespace fs = std::filesystem;

static size_t count_sev(LogSev s) {
    size_t n = 0;
    for (const auto& e : GetCapturedLogs()) if (e.sev == s) ++n;
    return n;
}

int main() {
    DmabufPerBufferStats stats;

    // 1. 10 consecutive calls to GetDmabufPerBufferStats() when kernel lacks BPF & sysfs nodes:
    //    If host /sys/fs/bpf and /sys/kernel return ENOENT, verify 0 ERRORs and one-shot INFOs.
    GetCapturedLogs().clear();
    for (int i = 0; i < 10; ++i) {
        bool ok = GetDmabufPerBufferStats(stats);
        if (!ok) {
            // Expected on hosts without Android dmabuf BPF/sysfs stats
        }
    }
    if (access("/sys/kernel/dmabuf/buffers", F_OK) != 0 && errno == ENOENT &&
        access("/sys/fs/bpf/dmabuf/prog_dmabufIter_iter_dmabuf", F_OK) != 0 && errno == ENOENT) {
        assert(count_sev(ERROR) == 0);
        assert(count_sev(INFO) == 2);
    }

    // 2. Custom non-default missing path must STILL emit ERROR on every failure.
    GetCapturedLogs().clear();
    assert(!GetDmabufSysfsStats(stats, "/tmp/nonexistent_dmabuf_custom_path_1"));
    assert(!GetDmabufSysfsStats(stats, "/tmp/nonexistent_dmabuf_custom_path_1"));
    assert(count_sev(ERROR) == 2);

    // 3. EACCES permission error (if non-root) must STILL emit ERROR on every failure.
    if (geteuid() != 0) {
        fs::path denied_parent = fs::temp_directory_path() / "dmabuf_denied_test_dir";
        fs::remove_all(denied_parent);
        fs::create_directories(denied_parent);
        chmod(denied_parent.c_str(), 0000);
        GetCapturedLogs().clear();
        assert(!GetDmabufSysfsStats(stats, (denied_parent / "buffers").string()));
        assert(count_sev(ERROR) == 1);
        chmod(denied_parent.c_str(), 0700);
        fs::remove_all(denied_parent);
    }

    // 4. Valid sysfs buffer tree parses 10 buffers accurately with 0 errors.
    fs::path valid_dir = fs::temp_directory_path() / "dmabuf_valid_buffers_test";
    fs::remove_all(valid_dir);
    for (unsigned int ino = 74831; ino < 74841; ++ino) {
        fs::path b = valid_dir / std::to_string(ino);
        fs::create_directories(b);
        std::ofstream(b / "size") << "4096\\n";
        std::ofstream(b / "exporter_name") << "system\\n";
    }
    GetCapturedLogs().clear();
    assert(GetDmabufSysfsStats(stats, valid_dir.string()));
    assert(count_sev(ERROR) == 0);
    assert(stats.buffer_stats().size() == 10);
    assert(stats.total_size() == 40960);
    assert(stats.total_count() == 10);
    fs::remove_all(valid_dir);
    return 0;
}
"""
        )

        exe = t / "dmabuf_test"
        subprocess.run(
            [
                "g++",
                "-std=c++20",
                "-O2",
                "-Wall",
                "-Wextra",
                "-Werror",
                "-Wno-deprecated-declarations",
                f"-I{t}",
                f"-I{t / 'include_shim'}",
                f"-I{dmabuf_dir}",
                str(dmabuf_dir / "dmabuf_bpf_stats.cpp"),
                str(dmabuf_dir / "dmabuf_sysfs_stats.cpp"),
                str(dmabuf_dir / "dmabuf_per_buffer_stats.cpp"),
                str(test_main),
                "-o",
                str(exe),
            ],
            check=True,
        )
        subprocess.run([str(exe)], check=True)


def main() -> None:
    index = json.loads((PATCH_DIR / "source-index.json").read_text())
    manifest_path = (PATCH_DIR / index["manifest"]).resolve()
    assert sha256(manifest_path) == index["manifest_sha256"], "Pinned manifest SHA-256 mismatch"

    for rel, expected in index["tests"].items():
        assert sha256(PATCH_DIR / rel) == expected, f"Test file SHA-256 mismatch: {rel}"

    for pr, meta in index["projects"].items():
        assert sha256(PATCH_DIR / meta["patch"]) == meta["sha256"], f"Patch SHA-256 mismatch: {pr}"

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
            # Copy sibling libdmabufinfo headers needed for native C++ compilation
            if pr == "system/memory/libmeminfo":
                for extra in [
                    "libdmabufinfo/dmabuf_bpf_stats.h",
                    "libdmabufinfo/dmabuf_sysfs_stats.h",
                    "libdmabufinfo/dmabuf_per_buffer_stats.cpp",
                    "libdmabufinfo/include/dmabufinfo/dmabuf_per_buffer_stats.h",
                ]:
                    src_extra = android_top / pr / extra
                    if src_extra.is_file():
                        (dst / extra).parent.mkdir(parents=True, exist_ok=True)
                        shutil.copy2(src_extra, dst / extra)
            git(dst, "init", "-q")
            git(dst, "add", ".")
            verify_patch_cycle(dst, PATCH_DIR / meta["patch"], meta["files"])
            print(f"{pr}: patch cycle OK")

        kdir = work / "kernel/samsung/sm8150-common"
        for avoid_noise in (False, True):
            verify_kernel_drivers_with_gcc(
                kdir / "drivers/soc/qcom/watchdog_v2.c",
                kdir / "drivers/muic/max77705-muic.c",
                kdir / "drivers/fingerprint/qbt2000_common.c",
                avoid_noise=avoid_noise,
            )
        print("4.14 kernel driver log-level gnu89 compilation & tests: OK")

        if (work / "system/memory/libmeminfo/libdmabufinfo/dmabuf_bpf_stats.h").is_file():
            verify_libdmabufinfo_with_gpp(work / "system/memory/libmeminfo")
            print("libdmabufinfo C++20 compilation & ENOENT/EACCES/sysfs tests: OK")

    print("All Phase 2 offline verifications passed.")


if __name__ == "__main__":
    main()
