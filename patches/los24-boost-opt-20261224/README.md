# SM-G9750 第三阶段触控与启动提频

适用于骁龙版 beyond2qlte，基于 [12 月 22 日免提版](../los24-speaker-20261222/)叠加[阶段 1](../los24-runtime-opt-20261223/)和[阶段 2](../los24-log-noise-opt-20261224/)。本目录是开发补丁，已在 Linux 主机离线验证。尚未整编、封包或装机。

## 开关与参数

三个开关独立，默认开启。装入新版本后可用普通 ADB 分别设为 0 或 1，重启恢复默认。以下命令分别关闭各项，按需单独执行。

```sh
adb shell setprop debug.beyondq.prefer_idle 0
adb shell setprop debug.beyondq.interaction 0
adb shell setprop debug.beyondq.launch 0
```

- 空闲核优先由本机 Power HAL 的 init rc 在 boot 阶段设置，修改属性时写入固定值。用 `adb shell cat /dev/stune/top-app/schedtune.prefer_idle` 回读。作用于整个 top-app 组，不强制使用大核。
- 触控和启动开关在 HAL 收到下一次相关请求或模式变化时读取。没有新事件时，已发出的请求按原时限结束。做对照前等上一轮结束。未设属性时 `getprop` 显示空值。HAL 能力查询保持稳定，避免框架缓存造成开关失效。
- 三项全关用于对照新增策略。原三星后端、系统调度和其他客户端仍可独立工作。

| 请求 | 小核最低 MHz | 大核最低 MHz | top-app boost | 时间上限 |
| --- | ---: | ---: | ---: | --- |
| INTERACTION | 844 | 1171 | 5 | 100 ms，0 用默认值，正值取较小值，负值取消 |
| LAUNCH | 1209 | 1497 | 10 | 1000 ms，收到 false 提前结束 |

数值是给高通服务的请求，实际档位取决于频表、其他请求和温控。重复触控不延长原窗口，到期后留 20 ms 间隔。重复启动通知不续期，未收到结束通知时到期再等 100 ms 才可重触发。两种请求各用独立句柄。息屏、显示非活动、设备空闲或省电模式会取消两项并禁止新请求，退出时不补发。HAL 启动或重启后，首次成功设置 INTERACTIVE=true 才允许加速。

## 延迟授锁与取消

策略期限仍以触控或启动事件为起点。QTI 返回正句柄后，另记「返回时刻加本次请求时长」作为可能仍持锁的上限。息屏、取消、替换请求或服务退出时，在上限内主动释放。返回时已过策略期限则立即释放。两类请求拿到同一编号时只由新请求负责释放。没有新增定时唤醒、轮询或常驻保底频率。没有取消事件时仍依赖厂商定时器，实际回收时刻和释放失败后的行为需要实机验证。

## 实现与集成

[设备补丁](device-samsung-beyond2qlte.patch)沿用开源 Power HAL、触摸屏控制和三星 legacy0 后端。按本机 vendor 的 perf@2.2 接口动态加载 libqti-perfd-client.so。msmnile 第一个物理簇为 little，高通逻辑簇 1/0 对应小核/大核。请求 0x40800100 和 0x40800000 设置最低频率，0x40C70000 对应 sched 组 0x1C 的 top-app boost。

工作线程合并请求，不在 Binder 调用里等待高通服务。用 CLOCK_BOOTTIME 丢弃过期请求，禁止发出零时长锁，迟到的句柄立即请求释放。超时由高通服务负责，避免 HAL 异常退出遗留永久锁。客户端缺失或符号不完整时保留原转发，申请失败时记录告警，后续窗口重试。原有 powerhint.json 不启用。不改超大核、最高频、GPU、总线、温控、内核或 SELinux 策略。

[封包补丁](packaging.patch)同时修改 vendor-files.txt 和 finalize-target-files.py。新 HAL 与 rc 必须由 Soong 生成并替换 vendor 种子里的旧文件。封包检查二进制和开关，沿用原镜像回读、权限、标签、AVB 和文件系统检查。

在**新版本**工作区中，先按前两阶段说明准备源码和封包脚本副本。STAGE 中应有已打阶段 1 补丁的 finalize-target-files.py 和原 12 项 vendor-files.txt。在仓库根目录执行以下命令，先检查两处再应用。

```bash
set -eu
P="$PWD/patches/los24-boost-opt-20261224"
DEVICE="${ANDROID_TOP:?}/device/samsung/beyond2qlte"
git -C "$DEVICE" apply --check --whitespace=error "$P/device-samsung-beyond2qlte.patch"
git -C "${STAGE:?}" apply --check --whitespace=error "$P/packaging.patch"
git -C "$DEVICE" apply --whitespace=error "$P/device-samsung-beyond2qlte.patch"
git -C "$STAGE" apply --whitespace=error "$P/packaging.patch"
```

在构建目标列表生成前使用更新的 14 项清单，编译和封包使用同一副本。新版本应设置新的构建时间、编号和源码清单，单独审核与现版的载荷差异。保留原版本冻结包及其验收基准。直接运行原包入口只会重建旧版。

## 离线测试与实机验收

在本目录运行，无需私有包、手机、联网或 Android 整编环境。

```sh
sha256sum -c SHA256SUMS
python3 -B tests/check-phase3.py
CXX=clang++ python3 -B tests/check-phase3.py
```

脚本从仓库已跟踪文件恢复相关基线，按[索引](source-index.json)检查固定版本和哈希，验证正向应用、重复拒绝和反向还原。主机编译实际服务入口及 HAL 头文件，替代 Android 头文件、Binder、属性、时钟和高通服务。覆盖重叠、取消、时间边界、迟到、失败恢复、缺符号回退、原有双击唤醒及封包拒绝旧产物。测试不证明 Soong 能链接或真机已执行提频。

整编后检查目标文件及镜像内 HAL、rc、签名和 VINTF。装机另行授权后再检查以下各项。

1. 保持 Enforcing，核查 HAL 启动、动态库加载、权限拒绝、三个开关与双击唤醒。回读 top-app、三簇频率和温控。确认息屏、省电、进程重启和连续滑动后请求按时退出。
2. 固定亮度、刷新率、温度和内容，对照全关、各项单开、全开。分别重复冷启动、滑动和下拉通知栏，记录启动时间、FrameTimeline、调度唤醒延迟、频率及 P90/P95。区分 CPU、GPU 和合成耗时。
3. 在同等网络和后台条件下复测亮屏能耗和夜间待机。若实际频簇、恢复行为、温升或功耗异常，先关闭对应项并重新核查。
