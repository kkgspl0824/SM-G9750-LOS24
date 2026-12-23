# SM-G9750 / beyond2qlte LineageOS 移植源码

三星 Galaxy S10+ 骁龙版 SM-G9750（beyond2qlte）的 LineageOS 24 / Android 17 移植材料，SDK 37，真实内核为 Linux 4.14.190。

**2026-12-23 实机验证**　中国联通 VoLTE 去电接通并保持 LTE，听筒与免提双向切换正常。系统报告 −103 dBm，状态栏显示 3 格，与运营商阈值一致。其他运营商仅核对配置，来电和移动中的信号变化仍待验证。

## 代码包含什么

| 位置 | 内容 |
| --- | --- |
| [12 月 22 日 LOS24 源码适配](patches/los24-upstream-20261222/) | [1,251 个项目的固定清单](manifests/lineage24-telephony-20261222-pinned.xml)、三星 ION 和指纹适配、补丁应用顺序。 |
| [联通 VoLTE 与 LTE 信号格](patches/los24-telephony-20261222/) | 接入 Android 17 IMS 通话和媒体服务。基带未提供有效强度时，使用已注册 LTE 小区的有效读数。 |
| [常见运营商 VoLTE 配置](patches/los24-carriers-20261222/) | 在联通补丁上扩展至大陆 4 家和港澳台、海外 14 个品牌，已核对 41 个归属网编号和 34 条配置规则。 |
| [通话免提切换](patches/los24-speaker-20261222/) | 切换听筒和扬声器时先更新播放设备，再更新麦克风，修复三星音频驱动沿用上一次输出的问题。 |
| [内核网络与待机精修补丁](patches/los24-kernel-net-opt-20261202) | 启用并默认使用 TCP BBR + fq（编入 fq_codel）、将单队列 UFS 默认 I/O 调度器从 cfq 切为 deadline、开启 CONFIG_WQ_POWER_EFFICIENT_DEFAULT=y，并将 pci-msm.c 正常 retries <= 1 日志降回 PCIE_DBG。 |
| [硬件特性 SELinux 修复补丁](patches/los24-hw-features-sefix-20261130) | 在 `vendor_file_contexts` 为 `batt_slate_mode`、`wc_tx_en`、`wc_tx_stop_capacity` 显式标注 `sysfs_battery_writable` 并纳入 `vendor-files.txt` 注入，修复 Charging Control 与 PowerShare 写入权限。 |
| [硬件特性与稳定性增量补丁](patches/los24-hw-features-20261127) | 基于显示色彩模式增量包的 60 Hz SF 偏移、Aperture 辅助镜头、Charging Control / PowerShare / GloveMode / LiveDisplay（不含 DisplayModes）与线性马达 AIDL V2 服务、bcmdhd 发送超时收紧及 vendor 封包更新。 |
| [显示色彩模式增量补丁](patches/los24-color-modes-20261127) | 新增 `config_availableColorModes=[0, 1, 2, 3]` Product RRO 覆盖，基于出厂 QDCM 提供自然色、增强色、饱和色与自动调节模式。 |
| [功耗与性能优化增量补丁](patches/los24-power-opt-20261127) | 基于 kk-build 固定清单的 CPU 调频/PowerHint、4 GiB ZRAM、RCU/sched_boost 复位、Wi-Fi 日志精简、cortex-a76 架构属性、power_profile.xml RRO 及 vendor 封包更新。 |
| [kk-build 固定清单](manifests/lineage24-kk-build-20261126-pinned.xml) | 2026-11-26 完整 OTA 使用的 1,250 个源码项目提交。 |
| [kk-build 增量补丁](patches/los24-kk-build-20261126) | 快捷手电筒、蓝牙媒体、cgroup v2 和 Binder 冻结、内核版本后缀及 vendor 封包更新。 |
| [NFC 修订版固定清单](manifests/lineage24-runtimefix8-nfc-pinned.xml) | 旧版 1,249 个源码项目的固定提交。 |
| [patches/los24-runtimefix8-nfc-rebuildfix2](patches/los24-runtimefix8-nfc-rebuildfix2) | 31个项目的完整文本补丁，涵盖设备树、内核、系统框架、HAL、SELinux策略和构建系统；source-index记录删除项及外部二进制变更。 |
| [source/nfc-rebuildfix2](source/nfc-rebuildfix2) | 最新11项重建修复的完整源码覆盖，包括设备配置、内核Makefile、WiFi驱动和Soong处理脚本。 |
| [source/nfc-test1](source/nfc-test1) | NFC标签、指纹显示资源和ih8sn产品接入的源码覆盖。 |
| [source/ih8sn](source/ih8sn) | 固定版本的ih8sn上游源码。 |
| [rebuild工具](rebuild/SM-G9750-LOS24-runtimefix8-nfc-rebuildfix2-20261113/tools) | 固定源码同步、补丁恢复、权限还原、ROM构建、镜像封装及产物校验工具。 |

仓库保存文本源码、补丁、配置和工具；GApps、厂商镜像等预编译载荷通过外部输入接入，对应清单和接入逻辑保留在代码中。旧版源码覆盖、补丁和工具也按版本目录保留。

## 包含的修复与适配

- **内核与新系统兼容**：4.14内核的BPF回移植、旧工具链适配，以及APEX/ext4、垃圾回收和fs-verity能力差异处理。
- **NFC**：补齐`/dev/pn547`设备节点和NXP NFC hwservice的SELinux标签，补齐编译标签文件的安装依赖，并同步Recovery中的标签。
- **指纹与显示**：三星指纹服务桥接、TEE及校准数据只读访问适配，以及`pixel_pitch=48.6`屏下指纹图标比例修正。
- **系统运行**：按真实内核能力处理zygote capability边界，保留沙箱和seccomp；处理TaskPersister尚未创建的最近任务目录，补充Google系统服务局域网发现权限配置。
- **设备服务与启动**：适配旧厂商HAL、电源服务和RIL唤醒锁接口，包含双击唤醒接入、启动失败回退及Recovery保护逻辑。
- **GApps与ih8sn整合**：保留Google服务的产品接入、兼容配置，以及ih8sn组件和开机触发保护。
- **构建可重复性**：固定内核C/汇编路径映射、WiFi编译时钟和模块签名输入，规范化ELF/BTF、PNG与空EROFS镜像的生成元数据。
- **镜像与OTA封装**：统一vendor中的Recovery资源和安装脚本引用，提供运行文件/镜像严格比较、AVB/VINTF、OTA签名及完整数据重建校验。
- **快捷手电筒与蓝牙媒体**：补齐后置手电筒节点访问权限、A2DP 路由和 HIDL 音频服务声明。2026-11-26 版通过手机系统更新器本地安装，蓝牙耳机播放有声。
- **应用冻结**：为 4.14 内核补充 cgroup v2 freezer 和 Binder 冻结接口。已在前一版实测 TikTok 锁屏后自动冻结，2026-11-26 版内核版本为 `4.14.190-kk-build`。
- **功耗与性能调优（2026-11-27）**：释放 `policy0` 300 MHz 最低频并将 `LAUNCH` Hint 缩至 2000ms，优化三簇 `schedutil` 限流与 `pl=0`，ZRAM 扩容至 4 GiB（`lz4`、`page-cluster=0`、`swappiness=100`），开机后关闭 `rcu_expedited`/归零 `sched_boost` 并补充仅限 `not_recovery` 的 `beyondq_sysfs_rcu` SELinux 规则，关闭 Wi-Fi `-dd`/`.logtrace.info` 与残留调试属性，切换 `cortex-a76` 运行时变体并补全 `power_profile.xml` 电量模型。2026-11-27 已通过手机本地 OTA 安装并完成实机回读核验。
- **显示色彩模式（2026-11-27）**：新增 `overlay-product` `config_availableColorModes=[0, 1, 2, 3]`，复用出厂 Qualcomm QDCM 校色在“设置 → 显示 → 颜色”提供自然色、增强色、饱和色与自动调节，并递增构建时间戳；已完成增量构建、QA 校验与 SHA-256 核对，实机安装与切换观感待验证。
- **硬件特性与稳定性增强（2026-11-30）**：精简 60 Hz SurfaceFlinger phase offsets 并移除 4 条无效 `high_fps_*`，开启 Aperture 辅助镜头（忽略 ID `3`），新增 5 项静态 C++ AIDL 服务（Charging Control V2、PowerShare V1、GloveMode V1、仅含户外增亮与 RGB 校准的 LiveDisplay V1、线性马达震动 V2 并覆盖禁用旧 `sec-vibrator-2-2`），同步收紧内核 `bcmdhd` 发送超时（`500` → `200`）并更新 SELinux、VINTF 与 `finalize-target-files.py` 注入校验。已完成增量构建、封包 QA 与本机产物 SHA-256 核对。后续实机排查发现 Charging Control 访问电池节点时触发 SELinux 拒绝，见下方修复记录。
- **电池可写节点 SELinux 标签修复（2026-11-30）**：在 `device/samsung/beyond2qlte/sepolicy/vendor/file_contexts` 为 `batt_slate_mode`、`wc_tx_en`、`wc_tx_stop_capacity` 标注 `sysfs_battery_writable` 并将 `etc/selinux/vendor_file_contexts` 纳入 vendor 封包注入与断言；实机安装 `24.0-20261130-UNOFFICIAL-beyond2qlte` 后确认 5 项新增 AIDL 服务全部在线、相关 AVC 拒绝清零、Charging Control 恢复正常状态读取（达 85% 实际截断与 PowerShare/GloveMode 物理交互待日常实操验证）。
- **内核网络与待机精修（2026-12-02）**：基于 `2026-11-30` 用户态与 vendor 基线在 `kernel/samsung/sm8150-common` 启用并默认使用 TCP `BBR` + `fq`（同步编入 `fq_codel`）、将单队列 UFS 默认 I/O 调度器从 `cfq` 切为 `deadline`、开启 `CONFIG_WQ_POWER_EFFICIENT_DEFAULT=y`，并在 `drivers/pci/host/pci-msm.c` 将正常 `retries <= 1` 的 PCIe PHY 重试日志由 `PCIE_ERR` 降回 `PCIE_DBG`；实机本地 OTA 安装 `24.0-20261202-UNOFFICIAL-beyond2qlte` 后确认 `bbr`、`fq`、`wlan0` `qdisc fq`、`deadline`/`WQ_POWER_EFFICIENT_DEFAULT` 内核配置及 `number of PHY retries` 报错清零生效，无新增 crash 或自定义 HAL AVC 拒绝（长期网络体感与多日待机变化待继续观察）。
