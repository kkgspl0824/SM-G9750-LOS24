# SM-G9750 常见运营商 VoLTE 配置

这是 [联通 VoLTE 与信号格补丁](../los24-telephony-20261222/README.md) 的可选增量。适用于骁龙 SM-G9750 / beyond2qlte、LineageOS 24。已在[新版 LOS24 源码](../los24-upstream-20261222/)整编产物中验证 34 条配置。已在 SM-G9750 上验证[联通 VoLTE 去电](../los24-telephony-20261222/#实机验证2026-12-23)，其余品牌尚未逐卡实测。

## 选择范围

下表是本地测试使用的 SIM 归属网编号（PLMN）。一个品牌可能有多组编号。境外漫游时按 SIM 归属网选择配置。表内配置不代表所有套餐、虚拟运营商或漫游网络都可用。

| 地区 | 品牌和测试编号 |
| --- | --- |
| 中国大陆 | 移动 46000/02/04/07/08/13，联通 46001/06/09，电信 46003/11/12，广电 46015 |
| 中国香港、澳门 | 中国移动香港 45412/13，数码通 45406/15/17，澳门电讯 45501/04 |
| 中国台湾 | 中华电信 46692，远传 46601/02/03 |
| 日本、东南亚 | 乐天移动 44011，泰国 AIS 52001/03，新加坡 Singtel 52502，马来西亚 Maxis 50212 |
| 英国、德国 | EE 23430/86，Three 23420/94、23594，德国电信 26201/06，Vodafone 德国 26202 |
| 澳大利亚 | Telstra 50501/39/71/72 |

- 大陆三家按中国大陆 MCC 和运营商 ID 匹配，避免把电信 ID 对应的其他国家编号一起纳入。固定库没有为 46012、46013、46015 分配独立 ID，因此这三条限定归属网编号和未知 ID。Android 的 `cid` 匹配普通或具体运营商 ID 中的任意一项。广电仅纳入 46015。
- 其他 14 个品牌按归属网编号和运营商 ID 同时匹配。参考固定版本 LineageOS 通用 IMS 的 CarrierSettings，核对了 VoLTE 标志、同编号的细分配置、开通要求及现有 APN。对于匹配歧义或需要额外开通检查的网络，沿用原配置。例如 Singtel 52501 不在本次增量内。
- 这份增量只改 product 上的 CarrierConfig `vendor.xml`。选中时声明可用 VoLTE，按通用 IMS 的方式关闭 EVS，保留联通原有 IMS APN 缺失回退。没有替换系统运营商服务、导入整套参数或修改接入点、认证、紧急呼叫策略和信号格算法。46006 在基线 APN 表没有独立条目，需单独验证保留数据升级时的 APN 匹配。
- 原系统对美国 T-Mobile、Verizon，日本 NTT DOCOMO、SoftBank，韩国 SK Telecom、KT、LG U+ 和印度 Jio 已有 VoLTE 开关配置。已核对这八个样例无新增覆盖，Verizon 的开通校验保留。实际通话还需要 IMS 注册、语音能力和运营商许可，参见 [Android IMS 业务开通机制](https://source.android.com/docs/core/connect/ims-service-entitlement)。

## 应用和验证

先在独立源码树重放前一组补丁，核对[索引](source-index.json)中的输入哈希。从本目录执行以下命令。

```sh
set -eu
device="$ANDROID_TOP/device/samsung/beyond2qlte"
git -C "$device" apply --check "$PWD/device-samsung-beyond2qlte.patch"
git -C "$device" apply "$PWD/device-samsung-beyond2qlte.patch"
```

本地正向、重复拒绝和反向重放通过。AAPT2 编译链接时保留原始值，避免丢失 01、06 等 MNC 的前导零。[多运营商测试](tests/CommonCarrierConfigTest.java)使用 API 37 的 XmlBlock 从编译后的覆盖 APK 读取资源，通过固定版 DefaultCarrierConfigService 解析。测试参数 `carrier.overlay.apk` 和 `carrier.platform.apk` 分别指向覆盖 APK 和原系统 CarrierConfig.apk。应用本增量后，使用这组测试替代前一版仅针对联通的配置测试，继续运行原 8 项信号格测试。

2026-12-23 复测通过 8 项信号用例和 4 项多运营商用例。新网络仍需逐卡核对 IMS 注册、来去电、双向音频和通话期间的数据连接。
