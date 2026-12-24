# SM-G9750 阶段 1～5 独立构建与封包

仅用于骁龙版 beyond2qlte，目标为 LineageOS 24.0 / Android 17 / 4.14.190-kk-build。此目录是增量工具。只读引用 2026-12-23 冻结包的固定源码、vendor 输入、签名材料和原版验收依据。原版入口仍用于复现 12 月 22 日免提版。新版截至 12 月 24 日仅做了本机离线测试，没有新 ROM。

## 准备

当前工程根目录已有完整材料时，从离线检查开始。换机时将两个归档及各自的同名 `.sha256` 放到受信任机器上的同一目录。只克隆 Git 会缺少原版私有输入和 19 个离线测试输入。原版含私钥，两个归档均按私有资料保管，权限 0600。用普通用户、新的空资料目录和另一个独立空工作区。先核对挂载点、可用空间及活动任务，按原包说明准备依赖。建议编译盘可用空间至少 500 GiB。绝对路径只用英文字母、数字、点、下划线、短横线及斜杠。

```bash
set -eu
umask 077
old=SM-G9750-LOS24-VoLTE-speaker-20261223
new=SM-G9750-LOS24-phase5-20261224
sha256sum -c "$old.tar.zst.sha256"
sha256sum -c "$new.tar.zst.sha256"
mkdir g9750-inputs
mkdir g9750-inputs/rebuild
tar --zstd --no-same-owner -xpf "$old.tar.zst" -C g9750-inputs/rebuild
tar --zstd --no-same-owner -xpf "$new.tar.zst" -C g9750-inputs
cd g9750-inputs
```

## 离线检查

```bash
entry=rebuild/SM-G9750-LOS24-phase5-20261224/tools/rebuild.sh
bash "$entry" check
bash "$entry" offline
```

两条命令都不创建编译工作区。需要 Linux、Bash、Python 3、Git、GNU coreutils，重放还需要 g++、rustc 和可执行临时目录。检查原包、增量清单、补丁依赖、固定项目与额外输入。重放在临时目录运行原版校验和五阶段测试，对 11 个补丁执行正向、反向、再应用，核对两种音频状态、1,117 个源码文件、15 个删除项、两个相对链接、封包脚本和 vendor 清单。另用合成文件验证候选包检查与拒绝发布路径。离线重放覆盖涉及的文件，不执行 Repo 同步、Android 编译或 OTA 生成。

## 仅在获准整编后执行

```bash
work=/srv/android/g9750-phase5
SYNC_JOBS=6 BUILD_JOBS=16 bash "$entry" all "$work"
```

不指定阶段会报错。可用 `sync`、`restore`、`ims`、`speaker`、`package` 代替 `all`，按顺序执行到指定阶段。入口锁定工作区和资料版本，复用原包校验过的同步、基础恢复、双编译和核验代码。不要直接调用内部脚本或复用原服务器旧工作区。

- 还原原版通话源码并通过原版校验后，依次叠加五阶段。封包清单只在初始化时复制，后续保留增量。阶段 3 的触控、启动、空闲核优先和阶段 4 滑动保护各自独立，默认开启。阶段 5 的 `debug.beyondq.scroll_boost` 默认关闭。
- 通话版为 `1798084800 / eng.user.los24.20261224.ims`，免提增量版为 `1798088400 / eng.user.los24.20261224.phase5`。两次编译之间不得清理 `source/out`。保留原始模块签名和音频策略库哈希校验。
- 失败查看 `log/phases`、`log/<阶段>.log`、`log/<阶段>.status` 和 `stage/pending-release.path`。完整步骤可在原路径重跑入口。还原或打补丁中断、工作区状态不明时保留现场并换新目录。不要移动引用中的资料、改写成功标记、覆盖输出或放宽校验。

## 审核与本地发布

封包完成后停在 `$work/candidate/`。核查 vendor 回读、AVB、内核、IMS、免提、VINTF、签名、Recovery 和 OTA 的 system/vendor 全块重建。核对 `SHA256SUMS` 及 `ota-verification.json`。预期 OTA 写 Recovery，不清数据，不写 vbmeta。

原版比较器仍按冻结的 10,326 项运行文件和镜像比较。新版必须生成完整的 `payload-comparison.json`，原版比较器报告有差异且无文件增删，关键变更和构建时间戳正确，才可进入候选区。逐项解释全部差异，保留原始报告。发现未知差异立即停下排查。不得修改原包、旧基准或用当前输出自行建立验收基准。

仅在审核通过后，使用**审核时留存**的 `review.json` SHA-256。该清单覆盖候选目录的文件、日志及报告。发布命令复核清单和审核摘要，成功后仅将候选目录移为同一工作区的 `release/`。不会上传、刷机或触碰旧版成品。

```bash
bash "$entry" publish "$work" "${REVIEWED_SHA256:?请填入审核时确认的摘要}"
```
