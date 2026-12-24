// Host harness for the patched Scheduler::onTouchHint, with a simulated display.
#include <atomic>
#include <cassert>
#include <chrono>
#include <memory>
#include <mutex>
#include <optional>
#include <string>
#include <thread>

using namespace std::chrono_literals;
#ifdef REAL_TIMER
#include "Scheduler/OneShotTimer.h"
using Timer = android::scheduler::OneShotTimer;
#else
struct Timer {
    std::chrono::milliseconds interval, now{}, end{};
    void setInterval(std::chrono::milliseconds ms) { interval = ms; }
    void reset() { end = now + interval; }
};
#endif

std::string scenario;
namespace base {
std::optional<bool> enabled;
std::string GetProperty(const std::string& key, const std::string&) {
    if (key == "ro.product.vendor.model") return scenario == "model" ? "SM-G975F" : "SM-G9750";
    if (key == "ro.product.vendor.device") return scenario == "device" ? "other" : "beyond2q";
    assert(key == "ro.board.platform");
    return scenario == "chip" ? "other" : "msmnile";
}
bool GetBoolProperty(const std::string& key, bool fallback) {
    assert(key == "debug.beyondq.scroll" && scenario == "target");
    return enabled.value_or(fallback);
}
}
namespace sysprop {
bool enable_frame_rate_override(bool def) { return scenario != "override-off" && def; }
int set_touch_timer_ms(int def) { return scenario == "custom" ? 450 : def; }
}
namespace ui { enum class DisplayConnectionType { Internal, External }; }
namespace hal { enum class PowerMode { ON, OFF, DOZE, DOZE_SUSPEND }; }
struct Selector {
    int resets = 0;
    void resetKernelIdleTimer() { ++resets; }
};
struct Scheduler {
    using RefreshRateSelectorPtr = std::shared_ptr<Selector>;
    struct Display {
        RefreshRateSelectorPtr selectorPtr = std::make_shared<Selector>();
        ui::DisplayConnectionType connectionType = ui::DisplayConnectionType::Internal;
        hal::PowerMode powerMode = hal::PowerMode::ON;
    } display;
    std::mutex mDisplayLock;
    std::optional<Timer> mTouchTimer;
    std::optional<std::reference_wrapper<Display>> current = display;
    auto pacesetterDisplayLocked() { return current; }
    void onTouchHint();
};
#include "hint.inc"

#ifdef REAL_TIMER
// Use the pinned OneShotTimer worker, steady clock and POSIX semaphore.
int main() {
    scenario = "target";
    std::atomic<int> starts{0}, ends{0};
    Scheduler s;
    s.mTouchTimer.emplace("TouchTimer", 200ms, [&] { ++starts; }, [&] { ++ends; });
    s.mTouchTimer->start();
    auto waitFor = [](const std::atomic<int>& counter, int n, auto limit) {
        auto until = std::chrono::steady_clock::now() + limit;
        while (counter < n && std::chrono::steady_clock::now() < until)
            std::this_thread::sleep_for(2ms);
        assert(counter == n);
    };
    waitFor(ends, 1, 500ms);  // stock startup
    s.onTouchHint();
    waitFor(starts, 2, 200ms);
    std::this_thread::sleep_for(300ms);
    assert(ends == 1);
    s.onTouchHint();
    std::this_thread::sleep_for(600ms);  // beyond first deadline
    assert(ends == 1 && starts == 2);
    waitFor(ends, 2, 500ms);
    base::enabled = false;
    s.onTouchHint();
    waitFor(ends, 3, 500ms);
    base::enabled = true;
    s.display.powerMode = hal::PowerMode::DOZE;
    s.onTouchHint();
    waitFor(ends, 4, 500ms);
    // A shorter interval need not interrupt an already sleeping semaphore.
    // Disable mid-burst, wait for the old deadline, then check the next gesture.
    s.display.powerMode = hal::PowerMode::ON;
    s.onTouchHint();
    waitFor(starts, 5, 200ms);
    std::this_thread::sleep_for(100ms);
    base::enabled = false;
    s.onTouchHint();
    assert(s.mTouchTimer->interval() == 200ms);
    waitFor(ends, 5, 1s);
    s.onTouchHint();
    waitFor(ends, 6, 500ms);
    std::this_thread::sleep_for(300ms);
    assert(starts == 6 && ends == 6);
}
#else
int main(int argc, char** argv) {
    assert(argc == 2);
    scenario = argv[1];
    Scheduler s;
    s.onTouchHint();  // no timer
    assert(s.display.selectorPtr->resets == 0);
    auto stock = std::chrono::milliseconds(sysprop::set_touch_timer_ms(200));
    auto& timer = s.mTouchTimer.emplace(stock);
    s.current.reset();
    s.onTouchHint();
    assert(timer.end == 0ms && s.display.selectorPtr->resets == 0);
    s.current = s.display;
    s.onTouchHint();
    assert(s.display.selectorPtr->resets == 1);
    if (scenario != "target") {
        assert(timer.end == stock);
        return 0;
    }
    assert(timer.end == 800ms);
    for (int i = 1; i <= 100; ++i) {
        timer.now = i * 100ms;
        s.onTouchHint();
        assert(timer.end == timer.now + 800ms);
    }
    const auto active = [&](auto gap) { return timer.now + gap < timer.end; };
    assert(active(261ms) && active(281ms) && active(799ms) && !active(800ms));
    timer.now += 1s;
    base::enabled = false;
    s.onTouchHint();
    assert(active(199ms) && !active(200ms) && !active(281ms));
    base::enabled = true;
    for (auto mode : {hal::PowerMode::OFF, hal::PowerMode::DOZE, hal::PowerMode::DOZE_SUSPEND}) {
        s.display.powerMode = mode;
        s.onTouchHint();
        assert(timer.interval == stock);
    }
    s.display.powerMode = hal::PowerMode::ON;
    s.display.connectionType = ui::DisplayConnectionType::External;
    s.onTouchHint();
    assert(timer.interval == stock);
    s.display.connectionType = ui::DisplayConnectionType::Internal;
    s.onTouchHint();
    assert(timer.interval == 800ms && s.display.selectorPtr->resets == 107);
}
#endif
