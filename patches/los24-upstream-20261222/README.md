# SM-G9750 与 2026-12-22 版 LOS24 源码的适配

[本次清单](../../manifests/lineage24-telephony-20261222-pinned.xml)固定 1,251 项，SHA-256 为 `9de34d070ea7a55b59d3f6e27a06621da11cf35fffb420f7616c9f903d3827ae`。官方 lineage-24.0 清单提交为 `8f999e214b9134cad51f34ff78ac62cb9c1db8a1`。与 2026-11-26 清单相比新增或更新 117 项，保留 SM-G9750 骁龙设备、4.14 内核、vendor 和旧工具链。

从新清单的干净工作树重建时，在原 NFC 修订 2 的 31 项基础补丁中替换以下两项。每项只应用一次。

| 工作区 | HEAD | 替换后的完整补丁 |
| --- | --- | --- |
| device/samsung_slsi/sepolicy | `b8530bcb8d9966fd0f29237fc3faee4dc397007f` | [三星策略](device-samsung_slsi-sepolicy.patch) |
| hardware/samsung | `46bf1839bc5500c902cd77f7fff08cadb708e524` | [三星硬件](hardware-samsung.patch) |

骁龙产品已启用 Lineage system_ext 的 libion 策略。新增的三星通用策略只在其他路径生效，避免重复声明 /dev/ion 和 /sys/kernel/ion 或扩大原有权限。上游已将 libteecl_headers 和两个使用者设为 vendor 模块，因此保留上游定义，继续应用指纹补丁。

随后按 kk-build、功耗、颜色、硬件特性、电池标签、内核网络、[电话框架](../los24-telephony-20261222/)、[常见运营商](../los24-carriers-20261222/)和[免提切换](../los24-speaker-20261222/)的顺序增量应用。功耗补丁之前，在 device/samsung/sm8150-common 的 sepolicy/vendor/beyondq-hardware.te 手电筒规则后、not_recovery 块结尾前补一个空行，使 Git blob 从 `744518ef5a44b29021256bbc507d7cf8fa53213b` 变为 `a5a2071d3f783ed1b0c55e638ec99565c0bb7150`。没有更改授权语句。

电话框架和设备树三份增量补丁原样重放，7 个目标文件哈希一致。上游 ImsStack 更新至 `473390b941c68e47feada8f0f59a52fe874b00a5`，vendor/apn 更新至 `16739dfd610941024ae38495315cecd4f8e88a54`。重新生成的 APN 文件 SHA-256 为 `0c9f61fa26c9164c7f6a26285bc3dab3c1517a72c774e623cfd5422e598a91c0`。41 个归属网编号的默认和 IMS APN 覆盖结果保持一致。原补丁索引仍描述其初次验证的版本。

本次整编已通过，target-files 中已核对 IMS、34 条运营商规则和电话框架中的 LTE 信号处理代码。叠加免提补丁后完成增量构建和封包。2026-12-23 在 SM-G9750 上验证了中国联通 IMS 注册、VoLTE 去电、信号格和免提双向切换。完整重建还需受限的二进制载荷、vendor 输入及签名资料。
