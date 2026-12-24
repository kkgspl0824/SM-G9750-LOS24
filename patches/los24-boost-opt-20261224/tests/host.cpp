// SPDX-License-Identifier: Apache-2.0
// Compile the patched service, replacing only the Android libraries and vendor process.
#include <atomic>
#include <cassert>
#include <chrono>
#include <condition_variable>
#include <iostream>
#include <memory>
#include <mutex>
#include <string>
#include <vector>

using namespace std::chrono_literals;
static std::atomic<int64_t> now{10000};
extern "C" int __real_clock_gettime(clockid_t, timespec*);
extern "C" int __wrap_clock_gettime(clockid_t clock, timespec* ts) {
    if (clock != CLOCK_BOOTTIME) return __real_clock_gettime(clock, ts);
    auto ms = now.load();
    *ts = {ms / 1000, ms % 1000 * 1000000};
    return 0;
}

static std::mutex guard;
static std::condition_variable event;
static std::vector<int> requests;
static bool stall, fail;
static int grantDelay;
static bool reuseHandle;
extern "C" int acquire(int handle, int ms, int* args, int count) {
    std::unique_lock lock(guard);
    assert(handle == 0 && count == 6);
    const bool launch = args[5] == 10;
    assert(ms > 0 && ms <= (launch ? 1000 : 100));
    assert(args[0] == 0x40800100 && args[1] == (launch ? 1209 : 844));
    assert(args[2] == 0x40800000 && args[3] == (launch ? 1497 : 1171));
    assert(args[4] == 0x40C70000 && args[5] == (launch ? 10 : 5));
    requests.push_back(ms);
    event.notify_all();
    event.wait(lock, [] { return !stall; });
    now += grantDelay;
    grantDelay = 0;
    return fail ? -1 : (launch && !reuseHandle ? 22 : 11);
}
extern "C" int release(int handle) {
    std::lock_guard lock(guard);
    assert(handle == 11 || handle == 22);
    requests.push_back(-handle);
    event.notify_all();
    return 0;
}
static void expect(std::vector<int> wanted) {
    std::unique_lock lock(guard);
    assert(event.wait_for(lock, 2s, [&] { return requests.size() >= wanted.size(); }));
    assert(requests == wanted);
    requests.clear();
}

#define EX_ILLEGAL_STATE 1
#define STATUS_OK 0
#define LOG(x) std::cerr
#define PLOG(x) std::cerr
#define CHECK(x) assert(x)
namespace android::base {
static bool touch = true, launch = true, writable = true;
static std::string last;
static void SetDefaultTag(const char*) {}
static bool GetBoolProperty(const std::string& key, bool def) {
    assert(def);
    if (key == "debug.beyondq.interaction") return touch;
    assert(key == "debug.beyondq.launch");
    return launch;
}
static bool WriteStringToFile(const std::string& data, const std::string& path) {
    last = path + "=" + data;
    return writable;
}
}
namespace ndk {
struct ScopedAStatus {
    bool success;
    static ScopedAStatus ok() { return {true}; }
    static ScopedAStatus fromExceptionCode(int) { return {false}; }
    bool isOk() const { return success; }
};
struct SharedRefBase {
    template<class T, class... Args> static auto make(Args... args) {
        return std::make_shared<T>(args...);
    }
};
struct SpAIBinder {
    explicit SpAIBinder(void*) {}
    void* get() { return nullptr; }
};
}
namespace aidl::android::hardware::power {
enum class Mode { DOUBLE_TAP_TO_WAKE, LOW_POWER, SUSTAINED_PERFORMANCE, FIXED_PERFORMANCE,
                  VR, LAUNCH, EXPENSIVE_RENDERING, INTERACTIVE, DEVICE_IDLE, DISPLAY_INACTIVE };
enum class Boost { INTERACTION, DISPLAY_UPDATE_IMMINENT, ML_ACC, AUDIO_LAUNCH };
static int toString(Mode m) { return static_cast<int>(m); }
struct IPower {
    using Status = ndk::ScopedAStatus;
    static constexpr auto descriptor = "android.hardware.power.IPower";
    static auto fromBinder(ndk::SpAIBinder) { return std::make_shared<IPower>(); }
    ndk::SpAIBinder asBinder() { return ndk::SpAIBinder(nullptr); }
    virtual ~IPower() = default;
    virtual Status isModeSupported(Mode, bool*) { return {false}; }
    virtual Status isBoostSupported(Boost, bool*) { return {false}; }
    virtual Status setMode(Mode, bool) { return {false}; }
    virtual Status setBoost(Boost, int32_t) { return {false}; }
};
using BnPower = IPower;
}
static void ABinderProcess_setThreadPoolMaxThreadCount(int) {}
static void* AServiceManager_waitForService(const char*) { return nullptr; }
static int AServiceManager_addService(void*, const char*) { return 0; }
static void ABinderProcess_joinThreadPool() {}
#define main service_entry
#include "service.cpp"
#undef main

static void policyTests() {
    BoostPolicy p;
    p.interaction(0, 1);
    p.mode(Mode::LAUNCH, true, 1);
    assert(!p.touch && !p.launch);
    p.mode(Mode::INTERACTIVE, true, 2);
    p.interaction(0, 100);
    p.interaction(INT32_MAX, 219);
    assert(p.touch == 200);
    p.interaction(INT32_MAX, 220);
    assert(p.touch == 320);
    p.interaction(-1, 221);
    assert(!p.touch);
    p.interaction(1, 222);
    assert(p.touch == 223);
    p.mode(Mode::LAUNCH, true, 250);
    p.mode(Mode::LAUNCH, true, 1249);
    assert(p.launch == 1250);
    p.mode(Mode::LAUNCH, true, 1350);
    assert(p.launch == 2350);
    for (auto m : {Mode::LOW_POWER, Mode::DISPLAY_INACTIVE, Mode::DEVICE_IDLE, Mode::INTERACTIVE}) {
        bool block = m != Mode::INTERACTIVE;
        p.mode(m, block, 1500);
        p.interaction(0, 1510);
        p.mode(Mode::LAUNCH, true, 1510);
        assert(!p.touch && !p.launch);
        p.mode(m, !block, 1520);
        assert(!p.touch && !p.launch);
        p.interaction(0, 1530);
        p.mode(Mode::LAUNCH, true, 1530);
        assert(p.touch && p.launch);
    }
}

static void delayedGrants() {
    for (bool launch : {false, true}) {
        const int duration = launch ? 1000 : 100;
        const int handle = launch ? 22 : 11;
        for (int delay : {0, 1, 10, 80, duration - 1, duration, duration + 1}) {
            for (int after : {0, 1, delay}) {
                {
                    Boosts boosts;
                    boosts.mode(Mode::INTERACTIVE, true);
                    grantDelay = delay;
                    if (launch) boosts.mode(Mode::LAUNCH, true);
                    else boosts.interaction(0);
                    if (delay >= duration) {
                        expect({duration, -handle});
                        continue;
                    }
                    expect({duration});
                    // Finish an independent request before advancing the fake clock.
                    if (launch) boosts.interaction(0);
                    else boosts.mode(Mode::LAUNCH, true);
                    expect({launch ? 100 : 1000});
                    if (launch) boosts.interaction(-1);
                    else boosts.mode(Mode::LAUNCH, false);
                    expect({launch ? -11 : -22});
                    now += duration - delay + after;
                    boosts.mode(Mode::INTERACTIVE, false);
                }
                if (after < delay) expect({-handle});
                else expect({});
            }
        }
    }
}

int main(int argc, char**) {
    policyTests();
    assert(service_entry() == EXIT_FAILURE);
    auto backend = std::make_shared<IPower>();
    {
        Boosts boosts;
        assert(boosts.available() == (argc == 1));
        BeyondPower power(backend, "cmd", "panel", boosts.available() ? &boosts : nullptr);
        bool supported = false;
        assert(!power.setMode(Mode::VR, true).isOk());
        assert(!power.setBoost(Boost::AUDIO_LAUNCH, 1).isOk());
        assert(!power.isModeSupported(Mode::VR, &supported).isOk());
        assert(!power.isBoostSupported(Boost::AUDIO_LAUNCH, &supported).isOk());
        assert(power.setMode(Mode::DOUBLE_TAP_TO_WAKE, true).isOk());
        assert(android::base::last == "cmd=aot_enable,1");
        if (!boosts.available()) {
            assert(!power.setBoost(Boost::INTERACTION, 1).isOk());
            assert(!power.setMode(Mode::LAUNCH, true).isOk());
            assert(!power.isModeSupported(Mode::LOW_POWER, &supported).isOk());
            return 0;
        }
        auto mode = [&](Mode m, bool on) { assert(power.setMode(m, on).isOk()); };
        auto touch = [&](int ms) { assert(power.setBoost(Boost::INTERACTION, ms).isOk()); };
        for (auto m : {Mode::LAUNCH, Mode::LOW_POWER, Mode::DEVICE_IDLE, Mode::DISPLAY_INACTIVE}) {
            supported = false;
            assert(power.isModeSupported(m, &supported).isOk() && supported);
        }
        supported = false;
        assert(power.isBoostSupported(Boost::INTERACTION, &supported).isOk() && supported);
        android::base::writable = false;
        assert(!power.setMode(Mode::INTERACTIVE, true).isOk());
        touch(7);
        android::base::writable = true;
        mode(Mode::INTERACTIVE, true);
        assert(android::base::last == "panel=1");
        touch(0);
        expect({100});
        for (int i = 0; i < 1000; ++i) touch(1000);
        mode(Mode::LAUNCH, true);
        expect({1000});
        touch(-1);
        expect({-11});
        mode(Mode::LAUNCH, false);
        expect({-22});
        android::base::touch = false;
        touch(15);
        mode(Mode::LAUNCH, true);
        expect({1000});
        android::base::launch = false;
        android::base::touch = true;
        touch(60);
        expect({-22, 60});
        mode(Mode::LOW_POWER, true);
        expect({-11});
        touch(60);
        mode(Mode::LOW_POWER, false);
        android::base::launch = true;
        {
            std::lock_guard lock(guard);
            stall = true;
        }
        mode(Mode::LAUNCH, true);
        expect({1000});
        // A slow vendor call must not block the binder or replay a stale touch.
        touch(30);
        now += 1100;  // the late launch grant must be released, even past its deadline
        mode(Mode::INTERACTIVE, false);
        assert(android::base::last == "panel=0");
        {
            std::lock_guard lock(guard);
            stall = false;
            event.notify_all();
        }
        expect({-22});
        mode(Mode::INTERACTIVE, true);
        {
            std::lock_guard lock(guard);
            stall = true;
        }
        mode(Mode::LAUNCH, true);
        expect({1000});
        touch(50);
        now += 70;
        {
            std::lock_guard lock(guard);
            stall = false;
            event.notify_all();
        }
        mode(Mode::LAUNCH, false);
        expect({-22});
        {
            std::lock_guard lock(guard);
            fail = true;
        }
        touch(20);
        expect({20});
        now += 40;
        touch(20);
        expect({20});
        {
            std::lock_guard lock(guard);
            fail = false;
        }
        now += 40;
        touch(90);
        expect({90});
        // A separate launch serves as a worker barrier before advancing the fake clock.
        mode(Mode::LAUNCH, true);
        expect({1000});
        now += 120;
        mode(Mode::LAUNCH, false);
        expect({-22});
        touch(80);
        expect({80});  // expired handle was not reused or released
    }
    expect({-11});  // orderly shutdown
    delayedGrants();
    // The next grant reuses the touch ID. Only its newest owner may release it.
    reuseHandle = true;
    {
        Boosts boosts;
        boosts.mode(Mode::INTERACTIVE, true);
        boosts.interaction(0);
        expect({100});
        boosts.mode(Mode::LAUNCH, true);
        expect({1000});
    }
    expect({-11});
    reuseHandle = false;
}
