# SM-G9750 联通 VoLTE 与 LTE 信号格

适用于骁龙版 SM-G9750 / beyond2qlte，基于 [2026-12-02 增量](../los24-kernel-net-opt-20261202/README.md)和 [1,250 项固定清单](../../manifests/lineage24-kk-build-20261126-pinned.xml)。补丁最初基于上述清单开发，实机使用[12 月 22 日整编清单和适配步骤](../los24-upstream-20261222/)。

## 改动

- [设备树补丁](device-samsung-beyond2qlte.patch)将固定清单中的 Android 17 `ImsStack`、`ImsMediaService` 和媒体库加入产品，使用 LineageOS 通用 IMS 的 system_ext 私有策略。TeleService 绑定 `com.android.imsstack` 的 MmTel 服务，媒体采用 VoIP 音频模式。沿用现有 vendor 的 IMS 特性声明，资源覆盖放在 product 分区。未引入其他机型的二进制或额外开启 Wi-Fi 通话。
- 保留现用的系统 CarrierConfig，按中国联通运营商 ID `1436` 启用 VoLTE，采用兼容的非 EVS 音频配置。保留 Android 的 IMS APN 缺失回退机制，SIM 加载后如没有可承载 IMS 的配置，由 DataProfileManager 创建专用 `ims` IPv4/IPv6 配置。不会清空 APN 数据库、改用户选择的 `3gnet` 或强制判定运营商已开通业务。
- [电话框架补丁](frameworks-opt-telephony.patch)以系统分区的 `ro.product.system.device=beyond2qlte` 限定机型。即使传统语音未注册，也检查蜂窝数据注册状态。原生读数缺失时重新查询，使用同一订阅、同一已注册 LTE 小区且不超过 20 秒的有效 RSRP，交由框架按运营商阈值计算格数。亮屏且仍缺少原生读数时每 20 秒刷新，息屏停止周期刷新。原生有效的零格也优先保留。离网、切卡、换小区、重置和过期结果均有处理。

## 应用和验证

[索引](source-index.json)记录项目 HEAD、补丁 SHA-256、各文件应用前后哈希及依赖版本。下面的命令从本补丁目录运行，`ANDROID_TOP` 指向具备上述增量的独立源码树。先核对基线和已有工作树修改。不要在冻结资料目录应用。

```sh
set -eu
device="$ANDROID_TOP/device/samsung/beyond2qlte"
phone="$ANDROID_TOP/frameworks/opt/telephony"
git -C "$device" apply --check "$PWD/device-samsung-beyond2qlte.patch"
git -C "$phone" apply --check "$PWD/frameworks-opt-telephony.patch"
git -C "$device" apply "$PWD/device-samsung-beyond2qlte.patch"
git -C "$phone" apply "$PWD/frameworks-opt-telephony.patch"
```

本地已重放两组补丁并验证可逆性、重复应用拒绝、Java 编译、D8、三个资源覆盖和 SELinux 策略编译。[本机测试说明](tests/README.md)涵盖[8 个信号用例](tests/LteSignalFallbackTest.java)与 [2 个运营商配置用例](tests/UnicomConfigTest.java)，均在 Robolectric API 37 下通过。测试使用模拟电话和基带回调，运营商配置使用固定版 DefaultCarrierConfigService 的 XML 解析方法。

后续整编应使用新的构建时间和增量版本号，让系统重新加载运营商配置。延续既有 vendor 封包流程，核对 `precompiled_sepolicy` 和 system_ext 策略哈希随构建同步。确认 target-files 中包含系统 IMS 服务、媒体库、权限白名单、三个 product 覆盖和更新的 telephony-common。留意原有 GApps、蓝牙音频及系统分区空间。不要覆盖冻结包或放宽原验收规则。

## 实机验证（2026-12-23）

搭配[常见运营商配置](../los24-carriers-20261222/)和[免提修复](../los24-speaker-20261222/)验证。中国联通 SIM 已在蜂窝网络注册 IMS，MmTel 语音可用。去电在响铃、接通和结束时均记录为 LTE（`networkType=13`、`isWifi=N`），接通约 22 秒。

本次基带提供了有效的 LTE RSRP 读数 −103 dBm。运营商阈值为 −128、−118、−108、−98 dBm，框架和 SystemUI 均为 3 级（满格 4 级），联网后无感叹号。读数缺失时的回退逻辑由单元测试覆盖，本次实机未触发该场景。来电、通话中并发上网、弱信号和跨小区刷新仍待实测。
