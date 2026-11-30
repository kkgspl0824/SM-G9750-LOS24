# LOS24 Hardware Features SELinux Fix Patch Set (`los24-hw-features-sefix-20261130`)

本目录保存 `sm-g9750-lineage24-hw-features-sefix-20261130` 相对 [los24-hw-features-20261127](../los24-hw-features-20261127/README.md) 的增量 SELinux 标签修复补丁与 vendor 注入清单，不含私钥、密码、设备序列号或个人数据。

## 文件清单

- [device-samsung-beyond2qlte.patch](device-samsung-beyond2qlte.patch)：在 `sepolicy/vendor/file_contexts` 中为 `/sys/devices/platform/soc/soc:battery/power_supply/battery/{batt_slate_mode,wc_tx_en,wc_tx_stop_capacity}` 显式标注 `u:object_r:sysfs_battery_writable:s0`，覆盖 `sm8150-common` 的 `/sys/devices/platform/soc/soc:battery/power_supply(/.*)?` 宽泛规则，防止开机时 `ueventd` 将节点重置回只读的 `sysfs_battery`。
- [finalize-target-files.patch](finalize-target-files.patch)：直接应用于冻结重建修订 2 的 `tools/finalize-target-files.py`，包含此前硬件特性版的封包改动，并将 `etc/selinux/vendor_file_contexts` 纳入注入，校验 3 条 `sysfs_battery_writable` 电池节点标签。
- [vendor-files.txt](vendor-files.txt)：从 Soong vendor 构建产物读取并注入的 12 项生成文件清单（在上一版 11 项基础上新增 `etc/selinux/vendor_file_contexts`）。
- [vendor-additions.txt](vendor-additions.txt)：注入已验证 vendor 种子镜像的 10 项新增硬件服务二进制与 init `.rc` 文件清单。
- [source-index.json](source-index.json)：项目提交、增量补丁校验值与产物哈希索引。

## 对应构建产物

- 目录：`artifacts/sm-g9750-lineage24-hw-features-sefix-20261130/`
- ROM：`lineage-24.0-20261130-UNOFFICIAL-beyond2qlte.zip`（1,833,382,492 字节，SHA-256 `96c156edc1f2f8add28f016d17648004972230e950ea5e468fe5a7049943330a`），构建参数 `BUILD_DATETIME=1796007600`、`BUILD_NUMBER=eng.user.los24.20261130.hwsefix`。
- 实机记录：后续通过本地 OTA 安装修复版，观察到 5 项新增 AIDL 服务均在线、相关 AVC 拒绝为 0，Charging Control 可读取电池节点状态。85% 充电截断、反向无线充电和手套模式仍待实测。
