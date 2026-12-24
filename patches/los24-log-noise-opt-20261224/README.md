# SM-G9750 运行态第二阶段日志降噪优化（`los24-log-noise-opt-20261224`）

适用于骁龙版 **SM-G9750 / beyond2qlte**，基于 [2026-12-22 固定清单](../../manifests/lineage24-telephony-20261222-pinned.xml)，可叠加在[运行态第一阶段优化](../los24-runtime-opt-20261223/README.md)（或[免提修复版](../los24-speaker-20261222/README.md)）之上。本目录仅收敛高频无害轮询与 4.14 内核缺失统计节点的重复报错，保留全部真实故障、计数与权限错误告警，不伪造任何统计数据。

## 改动与范围

1. **4.14 内核高频状态日志降级**（[kernel-samsung-sm8150-common.patch](kernel-samsung-sm8150-common.patch)）
   - `drivers/soc/qcom/watchdog_v2.c`（`pet_watchdog`）：将 `CONFIG_SEC_DEBUG` 下每约 9.6 秒正常喂狗输出的 `pr_err("[pet_watchdog] ...")` 降为 `pr_debug`，保留 `sec_debug_save_last_pet()`、`last_count` 更新及真实 bark/bite 中断告警，消除每小时约 375 条伪 `KERN_ERR` 输出。
   - `drivers/muic/max77705-muic.c`（`max77705_muic_print_reg_log`）：将 60 秒/唤醒例行寄存器轮询日志降为 `pr_debug`；对 `fail to read uiadc(...)` 计数行，仅当 `irq_fail_count` 中任意一项非零时保留 `pr_info` 告警，全零健康状态下改为 `pr_debug`，保留关机快照与中断处理日志不变。
   - `drivers/fingerprint/qbt2000_common.c`（`qbt2000_work_func_debug`）：将屏下指纹 10 秒例行调试定时器的健康状态行降为 `pr_debug`（在定义 `QBT2000_AVOID_NOISE` 且存在 I2C 错误计数时仍输出 `pr_info`），避免快速冲刷 `dmesg` 环形缓冲区。

2. **4.14 内核缺失 dmabuf BPF / sysfs 统计节点探测收敛**（[system-memory-libmeminfo.patch](system-memory-libmeminfo.patch)）
   - **根因**：`system_server` 周期调用 `android::dmabufinfo::GetDmabufPerBufferStats` 时，依次尝试读取 `/sys/fs/bpf/dmabuf/prog_dmabufIter_iter_dmabuf`（6.x BPF 迭代器）和 `/sys/kernel/dmabuf/buffers`（5.4+ `CONFIG_DMABUF_SYSFS_STATS`）。4.14 内核两项节点均不存在（`ENOENT`），原代码每次调用均连打两条 `E/system_server` 错误日志。
   - **处理**：在 `dmabuf_bpf_stats.cpp` 与 `dmabuf_sysfs_stats.cpp` 中，仅当默认路径打开失败且 `errno == ENOENT` 时，通过无锁 `std::atomic<bool>` 在每进程首次探测时输出一次 `PLOG(INFO)` 并返回 `false`，后续 `ENOENT` 静默返回 `false`；对于 `EACCES`（SELinux 拒绝）、`EMFILE`、非默认测试路径或内容解析错误，仍每次输出 `PLOG(ERROR)` / `LOG(ERROR)`。

## 应用与离线验证

[索引](source-index.json)记录固定清单、项目 HEAD、补丁与目标文件应用前后的 SHA-256。在独立源码树 `$ANDROID_TOP` 中执行：

```bash
set -eu
PATCH_DIR=$PWD
python3 -B "$PATCH_DIR/tests/check-phase2.py" "$ANDROID_TOP"

git -C "$ANDROID_TOP/kernel/samsung/sm8150-common" apply --whitespace=error --check "$PATCH_DIR/kernel-samsung-sm8150-common.patch"
git -C "$ANDROID_TOP/system/memory/libmeminfo" apply --whitespace=error --check "$PATCH_DIR/system-memory-libmeminfo.patch"

git -C "$ANDROID_TOP/kernel/samsung/sm8150-common" apply --whitespace=error "$PATCH_DIR/kernel-samsung-sm8150-common.patch"
git -C "$ANDROID_TOP/system/memory/libmeminfo" apply --whitespace=error "$PATCH_DIR/system-memory-libmeminfo.patch"
```

### 离线测试覆盖

`python3 -B tests/check-phase2.py <基线源码目录>` 执行以下检查：
- 校验两份补丁的正向应用、重复应用拒绝及反向无损还原；
- 提取 `pet_watchdog`、`max77705_muic_print_reg_log`、`qbt2000_work_func_debug` 实际函数体，以内核 `gnu89` 标准（`gcc -std=gnu89 -Wall -Wextra -Werror -Wdeclaration-after-statement`）编译并验证健康路径零 `ERR`/`INFO` 输出、故障计数非零时正常触发 `INFO` 告警；
- 使用 `g++ -std=c++20 -Wall -Wextra -Werror` 原生编译打补丁后的 `dmabuf_bpf_stats.cpp`、`dmabuf_sysfs_stats.cpp` 与 `dmabuf_per_buffer_stats.cpp`，验证连续 10 次 `ENOENT` 调用仅首次输出 `INFO` 且 `ERROR` 为 0，同时验证 `EACCES` 权限拒绝、自定义测试路径和有效 sysfs 目录解析不受影响。

## 后续整编注意事项

- 本补丁修改了内核驱动源码，整编后 `boot.img` / `vmlinux` 哈希会更新（`4.14.190-kk-build` 版本号、`CONFIG_MODULE_SIG_FORCE=y`、BBR/fq/deadline 与 cgroup freezer 符号保持不变）。
- 实机升级后核对：`dmesg` 与 `logcat -b kernel` 不再每 10 秒刷 `[pet_watchdog]`、`fps_qbt2000_work_func_debug` 和零计数的 `max77705_muic_print_reg_log`；`logcat` 中 `system_server` 仅启动早期出现单次 `Dmabuf ... unavailable` 的 `INFO` 记录，运行期不再重复出现 `Unable to access /sys/fs/bpf/dmabuf/...` 与 `/sys/kernel/dmabuf/buffers` 的 `ERROR` 日志。
