# SM-G9750 免提切换修复

适用于 [2026-12-22 清单](../../manifests/lineage24-telephony-20261222-pinned.xml) 的 frameworks/av，提交 `a4cbc7eac824fcf845a8115d23b76807e94fa8d3`。在已接入 IMS 和常见运营商配置的版本上应用。补丁仅改变 AudioPolicyManager::setDevicesRoleForStrategy 中的通话路由顺序。

## 原因与范围

实机日志显示，打开免提时 Android 先下发麦克风路由，三星 HAL 在处理录音路径时按旧输出选择了听筒。约 0.45 秒后，主播放路径才切到扬声器，voip-call 未随之重选。切回听筒时观察到相反的错位。

对 ro.product.system.device 为 beyond2qlte、MODE_IN_COMMUNICATION、首选单个内置听筒或扬声器的通话策略，先提交播放路由，再更新麦克风。沿用原有触摸音延时和音量重算。蓝牙 SCO、外接输出、普通 MODE_IN_CALL 和其他设备保留原逻辑。此范围也包括使用相同路由的网络通话应用。

## 验证

在 frameworks/av 根目录，用此补丁目录的绝对路径设置 PATCH_DIR。先核实干净工作树和版本，然后运行以下命令。

```sh
file=services/audiopolicy/managerdefault/AudioPolicyManager.cpp
python3 "$PATCH_DIR/check-routing.py" "$file" --original
git apply --check "$PATCH_DIR/frameworks-av.patch"
git apply "$PATCH_DIR/frameworks-av.patch"
python3 "$PATCH_DIR/check-routing.py" "$file"
```

测试提取实际方法并模拟厂商 HAL 在采集路径切换时读取当前输出。原版五次交替切换均滞后一步，修复版五次均符合请求，两版各通过 15 项对照检查。服务器使用该产品的 ARM64 Clang、CFI 和 LTO 参数编译修改后的文件通过。

## 实机验证（2026-12-23）

手机构建时间戳为 `1797931695`，音频策略库 SHA-256 与[成品索引](source-index.json)一致。联通 VoLTE 通话中，打开免提后声音从扬声器输出，约 8 秒后手动关闭，声音恢复至听筒。两次切换均先更新主播放路径，再切换麦克风，未出现自动切回。通话结束后恢复 `MODE_NORMAL`。对端收音、回声和蓝牙通话未单独验证。
