# 三星 Galaxy S10+ SM-G9750 · LineageOS 24.0

本仓库维护骁龙版 **SM-G9750（`beyond2qlte`）** 的 LineageOS 移植补丁、固定源码清单和测试。仅适用于该机型，请勿用于 SM-G975F 等 Exynos 机型。

## 当前版本

**2026-12-24 五阶段版已整编、封包并在 SM-G9750 上安装验证。** 构建使用提交 `c8a9fc2`。后续的 [MIFARE Classic 识别修复](patches/los24-mifare-20261225/)已通过六阶段离线重放，尚未整编，下面的 OTA 不包含该修复。

| 项目 | 2026-12-24 五阶段版 |
| --- | --- |
| 系统 | LineageOS 24.0 UNOFFICIAL · Android 17（SDK 37） |
| 内核 | `4.14.190-kk-build`，包含 BPF 回移植 |
| 构建目标 | `lineage_beyond2qlte` / `trunk_staging` / `userdebug` |
| 构建时间戳 | `1798088400` |
| OTA 文件 | `lineage-24.0-20261224-UNOFFICIAL-beyond2qlte.zip` |
| OTA SHA-256 | `dae22e7bbe5c331f3707829cca7d015cf3b02fdc61b123d0a666bd684f9ace1b` |
| 配套 target-files.zip SHA-256 | `72e590ca02f6e99853abe99341a21cded2008cada9a8fc3ce622dbdd694b391c` |

[五阶段构建入口与候选包审核](rebuild/SM-G9750-LOS24-phase5-20261224/README.md)使用 12 月 22 日免提版作为冻结基线。已逐项审查 252 项载荷变化，system 与 vendor 全块重建校验通过。Git 仓库不包含 ROM、私有输入或签名私钥。

## 五阶段版实测

2026-12-25 在 SM-G9750 上使用默认开关检查。各补丁目录的说明保留开发时的验证状态。

| 范围 | 实测结果与限制 |
| --- | --- |
| IMS 与日志 | IMS 链路和 IPv6 默认路由 MTU 均为 1300。约 50 分钟时的电话服务刷新未见原空指针错误。旧密钥回收只记调试日志。未见目标内核和 dmabuf 重复报错。 |
| 触控与启动 | 前台优先选择空闲核。触控时大核下限升至约 1171 MHz，中位持续约 100 ms。启动提示后大小核下限均升高，结束后回落。未测冷启动速度收益。 |
| 滑动 | X 的 5 次 30 fps 请求均发生在保护窗口内，系统渲染目标保持约 60 Hz。应用仍有 144/1466 帧超时，主线程预取和布局耗时突出。阶段 5 默认关闭，未测开启后的收益。 |
| 待机 | 单次拔电约 33 分钟，息屏期间 CPU 挂起率约 98%。样本较短，整夜功耗仍待验证。 |
| 已知问题 | 本次 OTA 重启后先回退到构建时间，约 37 秒后由移动网络校准。另观察到一次 StrongBox 密钥生成请求返回 `UNIMPLEMENTED`，与旧密钥回收属于不同路径。 |

## 12 月 22 日免提版通话与信号实测

2026-12-23 在构建时间戳为 `1797931695` 的免提版上使用中国联通 SIM 验证。以下通话结果仅覆盖该版。

| 功能 | 实机结果 |
| --- | --- |
| [VoLTE 去电](patches/los24-telephony-20261222/README.md) | 蜂窝 IMS 注册成功，MmTel 语音可用。去电接通约 22 秒，从响铃到挂断均保持 LTE。 |
| [LTE 信号格](patches/los24-telephony-20261222/tests/README.md) | 基带上报 RSRP −103 dBm，框架与状态栏均显示 3 格（满格 4 格），符合联通阈值。联网后无感叹号。 |
| [听筒与免提](patches/los24-speaker-20261222/README.md) | 打开免提后声音从扬声器输出，约 8 秒后手动关闭，声音回到听筒。期间未自动切回。 |

[运营商配置](patches/los24-carriers-20261222/README.md)覆盖中国大陆 4 家运营商及港澳台、海外 14 个品牌，共 34 条规则、41 个归属网编号（PLMN）。**目前仅联通完成实卡验证。** 其他运营商、来电、通话中并发上网、弱信号与跨小区刷新、对端回声和蓝牙通话仍待实测。

本次实测未触发信号回退。基带读数缺失时，框架仅采用同一订阅、同一已注册 LTE 小区最近 20 秒内的有效 RSRP。该回退逻辑由单元测试覆盖。本版已通过 8 项信号测试和 4 项多运营商配置测试。

## 源码与补丁顺序

从 [2026-12-22 固定清单](manifests/lineage24-telephony-20261222-pinned.xml)的 1,251 个项目开始。先读[上游适配说明](patches/los24-upstream-20261222/README.md)，其中列出了两份替换补丁和应用功耗补丁前的文件调整。各增量目录中的早期清单用于追溯开发基线。

| 顺序 | 补丁与用途 |
| --- | --- |
| 1 | [NFC 修订 2 基础补丁](patches/los24-runtimefix8-nfc-rebuildfix2/)涵盖 4.14 内核兼容、屏下指纹、NFC 和 Recovery。31 个项目中，`device/samsung_slsi/sepolicy` 和 `hardware/samsung` 使用新版完整补丁，各应用一次。 |
| 2 | [kk-build](patches/los24-kk-build-20261126/)修复手电筒、蓝牙媒体播放，接入 cgroup v2 与 Binder 冻结。 |
| 3 | 依次应用[功耗与调频](patches/los24-power-opt-20261127/)、[四种显示色彩模式](patches/los24-color-modes-20261127/)、[辅助镜头与硬件服务](patches/los24-hw-features-20261127/)、[电池节点 SELinux 标签](patches/los24-hw-features-sefix-20261130/)和[内核网络与待机优化](patches/los24-kernel-net-opt-20261202/)。 |
| 4 | 应用[电话框架与 IMS](patches/los24-telephony-20261222/)和[常见运营商配置](patches/los24-carriers-20261222/)，从空 `out` 整编通话版。 |
| 5 | 应用[免提补丁](patches/los24-speaker-20261222/)，沿用上一步的 `out` 增量编译。切换内置听筒和扬声器时先更新播放路径，再更新麦克风，避免三星音频驱动读取上一次的输出设备。 |
| 6 | [阶段 1 · 运行时修复](patches/los24-runtime-opt-20261223/)解包三星 IRadio 1.4 双栈 MTU，处理空卡槽，将旧密钥回收时的特定错误降为调试日志，启用高通时间偏移配置。开机校时问题仍待修复。 |
| 7 | [阶段 2 · 日志降噪](patches/los24-log-noise-opt-20261224/)减少内核正常轮询及缺失 dmabuf 统计节点产生的重复日志。 |
| 8 | [阶段 3 · 触控与启动提频](patches/los24-boost-opt-20261224/)为优先选择空闲核、触控和启动提供独立开关。同步应用 vendor 构建清单与封包补丁。 |
| 9 | [阶段 4 · 滑动帧率保护](patches/los24-scroll-opt-20261224/)将亮屏触控保护窗口从 200 ms 延至 800 ms，提供独立开关。 |
| 10 | [阶段 5 · 触控大核增强](patches/los24-scroll-boost-20261224/)默认关闭。开启后仅将阶段 3 的触控大核最低频率请求调至 1612 MHz。同步应用封包校验补丁。 |
| 11 | [MIFARE Classic 识别修复](patches/los24-mifare-20261225/)为 SM-G9750 HXE1 补齐 NXP 轮询映射。原卡临时对照和六阶段离线重放通过，源码版待整编、安装与复测。 |

## 选择重建入口

| 目标 | 使用范围与入口 |
| --- | --- |
| 12 月 24 日五阶段版 | 第 1～10 项。按[五阶段说明](rebuild/SM-G9750-LOS24-phase5-20261224/README.md)准备冻结包和离线输入。默认构建流程停在候选包审核环节。 |
| MIFARE Classic 测试版 | 第 1～11 项。按[六阶段说明](patches/los24-mifare-20261225/README.md)生成独立入口。源码版仍需整编和实卡复测。 |
| 12 月 22 日免提版 | 第 1～5 项。使用下方冻结包入口。 |

[source/](source/) 仅保留部分源码快照。完整重建需要私有包中的 vendor 输入、GApps、其他二进制文件和固定模块签名私钥。上游源码按固定提交联网同步。请勿公开上传重建包或私钥。

## 12 月 22 日免提版完整重建

本节仅适用于 `lineage-24.0-20261222-UNOFFICIAL-beyond2qlte.zip`。同日初版与免提版文件名相同，免提版 SHA-256 为 `95c13df3f5e55614981e8d913024fd24583033fd73a1ff26e2910bcc7140ef5d`。配套摘要见[成品索引](patches/los24-speaker-20261222/source-index.json)。

原构建环境为 Ubuntu 22.04.5 x86_64。建议预留至少 500 GiB，按包内说明安装依赖并配置 Git LFS。校验归档并保留权限解压后，用普通用户进入**私有重建包根目录**。将 `work` 设为编译盘上的全新空目录，使用无空格的绝对路径，与资料目录互不嵌套。

```bash
set -eu
work=/srv/android/g9750-build
bash tools/rebuild.sh "$work" check
python3 -B tools/replay-offline.py
SYNC_JOBS=6 BUILD_JOBS=16 bash tools/rebuild.sh "$work"
```

入口依次执行 `sync → restore → ims → speaker → package`。**两次编译之间不要清理 `source/out`。** 失败时查看 `$work/log/` 下对应阶段的日志和退出码。成功后在 `$work/release/` 核对 `SHA256SUMS`、`payload-comparison.json` 和 `ota-verification.json`。

免提版成品已通过 AVB、VINTF、OTA 签名及 system/vendor 全块重建检查。私有重建包已通过独立解压、离线补丁重放和免提版成品的载荷自比对。尚未在另一台服务器从零同步并整编验证，也未验证跨机器生成的 ZIP 逐字节一致。
