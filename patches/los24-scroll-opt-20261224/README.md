# SM-G9750 第四阶段滑动帧率保护

基于 12 月 22 日免提版及[阶段 3](../los24-boost-opt-20261224/)，只修改 frameworks/native 的 SurfaceFlinger 调度器。可独立省略。已通过主机离线验证，尚未整编或装机。

## 目标与边界

X 的一次采样中，末次输入后约 261 ms 播放器请求 30 FPS，约 281 ms 系统渲染节奏从 60 降到 30 FPS，面板仍为 60 Hz。原触控窗口是 200 ms。选择 800 ms 作为首轮对照值，给松手后的惯性滚动留出时间。输入事件和 SurfaceFlinger 收到的交互提示未必同时发生，收益待实测。这次样本中 78 帧应用超时有 77 帧发生在切换前，应用主线程的预取和布局耗时仍需单独看待。

- 仅在 SM-G9750、beyond2q、msmnile 同时匹配，帧率覆盖已启用，原触控窗口为 200 ms，且主导显示器是开机亮屏的内屏时延长窗口。启动时保持原值。没有计时器时不创建。其他机型、非标准时长、外屏主导、OFF、DOZE 和 DOZE_SUSPEND 均不申请延长。
- 所有应用共用系统交互提示，包括点击。每次符合条件的提示都刷新窗口，最后一次之后约 800 ms 交回原有内容策略。仍由系统选择允许的帧率，保留应用显式限制和系统上限。不能保证一直维持 60 FPS，长于窗口且没有新提示的惯性滚动仍可能降帧。
- 复用 OneShotTimer 和 CLOCK_MONOTONIC，沿用原有内核空闲计时器的重置。没有新增唤醒锁、常驻线程、轮询、CPU/GPU 提频、HAL 或 SELinux 改动。切到息屏时不主动唤醒计时器，已有窗口可自然到期，挂起期间单调时钟暂停。亮屏时视频回落可能稍晚，实际待机耗电需用新版本对照。

## 独立开关

装入新版本后，用普通 ADB 选择一条命令。默认开启，重启恢复默认。阶段 3 的三个开关保持独立。

```sh
adb shell setprop debug.beyondq.scroll 0   # 原有 200 ms
adb shell setprop debug.beyondq.scroll 1   # 亮屏 800 ms
```

下一次交互提示读取开关。中途缩短时，已经等待的计时器可等到原截止点才回调。对照时先停手 1 秒，再操作内屏。用 `adb shell dumpsys SurfaceFlinger | grep touchTimer` 查看上次设置的间隔。这个值不会在超时后自动变回 200 ms，不能用它判断保护正在生效。

## 离线验证与集成

在仓库根目录执行。需要 Python 3、Git 和支持 C++20 的 Linux 主机编译器。第一组使用最小源码片段和模拟时钟。第二组可选，使用固定版本的未打补丁源码，在临时目录重放完整文件并运行原版计时器线程，需要 glibc 的 sem_clockwait。两组均不会修改 Android 源码树。

```bash
set -eu
P="$PWD/patches/los24-scroll-opt-20261224"
(cd "$P" && sha256sum -c SHA256SUMS)
python3 -B "$P/tests/check-phase4.py"
NATIVE="${ANDROID_TOP:?}/frameworks/native"
python3 -B "$P/tests/check-phase4.py" "$NATIVE"
```

[源码索引](source-index.json)固定清单、项目提交、输入输出和测试哈希。脚本检查正向应用、拒绝重复、反向还原，再提取实际修改的 onTouchHint 做主机测试。主机模拟属性和显示器，未运行完整 SurfaceFlinger 或 Android 帧率选择集成测试。

仅在后续**新版本工作区**中，完成前三阶段后应用[补丁](frameworks-native.patch)。原免提版重建包、载荷基准和现有成品保持冻结。

```bash
git -C "$NATIVE" apply --check --whitespace=error "$P/frameworks-native.patch"
git -C "$NATIVE" apply --whitespace=error "$P/frameworks-native.patch"
```

## 装机验收

1. 固定阶段 3、温度、亮度、省电设置和内容条件，分别用 0 和 1 交替测 X 视频信息流、另一款含视频列表和纯文字列表，每组至少三轮。分别记录连续滑动、松手惯性和静止播放。
2. 对齐 Perfetto 中的交互提示、TouchState、视频投票、setRenderRate 和 FrameTimeline。先确认保护期间 60→30 的切换次数，再比较应用超时、合成超时、P90/P95 和静止后恢复低帧率的时间。单独回归游戏限帧、来电息屏、AOD 和唤醒。
3. 在相同网络、VPN、信号和电量区间交替做等长拔电息屏对照，比较 mAh/h、深度休眠、唤醒次数与唤醒锁。若无帧率收益或出现可重复的功耗回退，先关闭本开关复核。
