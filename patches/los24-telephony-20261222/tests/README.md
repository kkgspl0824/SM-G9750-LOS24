# 本机运行信号与运营商测试

使用 JUnit 4.13.2、Mockito 5.20.0、Robolectric 4.18.1、API 37 的 android-all 及其依赖。用 `TEST_CP` 指向这些依赖的类路径，`ANDROID_TOP` 指向已应用补丁的源码树。仅在单独编译 CarrierConfig 的 XML 解析器时使用本目录的测试桩，不要加入 ROM。测试从本目录运行。

仅应用联通补丁时不设置 `OVERLAY_APK`。叠加多运营商配置后，设置 `OVERLAY_APK` 和 `PLATFORM_APK`，分别指向该版本的 CarrierConfig 资源覆盖 APK 和原系统 CarrierConfig.apk。编译覆盖时保留 MNC 前导零。以下命令每次创建新的临时类目录，两个配置阶段分别运行。

```bash
set -eu
classes=$(mktemp -d)
phone="$ANDROID_TOP/frameworks/opt/telephony/src/java/com/android/internal/telephony"
carrier="$ANDROID_TOP/packages/apps/CarrierConfig/src/com/android/carrierconfig"
if [ -n "${OVERLAY_APK:-}" ]; then
    test_class=CommonCarrierConfigTest
    source="../../los24-carriers-20261222/tests/$test_class.java"
    opts=("-Dcarrier.overlay.apk=$OVERLAY_APK" "-Dcarrier.platform.apk=${PLATFORM_APK:?}")
else
    test_class=UnicomConfigTest
    source="$test_class.java"
    opts=("-Dcarrier.overlay=$ANDROID_TOP/device/samsung/beyond2qlte/overlay-product/packages/apps/CarrierConfig/res/xml/vendor.xml")
fi
javac -proc:none --release 17 -cp "$TEST_CP" -d "$classes" \
    "$phone"/{LteSignalFallback,SignalStrengthController}.java
javac -proc:none --release 17 -cp "$classes:$TEST_CP" -d "$classes" \
    stubs/*.java "$carrier/DefaultCarrierConfigService.java" LteSignalFallbackTest.java "$source"
java "${opts[@]}" -cp "$classes:$TEST_CP" org.junit.runner.JUnitCore \
    com.android.internal.telephony.LteSignalFallbackTest "com.android.carrierconfig.$test_class"
```
