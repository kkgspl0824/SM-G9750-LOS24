# LOS24 Hardware Features Patch Set (`los24-hw-features-20261127`)

本目录保存 `sm-g9750-lineage24-hw-features-20261127` 相对 [los24-color-modes-20261127](../los24-color-modes-20261127/README.md)（及其前置 [los24-power-opt-20261127](../los24-power-opt-20261127/README.md)）的增量源码补丁与 vendor 注入清单，不含私钥、密码、设备序列号或个人数据。

## 文件清单

- [device-samsung-beyond2qlte.patch](device-samsung-beyond2qlte.patch)：增量修改 39 个文件（`+3459/-26`）：
  - `aidl/lineage-health/`：静态 C++ AIDL V2 充电控制服务（`vendor.lineage.health-service.beyond2qlte`，对应 `/sys/class/power_supply/battery/batt_slate_mode`）及 `overlay-product/lineage-sdk/` 启用配置；
  - `aidl/powershare/`：静态 C++ AIDL V1 无线反向充电服务（`vendor.lineage.powershare-service.beyond2qlte`，`wc_tx_en` / `wc_tx_stop_capacity`）；
  - `aidl/touch/`：静态 C++ AIDL V1 高灵敏度触摸 / 手套模式服务（`vendor.lineage.touch-service.beyond2qlte`，`/sys/class/sec/tsp/cmd`）；
  - `aidl/livedisplay/`：静态 C++ AIDL V1 LiveDisplay 服务（仅 `ISunlightEnhancement/default` + `IDisplayColorCalibration/default`，不注册 `DisplayModes` 以保留方案 A 原生 QDCM 色彩模式；冗余 `SamsungDoze` 已移除）；
  - `aidl/vibrator/`：静态 C++ AIDL V2 线性马达震动服务（`android.hardware.vibrator-service.samsung.beyond2qlte`，含 `owt.c` / `owt.h`，使用 `sys/class/timed_output/vibrator/`），并覆盖禁用旧 `vendor.samsung.hardware.vibrator@2.2-service` 启动脚本；
  - `overlay-product/packages/apps/Aperture/app/src/main/res/values/config.xml`：开启 Aperture 多摄辅助镜头并将相机 ID `3` 加入忽略列表；
  - `rootdir/vendor-opt/build.prop`：将 SurfaceFlinger 60 Hz 阶段偏移调整为 `1500000` / `3000000`，移除无效的 4 条 `debug.sf.high_fps_*`；
  - `configs/manifest.xml`、`device.mk`、`sepolicy/vendor/file_contexts`、`sepolicy/vendor/genfs_contexts`：声明新 HAL / 移除旧 `vendor.samsung.hardware.vibrator@2.2`、加入编译并绑定对应 exec 与 sysfs 标签。
- [device-samsung-sm8150-common.patch](device-samsung-sm8150-common.patch)：在 `not_recovery(...)` 内为 `vendor_init` 添加 `sysfs_battery_writable`、`sysfs_touchscreen_writable`、`sysfs_livedisplay_tuneable`、`sysfs_vibrator` 的 `setattr` 权限，并授予 `hal_vibrator_default` 对 `sysfs_vibrator` 目录与文件的读写权限。
- [kernel-samsung-sm8150-common.patch](kernel-samsung-sm8150-common.patch)：将 `drivers/net/wireless/broadcom/bcmdhd_100_15/dhd.h` 中 `DHD_PACKET_TIMEOUT_MS` 与 `MAX_TX_TIMEOUT` 从 `500` 收紧到 `200`。
- [finalize-target-files.patch](finalize-target-files.patch)：基于冻结包 `finalize-target-files.py` 的封包补丁，保留 `kk-build` 与 `power-opt` 注入后新增 10 项 vendor 二进制/RC 文件的 `debugfs` 写入、属性/SELinux 回读校验、VINTF/SELinux XML 解析校验与禁写保护。
- [vendor-files.txt](vendor-files.txt)：从 Soong vendor 构建产物读取并核对的 11 项生成文件清单。
- [vendor-additions.txt](vendor-additions.txt)：注入已验证 vendor 种子镜像的 10 项新增硬件服务二进制与 init `.rc` 文件清单。
- [source-index.json](source-index.json)：项目提交、增量补丁校验值与产物哈希索引。

## 对应构建产物

- 目录：`artifacts/sm-g9750-lineage24-hw-features-20261127/`
- ROM：`lineage-24.0-20261127-UNOFFICIAL-beyond2qlte.zip`（1,833,365,172 字节，SHA-256 `df9fc6cbf9a7178b2a4050a0b5ca891b20a355e9164f4a530f40d438456ca703`），构建参数 `BUILD_DATETIME=1795790000`、`BUILD_NUMBER=eng.user.los24.20261127.hw`。
- 说明：本轮按用户明确约束未连接/未推包到手机，实机运行态尚未安装验证。
