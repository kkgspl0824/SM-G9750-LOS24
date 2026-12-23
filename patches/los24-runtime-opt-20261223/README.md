# SM-G9750 运行态第一阶段优化（`los24-runtime-opt-20261223`）

适用于骁龙版 **SM-G9750 / beyond2qlte**，基于 [2026-12-22 固定清单](../../manifests/lineage24-telephony-20261222-pinned.xml) 和[免提修复版](../los24-speaker-20261222/README.md)（OTA SHA-256 `95c13df3f5e55614981e8d913024fd24583033fd73a1ff26e2910bcc7140ef5d`）。本目录保存独立增量补丁、校验索引与离线测试，不改动已冻结的 2026-12-22 补丁与 2026-12-23 重建包。

## 修复内容与根因

1. **三星 `IRadio 1.4` 双栈/IPv6 MTU 解包与双卡空槽判空**（[frameworks-opt-telephony.patch](frameworks-opt-telephony.patch)）
   - **IMS 异常 MTU**：三星 `RILD` 在 `IRadio 1.4` 单字段 `SetupDataCallResult.mtu` 中按 `(mtuV6 << 16) | (mtuV4 & 0xffff)` 打包上报双栈 MTU。在 IPv6 IMS PDN（`rmnet_data1`）上返回 `85196800`（`1300 << 16`），导致原框架将 `LinkProperties` MTU 设为 `85196800`、内核 `rmnet_data1` 默认路由 MTU 设为 `65520`。补丁以 `ro.product.system.device=beyond2qlte` 限定机型，在 `RILUtils.convertHalDataCallResult` 的 `V1_4` 分支解包 `mtuV4` 与 `mtuV6` 并校验蜂窝有效范围（IPv4 `[576, 9216]`、IPv6 `[1280, 9216]`），确保低 IPv4 MTU 不会污染 IPv6 路由回退，异常或未设置值回退至 `0` 交由 `DataNetwork` 采用 APN / CarrierConfig 默认值。
   - **空卡槽异常日志**：双卡机型第二卡槽为空时，`SubscriptionManager.getActiveSubscriptionInfoForSimSlotIndex` 正常返回 `null`，原 `TelephonyAnalytics.getSubId()` 未判空而在每次订阅/IMS 周期刷新时抛出并捕获 `NullPointerException`。补齐 `mSubscriptionManager` 与 `info` 判空后返回相同的 `INVALID_SUB_ID`，消除无效异常日志。

2. **Keystore2 垃圾回收兼容旧版 Keymaster 4.0 `UNIMPLEMENTED`**（[system-security.patch](system-security.patch)）
   - **根因**：`keystore2` 垃圾回收器（`keystore2/src/gc.rs`）在将废弃条目写入待删列表后，调用底层 `IKeyMintDevice::deleteKey` 销毁硬件密钥 blob；三星/高通 `keymaster@4.0` 对无独立硬件槽位的 blob 返回 `Error::Km(ErrorCode::UNIMPLEMENTED)`，导致每次锁屏或轮换密钥时输出 5 行 `E/keystore2` 错误栈。
   - **范围**：仅在 `gc.rs` 处理已标记废弃条目的后台回收阶段，将底层返回的 `Error::Km(ErrorCode::UNIMPLEMENTED)` 降级为 `debug` 日志并视为完成，其他 KeyMint / Keystore 错误原样上抛；不改动 `IKeystoreSecurityLevel::deleteKey`（`Domain::BLOB`）或 `km_compat`，保持显式 API 行为与测试语义不变。

3. **冷启动早期时钟从 `/mnt/vendor/persist/time/ats_2` 恢复**（[device-samsung-beyond2qlte.patch](device-samsung-beyond2qlte.patch) · [finalize-target-files.patch](finalize-target-files.patch)）
   - **根因**：高通 PMIC `rtc0` 为只读累计秒数，关机时 `time_client` 已将准确毫秒偏移保存至 `/mnt/vendor/persist/time/ats_2`；反汇编 `/vendor/bin/time_daemon` 确认其 `time_persistent_memory_opr` 仅在 `persist.vendor.delta_time.enable=true` 时从 `/mnt/vendor/persist/time` 读取偏移并在 `post-fs-data` 通过 `genoff_boot_tod_init` 调用 `settimeofday()`，否则回退读取缺失的 `/data/vendor/time/ats_2`，导致冷启动前 28 秒时间落回构建时间戳。
   - **范围**：`persist.vendor.delta_time.enable` 在 `vendor_property_contexts` 中标记为 `vendor_time_service_prop`（`vendor_internal_property_type`），按 Treble 属性边界放入 `rootdir/vendor-opt/build.prop`（由封包脚本注入 `/vendor/build.prop`），无需新增守护进程或放宽 SELinux 权限，不改动任何校准文件。

## 应用与离线验证

[索引](source-index.json)记录固定清单、项目 HEAD、补丁与目标文件应用前后的 SHA-256。在具备 `2026-12-22` 免提修复版基线（已应用至 `los24-speaker-20261222`）的独立源码树 `$ANDROID_TOP` 中执行：

```bash
set -eu
PATCH_DIR=$PWD
python3 -B "$PATCH_DIR/tests/check-phase1.py" "$ANDROID_TOP"

git -C "$ANDROID_TOP/frameworks/opt/telephony" apply --whitespace=error --check "$PATCH_DIR/frameworks-opt-telephony.patch"
git -C "$ANDROID_TOP/system/security" apply --whitespace=error --check "$PATCH_DIR/system-security.patch"
git -C "$ANDROID_TOP/device/samsung/beyond2qlte" apply --whitespace=error --check "$PATCH_DIR/device-samsung-beyond2qlte.patch"

git -C "$ANDROID_TOP/frameworks/opt/telephony" apply --whitespace=error "$PATCH_DIR/frameworks-opt-telephony.patch"
git -C "$ANDROID_TOP/system/security" apply --whitespace=error "$PATCH_DIR/system-security.patch"
git -C "$ANDROID_TOP/device/samsung/beyond2qlte" apply --whitespace=error "$PATCH_DIR/device-samsung-beyond2qlte.patch"
```

在独立工作区的封包阶段副本上同步应用 `finalize-target-files.patch`（不要直接修改原冻结重建包目录）。

### 单元测试

- **离线无 JDK 主机验证**：`python3 -B tests/check-phase1.py <基线源码目录>` 自动校验 4 份补丁的正向应用、重复应用拒绝与反向还原，提取 `RILUtils.unpackSamsungHal14Mtu`、`DataNetwork` 路由 MTU 选路和 `TelephonyAnalytics.getSubId` 经 `g++ -std=c++20 -Wall -Wextra -Werror` 编译执行，并提取 `keystore2/src/gc.rs` 新增逻辑经 `rustc --edition=2021 --test`（`#![deny(warnings)]`）执行单元测试。
- **服务器 Robolectric API 37 测试**：在具备 [电话测试依赖](../los24-telephony-20261222/tests/README.md)（`$TEST_CP`）的编译环境，可将 [tests/SamsungHal14MtuTest.java](tests/SamsungHal14MtuTest.java) 与原 `LteSignalFallbackTest`、`CommonCarrierConfigTest` 一并编译运行。

## 后续整编与实机验收要点

1. 使用新工作区、新 `BUILD_DATETIME` 与新 `BUILD_NUMBER` 编译封包，保留 `4.14.190-kk-build` 内核、模块强制签名、GApps、AVB、VINTF 及 OTA 签名校验，逐项核对 `payload-comparison.json` 中仅预期模块（`telephony-common.jar`、`keystore2`、`/vendor/build.prop` 及构建元数据）发生变化。
2. 实机保留 `data` 与指纹升级后重点复核：
   - `dumpsys connectivity` 中 `ims` 网络（`rmnet_data1`）的 `LinkProperties` MTU 与默认路由恢复为 `1300`，无 `85196800` / `65520`；
   - `logcat -b radio` 在 50 分钟 IMS 周期刷新时无 `TelephonyAnalyticsSubId: Null Pointer Exception Caught`；
   - 锁屏/解锁及密钥轮换后 `logcat` 无 `E/keystore2: ... Error::Km(r#UNIMPLEMENTED)`；
   - `getprop persist.vendor.delta_time.enable` 为 `true`，飞行模式下重启后 `dumpsys time_detector` 开机即具备准确系统时间，无 `2020-02` 或回退构建时间的跳变。
