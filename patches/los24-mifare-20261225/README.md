# SM-G9750 的 MIFARE Classic 识别修复

适用于 2026-12-22 固定清单、SM-G9750 和三星 G9750ZHU8HXE1 vendor。原版及五阶段构建入口保持冻结。新入口叠加前五阶段和本次补丁，尚未整编或安装。单独修改 NFC 时只需应用本目录的 [NFC 补丁](packages-modules-Nfc.patch)，其余五阶段与 NFC 没有源码依赖。

## 已定位的原因

设备声明了 com.nxp.mifare，厂商配置 MIFARE_READER_ENABLE 为 1。三星预编译 nfc_nci_nxp.so 的 MinOpen 初始化读取该键，常规 open 路径缺少这一步。实机常规初始化后 bEnableMfcReader 仍为 0。Android 将 ISO-DEP、NFC-DEP 两项交给 HAL，HAL 未追加 NXP 的 Classic 轮询项。控制器将该卡作为 Type 2 Tag 激活，Android 只提供 NFC-A，MCT 因此显示不支持 Classic。

2026-12-25 使用普通版系统和原卡对照。只临时启用上述 HAL 运行开关并重新开启 NFC，接口和协议由 01/02 变为 80/80，Android 派发 MifareClassic、NfcA、NdefFormatable，用户确认 MCT 红字消失。测试后恢复原开关。未验证扇区认证、读写、门禁、支付或其他卡片。

## 实现与边界

在 packages/modules/Nfc 的 NFC_DiscoveryMap 中对默认映射补入 80 01 80，只增加轮询。限定机型、vendor 版本、NCI 1.0、厂商协议号和控制器上报的 0x80 接口。现有监听位、自定义映射、标签判断、天线参数和预编译 HAL 不变。若换 HAL 或升级固件，重新核对它是否已自行追加映射，避免重复。

| 测试 | 结果 |
| --- | --- |
| 主机 g++ 和 clang++ 编译固定源码中的映射与序列化函数 | 普通模式和仅读写器模式均通过，原版默认命令为 21000702040302050303，修复后为 21000A03040302050303800180 |
| 否定用例 | 不匹配的机型、固件、协议号、NCI 版本、缺失接口和自定义映射保持原行为 |
| 六阶段离线重放 | 12 个补丁、18 个变更文件、1,118 项源码核验，正反向重放和拒绝异常候选测试通过 |
| 手机 | 仅验证临时 HAL 开关。待安装含源码补丁的构建后，冷启动和开关 NFC 各测一次，核对厂商侧只有一条 Classic 映射、应用收到 MifareClassic，再回归其他卡和 HCE |

## 验证与构建

从项目根目录使用下列命令。已有新入口时跳过 prepare-build.sh。重新生成时需要 12 月 23 日私有包、12 月 24 日五阶段工具及离线输入，以及固定版本的 packages/modules/Nfc 源码目录。版本与文件哈希见 [source-index.json](source-index.json)。准备脚本只创建新的工具目录。

```bash
set -eu
p=patches/los24-mifare-20261225
kit=rebuild/SM-G9750-LOS24-mifare-20261225
if [ ! -d "$kit" ]; then
    bash "$p/prepare-build.sh" "${NFC_SRC:?请指定固定版本的 packages/modules/Nfc 绝对路径}"
fi
bash "$kit/tools/rebuild.sh" check
bash "$kit/tools/rebuild.sh" offline
```

在新机器上，直接解压本次同名增量归档到工程根目录并在 rebuild/ 下放置冻结的 12 月 23 日资料目录即可。先核对两个归档各自的 SHA-256，勿覆盖已有文件。整编需单独授权，使用独立空工作区和新入口的 all 阶段，沿用五阶段的锁和候选审核流程。构建时间戳为 1798171200 和 1798174800。候选检查增加对 64 位 NFC JNI、原厂 HAL 和两份厂商配置的核对。新入口不会刷机。
