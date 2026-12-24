# SM-G9750 阶段 5 方案 A · 触控大核增强

只适用于骁龙版 beyond2qlte。依赖[阶段 3](../los24-boost-opt-20261224/)的 Power HAL 和封包脚本，按仓库顺序在[阶段 4](../los24-scroll-opt-20261224/)后叠加。**默认关闭**。已做主机离线测试，未整编或装机。

## 开关与范围

装入新版本后，用普通 ADB 选择一条命令。开关不持久化，重启恢复关闭，属性未设置时回读为空。

```sh
adb shell setprop debug.beyondq.scroll_boost 1  # 开启
adb shell setprop debug.beyondq.scroll_boost 0  # 关闭
```

| 交互状态 | 小核最低请求 | 大核最低请求 | top-app boost | 单次上限 |
| --- | ---: | ---: | ---: | ---: |
| 阶段 3 触控开启，阶段 5 关闭 | 844 MHz | 1171 MHz | 5 | 100 ms |
| 阶段 3 触控开启，阶段 5 开启 | 844 MHz | 1612 MHz | 5 | 100 ms |
| 启动请求，两档相同 | 1209 MHz | 1497 MHz | 10 | 1000 ms |

- 新开关只改变本地 INTERACTION 请求中的大核参数。滑动和点击都可能触发，所有收到系统交互提示的应用共用。阶段 3 的 `debug.beyondq.interaction=0` 会阻止增强。阶段 4 的 `debug.beyondq.scroll` 仅控制帧率保护，两项可独立对照。
- 在接受新触控窗口时读取开关。切换不会新增、重启或延长当前请求，已发出的锁按原时限结束。持续输入仍有 20 ms 间隔。HAL 未进入交互状态、息屏、显示非活动、设备空闲或省电时沿用原有禁止和取消逻辑。未增加线程、轮询、定时器或唤醒锁。
- 1612 MHz 是向高通客户端请求的整数值，实机频表对应 1612800 kHz。实际频率受负载、温控和其他请求影响。未调整超大核、GPU、频率上限、内核或 SELinux。增强可能增加亮屏功耗，待机耗电需装机对照。

## 集成

在仓库根目录执行，仅用于新版本工作区。DEVICE 和 STAGE 必须先应用阶段 3 的两份补丁。沿用阶段 3 的 14 项 vendor 清单，封包新增对开关字符串的检查，拒绝混入旧 HAL。保持免提版重建包和验收基准冻结。

```bash
set -eu
P="$PWD/patches/los24-scroll-boost-20261224"
DEVICE="${ANDROID_TOP:?}/device/samsung/beyond2qlte"
git -C "$DEVICE" apply --check --whitespace=error "$P/device-samsung-beyond2qlte.patch"
git -C "${STAGE:?}" apply --check --whitespace=error "$P/packaging.patch"
git -C "$DEVICE" apply --whitespace=error "$P/device-samsung-beyond2qlte.patch"
git -C "$STAGE" apply --whitespace=error "$P/packaging.patch"
```

## 测试

在本目录运行。只需仓库跟踪文件、Python 3、Git、sha256sum 和支持 C++17 的 Linux 主机编译器。

```sh
sha256sum -c SHA256SUMS
python3 -B tests/check-phase5.py
CXX=clang++ python3 -B tests/check-phase5.py
```

脚本按[索引](source-index.json)校验输入、正向应用、重复拒绝和反向还原。在临时目录复用并扩展阶段 3 测试，编译实际服务入口与 HAL 头文件，模拟 Android API、时钟和高通客户端。测试检查两档请求、启动重叠、连续触控、禁用与取消、超时、缺符号回退和封包拒绝旧产物。tests/host.patch 仅用于测试。

装机后固定阶段 3、4 设置和温度、亮度、网络、内容条件，交替测两档，各至少三轮。比较 X 和其他重载列表的主线程运行时间、帧超时率、P90/P95、实际频率及亮屏耗电。另测息屏取消、低电量模式、夜间深睡和等时拔电 mAh/h。若无稳定收益或出现功耗回退，保持默认关闭。
