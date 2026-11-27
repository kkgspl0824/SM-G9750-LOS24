# LOS24 Display Color Modes Patch (`los24-color-modes-20261127`)

本目录保存基于 [los24-power-opt-20261127](../los24-power-opt-20261127/README.md) 的显示色彩模式（方案 A：Qualcomm QDCM + Android 原生色彩管理）增量补丁与索引，不含私钥、密码、设备序列号或个人数据。

## 文件清单

- [device-samsung-beyond2qlte.patch](device-samsung-beyond2qlte.patch)：新增 `overlay-product/frameworks/base/core/res/res/values/config.xml`，配置 `config_availableColorModes` 为 `[0, 1, 2, 3]`（对应“设置 → 显示 → 颜色”中的自然色、增强色、饱和色、自动调节）。
- [source-index.json](source-index.json)：基线信息、增量补丁校验值与产物哈希索引。

## 对应构建产物

- 目录：`artifacts/sm-g9750-lineage24-color-modes-20261127/`
- ROM：`lineage-24.0-20261127-UNOFFICIAL-beyond2qlte.zip`（1,833,220,048 字节，SHA-256 `4887873e554a67d57766750d94c499b6fdc438afea96898751eac60c3cfabb80`），构建参数 `BUILD_DATETIME=1795786560`、`BUILD_NUMBER=eng.user.los24.20261127.kk`。
