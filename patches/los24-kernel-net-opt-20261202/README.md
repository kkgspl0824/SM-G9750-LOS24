# LOS24 Kernel Network & Standby Optimization Patch Set (`los24-kernel-net-opt-20261202`)

本目录保存 `sm-g9750-lineage24-kernel-net-opt-20261202` 相对 [los24-hw-features-sefix-20261130](../los24-hw-features-sefix-20261130/README.md) 的增量内核补丁与索引，不含私钥、密码、设备序列号或个人数据。

## 文件清单

- [kernel-samsung-sm8150-common.patch](kernel-samsung-sm8150-common.patch)：基于 `2026-11-30` 内核工作树的增量补丁，包含两处修改：
  1. `arch/arm64/configs/lineage_sm_g9750_defconfig`：
     - 启用 `CONFIG_TCP_CONG_BBR=y`、`CONFIG_DEFAULT_BBR=y`、`CONFIG_DEFAULT_TCP_CONG="bbr"`（替换默认 `bic`）；
     - 启用 `CONFIG_NET_SCH_FQ=y`、`CONFIG_NET_SCH_FQ_CODEL=y`、`CONFIG_NET_SCH_DEFAULT=y`、`CONFIG_DEFAULT_FQ=y`、`CONFIG_DEFAULT_NET_SCH="fq"`（替换默认 `pfifo_fast` 队列调度）；
     - 将默认单队列 I/O 调度器从 `cfq` 切为 `deadline`（`CONFIG_DEFAULT_DEADLINE=y`、`CONFIG_DEFAULT_IOSCHED="deadline"`，保留 `cfq` 编译并保持 `# CONFIG_SCSI_MQ_DEFAULT is not set`）；
     - 开启 `CONFIG_WQ_POWER_EFFICIENT_DEFAULT=y`。
  2. `drivers/pci/host/pci-msm.c`：在 `msm_pcie_enable()` 的 `CONFIG_SEC_BSP` 分支中保留 `max_retries`/`total_enable_cnt` 统计，将正常的 `retries <= 1` PCIe PHY 重试日志从 `PCIE_ERR` 降回 `PCIE_DBG`，仅异常 `retries > 1` 才输出 `PCIE_ERR`。
- [source-index.json](source-index.json)：项目提交、补丁校验值、内核镜像及交付产物哈希索引。

## 对应构建产物

- 目录：[artifacts/sm-g9750-lineage24-kernel-net-opt-20261202/](../../artifacts/sm-g9750-lineage24-kernel-net-opt-20261202/)
- ROM：`lineage-24.0-20261202-UNOFFICIAL-beyond2qlte.zip`（1,833,398,387 字节，SHA-256 `e210c0c80ab5770a833f442f76b7824d27ae91bacf963bb5d03d90754ce37543`），构建参数 `BUILD_DATETIME=1796207400`、`BUILD_NUMBER=eng.user.los24.20261202.knet`。
- 实机记录：已通过 SM-G9750 手机本地 OTA 安装 `24.0-20261202-UNOFFICIAL-beyond2qlte`（`reboot,ota`、`Enforcing`、普通 ADB `uid=2000`、`encrypted/file`、40 个第三方应用与 2 条指纹保持、0 crash 记录）。实机回读确认 `/proc/sys/net/ipv4/tcp_congestion_control=bbr`、`/proc/sys/net/core/default_qdisc=fq`、`wlan0` 已挂载 `qdisc fq 0: root`，`/proc/config.gz` 确认 `CONFIG_DEFAULT_DEADLINE=y`、`CONFIG_DEFAULT_IOSCHED="deadline"`、`CONFIG_WQ_POWER_EFFICIENT_DEFAULT=y`，`logcat` 中 `msm_pcie_enable: PCIe RC0 link initialized` 正常且 `number of PHY retries` 报错清零；5 项自定义 AIDL HAL 在线且相关 AVC 拒绝为 0，`policy0` 300 MHz、`schedutil`、4 GiB ZRAM 与 `cached_apps_freezer=enabled` 均保持正常。长期网络体验与多日待机续航变化仍待观察。
