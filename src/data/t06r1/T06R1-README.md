# A7R4A FW1.11 V8.1 五页悬浮菜单（测试包 · Windows 安装器 R1）

目标为 **ILCE-7RM4A / 固件 1.11**。本交付包为 `A7R4A-FW1.11-V81Overlay-test06-InstallerR1-20261223`，机身运行包仍为冻结 test06（`A7R4A-FW1.11-V81Overlay-test06-20261223`），package_id `2142f061b68cefdc`。
用户报告 test01 在 V04 首次触摸后崩溃重启，回滚后不再触发。test01 已停止交付。
用户报告 test02 已能首次触摸、召出三页菜单并切换原生触摸 ON/OFF，但第 2 页显示 E-202。
用户报告 test03 第 2 页显示 `E-202 RL`，指向 Backup 读取入口所属库检查失败。
用户报告 test04 安装成功，应用滤镜后 JPEG 有色偏，取景未变化，同名滤镜成片与 A9 不同。
test05 已由用户实机验收通过；本包机身运行包沿用 test05 的原装载链、菜单触摸、27 款 R15NH 滤镜与 OFF 和 schema7 存储；Windows 安装器改为冻结的 InstallerR1 修订（见下节）。
**本包机身运行包为 test06 五页参数编辑测试包：在原三页上新增第 4 页 Tone 与第 5 页 Curve 调参。实机状态 NOT_RUN，不得说成已验收。**
**本包仅将 Windows 安装器替换为冻结的 InstallerR1 修订：只改电脑端读取机身原库与首个错误报告，不调整任何原件门限或安装协议；机身包、manifest、五页组件、R1 之外的运行与安装配套资料和 test06 逐字节一致。InstallerR1 尚待实机验证。** 取景未解决（已知取景限制）：用户实机确认滤镜从来只影响 JPEG 成片，不改变实时取景；本轮不修取景，实机以 JPEG 成片为准。
离线回放已覆盖入口绑定及无历史初始化，实际机身上的 LUT 就绪、历史恢复、参数提交与成片仍须验证。
首次触摸后的 LUT 初始化可能自动恢复既有历史及未完成事务，涉及三表写入，不能当成只读测试。

## Windows 安装器 R1（先确认机身状态）

用户现场反馈：运行原 T06 安装器报 `ILCE-7RM4A FW1.11 original libAK8975 identity mismatch`，无安装成功行；随后独立只读确认得到 `received_sha256=sha256=286e684899ecb2806373129c1bf78a7b9f0cd5c8738f4f36e2c63a6fb3abc05c`、`size=received_size=45428`、`stage complete`、`terminal CLOSED`、`transfer MATCH`、`EXIT=0`。以上是用户现场反馈，不能据此认定首次失败原因或已安装；test05 仍是唯一实机验收基线，本包实机状态 `NOT_RUN`。

R1 仅核对固定路径 `/usr/lib/libAK8975.so` 的实际长度与 SHA-256，按 3072 字节分 15 块读取并在电脑端校验整库，失败时报告阶段与首个分块错误；不再尝试其它机型的备用库，不掩盖首错。原库身份要求仍为 45428 字节与上述 SHA-256，未降低门限。

- **若原 T06 安装器已执行且装前状态未知**：先按下面“文件和机身检查”运行只读诊断，核对 `/etc/a6400-autoexec.so`、`/tmp/autoexec.sh`、`/tmp/a6400-film-boot-v15.tar`、`/etc/ld.so.preload` 及旧文件/冲突。若原 T06 已安装，先在**原 test06 解压目录**按 test06 文档执行 OFF Save（如可正常操作）、核对 JPEG，再用原 test06 安装器 `--rollback --no-auto-driver` 卸载，核对退出码 0 与 `V3_CLITE_ROLLBACK_OK`，关机取电池 10 秒重启并确认原生功能正常。若已卸载并完成断电重启，无需重复卸载。若状态不明、见旧文件/冲突/异常或无法确认 JPEG 恢复，立即停止，不要覆盖安装、不要反复重试。
- **若仍安装 test05**：按下方“从 test05 切换”执行；原 test05 目录卸载完成并断电重启后再进入本包。
- 只使用本 R1 目录，不要混放原 test06/旧版 EXE、启动文件或预制库。

安装失败时保留完整控制台并记录第一条错误；不要重复安装。若已出现 `Uploading` 或后续校验失败，另按实际停下的位置处理并参照[恢复说明](恢复说明.md)。

| 提示 | 位置 |
| --- | --- |
| `AK size` 或 `AK sha256` | 读取原库长度或机身端摘要；framing 表示无法唯一解析，mismatch 表示与预期不符。 |
| `AK chunk=N` | 第 N 个分块，编号 0–14；保留后面的错误原因（length/framing/base64/command/no_rc）。 |
| `AK transfer sha256 mismatch` | 电脑收到整库后的校验未通过。 |
| `AK stub rejected` 或 `AK patch rejected` | 已通过读库步骤，在本地组装阶段被拒绝。 |

以上错误均位于本次安装文件上传之前。若已出现 `Uploading` 或后续校验失败，则另按实际停下的位置处理，不套用上述判断。

## 从 test05 切换

仅在 test05 运行正常且无报错时，先在第 2 页选择 OFF 并 Save，确认状态，再拍摄 JPEG 确认成片恢复原厂基线（不能只看实时取景或预览，已知取景不随滤镜变化）。
如有异常或无法确认 JPEG 恢复，立即停止换包，不要点 Save 或强制切回 OFF。
确认正常后，在原 test05 解压目录用原安装器执行 `--rollback --no-auto-driver`，核对退出码 0 和
`V3_CLITE_ROLLBACK_OK`，关机取电池 10 秒，重启确认原生功能正常，再执行本包安装前诊断。
test05 与 test06 都使用 schema7，配置字段布局不变，参数银行保留；因正常退出 test05 前已按本说明先选择 OFF 并 Save，换入 test06 后应先看到最后保存的 OFF，再重新选择原滤镜并 Save 核对原参数，无需手工迁移。
旧 schema6 仍仅用于识别和恢复，只有显式 Save 成功后才升级到 schema7。
旧版处于 E-202 或其他异常时，不要点 Save 或强制切回 OFF。
若仍安装 test04、test03 或 test02，使用对应原目录及其原安装器执行同样的卸载检查。
不得覆盖安装，也不要手工删除禁用标记。卸载失败、成功标志缺失或重启异常时停止换包。

## 内容与预期行为

- 五页悬浮菜单：第 1 页快门声页（仅按键接口：声音显示不可用），第 2 页滤镜选择/Save/Cancel，
  第 3 页已保存参数只读显示，第 4 页 Tone 调参，第 5 页 Curve 调参。Landscape 640×480 原生 Widget 层，
  60 秒自动关闭，Previous/Next 五页循环。
- 第 4 页 `Tone`（4/5）5 行：`Contrast`、`Highlights`、`Shadows`、`Fade`、`Saturation`。
  第 5 页 `Curve`（5/5）5 行：`Black`、`Shadow`、`Mid`、`Highlight`、`White`。
  每行有 `-` / 数值 / `+`；按一次 `+` 或 `-` 只变化一档。
  基础范围 `Fade 0..9`、其余 `-9..9`；按 D14 复核，曲线端点收紧为 `Black 0..9`、`White -9..0`
  （`Shadow`/`Mid`/`Highlight` 仍为 `-9..9`）。到边界后继续点不会越界。
- 仅已保存的非 OFF 外观可编辑；已保存 OFF 时两页显示 `--` 和 `Filter OFF - inactive`，按钮不生效。
  参数不可用或 LUT 故障时显示对应状态并禁止编辑，不盲试写入。
- 第 4、5 页共用同一份暂存值；在第 2 页另选了未保存的滤镜时，必须先 Save 或 Cancel 该滤镜选择，
  否则第 4、5 页显示 `Save or Cancel filter first` 且不能编辑。
  编辑后状态显示 `Edited - Save or Cancel`；在第 4 或第 5 页点一次 `Save` 会合并提交两页暂存值（一次存档）。
  `Cancel`、`Close`、MENU+AEL 关闭或 60 秒超时都会丢弃未保存的暂存值；第 3 页始终只显示已保存值。
- 滤镜后端：复用 A7R4A R15 直接 LUT 与 FW1.11 原生三表（`0x30004/5/6`）事务；`r4a_lut_owner`
  在 FW1.11 原生 `libbackup.so` / 三表引擎上运行。沿用 A9 菜单顺序和稳定 ID，OFF 为 0。
  顺序为 0、19、20、1、2、3、21、22、23、4–18、24–27。历史拟合报告的 10–18 和 24–27 部分名称
  与 A9 菜单不同，按 A9 实际选择映射到 refits[id-1]，未按旧报告重排。
- 表 0/2 使用 A9 表 0，表 1 使用 A9 表 1，均保留有符号 8 位，尾部 65 字节保留本机原值。
  默认零调参下，FW1.11 原厂代码先按有符号字节缩放，再打包低 7 位。默认调参下 1–8 档离线对照均为零差异。
  非零调参由现有引擎公式生成；测试强制重建，不能证明取景已刷新，也不保证实拍与 A9 等色。
- 旧 schema6 仅用于识别和恢复。选择、Cancel、翻页和首触不升级，显式 Save 成功后升级到 schema7，
  包括同 ID 和 OFF。新建记录使用 schema7；test06 不新增存储字段，保持 test05 schema7 兼容。
  旧版不能直接读取新版配置，禁止手删配置或直接降级。卸载不恢复色表。
- 菜单触控：沿用 V8 的 MTF2 原生 MENU 触控分派（`Native MENU touch: ON/OFF` 开关）。
  MTF2 的 23 个偏移、10 组指纹、2 个虚表以及全部布局/步长常量（`0x186ac`、`0x166b4`、
  `0x9350`/`0x1118`、`0x64c`/`0x1070`/`0x36a8`、`0x5c04`/`0x60d8`、`0x21`）均已按 FW1.11
  原件的实际指令核对（`tests/check_fw111_mtf2_profile.py`、`tests/check_fw111_mtf2_layout.py`）。
- 装载链：`/etc/ld.so.preload` → `/etc/a6400-autoexec.so`（由机身原 `/usr/lib/libAK8975.so` + 624 B
  构造器 stub 现场生成）→ `/tmp/autoexec.sh`（RAM 展开）→ `r4a-v81-overlay` guard（ptrace 写
  `libObj.so` 的 0x625ee8 自然触摸释放钩子）→ 首次自然触摸释放时 `dlopen` 组件并 attach。
- 装载与脚本按 FW1.11 原件离线核对（原厂库 SHA、hook 字节、表布局、交叉编译）；payload/hook
  跳转链与 624 B preload 构造器 stub 另经 Unicorn 离线执行仿真（`tests/check_fw111_payload_emulation.py`）；
  **尚未实机验证**任何一步（包括 ptrace、/tmp_bt 挂载、自然释放时序与 attach 结果）。

## 文件

- `a6400_win_deploy.exe`：已针对 A7R4A FW1.11 适配的安装/诊断/卸载入口，**本包使用冻结的 InstallerR1 修订**（SHA-256 `0aa4e6db5b1ee94c8f0ee247405d845a71cc00cb5d82662431ef8ce25aa266c3`，20,849,337 字节；原 test06/test05 安装器 SHA-256 `fa8d9579f0cd4877224b56c946740b2e24fb9ef875f2423306841f678ee3fe46` 仅作历史标识；文件名、界面文字与 `V4.1-SLEM-hany` 等为上游遗留字符串，正式身份以本包 manifest 的 package_id 为准）。编译方式与原件差异见 `修订依据/`。
- `wdi-simple.exe`、`libusb0.dll`：Windows libusb-win32 驱动安装辅助（仅在未加 `--no-auto-driver` 时使用）。
- `hook-stub.bin`：624 B ARM 构造器 stub（与机身原 libAK8975.so 现场合成为 `/etc/a6400-autoexec.so`）。
- `local-boot-package/`：`manifest.json`、`bootstrap-local.sh`（→ `/tmp/autoexec.sh`）、
  `persistent/a6400-film-boot-v15.tar`（RAM 运行包；名字 `a6400-*` 为安装器固定名）。
- `原件身份.json`、`离线交付清单.json`、`SHA256SUMS.txt`、`验收记录.csv`。
- `修订依据/`：InstallerR1 的 `ADAPTATION.diff`、`BUILD_REPORT.json`、`reader.inc`、test06 离线验证与差异审计（冻结来源记录，不是额外运行载荷）。
- `恢复说明.md`、`测试验收方案.md`、`工程源码/`。

包内成分（RAM 包 `a6400-film-boot-v15.tar` 成员）：

| 成员 | 字节 | SHA-256 |
|---|---:|---|
| `prepare.sh` | 3160 | `2ec7da2e874ea9dcc0192ec3aabd39eea2c0d01ec8057ae2f43701d012d3d857` |
| `r4a-check-persist.req` | 516 | `46e9e7fb139a4995a5d65ca08a8ffb77bb2407109288ac4578ba3406d34e6640` |
| `r4a-install-persist.req` | 516 | `f2bd6b08d4b0bec43e6713e296515abb4b8609df90bf324cecfc2d6a02959d79` |
| `r4a-remove-persist.req` | 516 | `0e9abd586e8096b883f170c6176e0c4a7ce07460b538c7efbadd705da1f0e014` |
| `r4a-v81-overlay-guard.elf` | 68360 | `08e869c0cea85ad1d88b8437f276231ffaf071fe431d6554049fc513dbad3b28` |
| `r4a-v81-overlay.so` | 503732 | `062135a15bc63772082562c794f53254bcb47fb5b6728f200bf6118a5c17978c` |
| `runtime-start.sh` | 6463 | `84669d847855dd99c59f53c3cce8c09fa8d170651de99e8f2a01dfebe4d1e2d8` |

组件：`r4a-v81-overlay.so`（即工作区 `r4a-v81-overlay-component.so`，sha256 `062135a15bc63772082562c794f53254bcb47fb5b6728f200bf6118a5c17978c`）。
Guard：`r4a-v81-overlay-guard.elf`，sha256 `08e869c0cea85ad1d88b8437f276231ffaf071fe431d6554049fc513dbad3b28`。

## 上机前准备（仅检查电脑与相机状态）

在新目录完整解压 `A7R4A-FW1.11-V81Overlay-test06-InstallerR1-20261223.zip`；建议使用尚不存在的短路径 `F:\固件\T06R1`。若该位置已有任何内容，禁止覆盖，改用新的空目录。
先核对摘要：

```powershell
$testRoot = (Get-Location).Path
$sumRows = Get-Content -LiteralPath '.\SHA256SUMS.txt' -Encoding UTF8
foreach ($sumRow in $sumRows) {
    if ($sumRow -notmatch '^([0-9a-f]{64})  (.+)$') { throw "无效摘要行：$sumRow" }
    $expectedSum = $Matches[1]
    $testFile = Join-Path $testRoot $Matches[2]
    if ((Get-FileHash -LiteralPath $testFile -Algorithm SHA256).Hash.ToLowerInvariant() -ne $expectedSum) { throw "摘要不符：$testFile" }
}
if ((Get-ChildItem -LiteralPath $testRoot -File -Recurse).Count -ne ($sumRows.Count + 1)) { throw '数量不符：重新解压到新目录' }
'FW111_V81_PKG_FILES_PASS'
```

1. 在相机系统信息确认型号 **ILCE-7RM4A**、固件 **1.11**；记录原生菜单、触控、拍摄与色彩基线。
2. 先完整保存/确认本台原始备份：
   `F:\固件\sessions\ff01_backups\ff01_backup_ILCE-7RM4A_1.11_20261207_130609`
   （manifest sha256 `d07bc18c3167e43f32359b35a482400ec00f1b1409208663e81f9d92720be7b9`）。安装沿用文件级部署，不整分区刷写，也不自动恢复整分区。
   安装器会写入启动文件，运行期间还可能写入 `/setting` 配置和 Backup 外观表。
3. 需要相机 **大容量存储模式**、USB **多重 LUN**、**蓝牙开**、飞行模式关、**触控开**；
   Windows 需可用的 libusb-win32 驱动（可加 `--no-auto-driver` 跳过自动装驱动）。
   使用前不要同时运行其它相机工具。
4. 安装前先运行只读诊断，报告保存到解压目录外。安装器会临时开启服务终端，结束时尝试关闭。

```powershell
.\a6400_win_deploy.exe --diag --no-auto-driver --diag-out ..\A7R4A-FW1.11-V81Overlay-test06-InstallerR1-20261223-T06R1-before.txt
if ($LASTEXITCODE -ne 0) { throw '诊断失败：停止并保存输出' }
```

确认整个诊断退出码为 0，控制台出现 `V3_CLITE_DIAG_OK saved=`，且报告完整可读。逐项核对以下内容。

- `PRELOAD` 显示 `/etc/ld.so.preload` 为空或明确不存在。安装器会整行覆盖此文件，不合并其它插件条目。
- `FILES`、`SHA256` 应能确认 `/etc/a6400-autoexec.so`、`/tmp/autoexec.sh`、
  `/tmp/a6400-film-boot-v15.tar` 不存在。结合 `/tmp/a6400-*` 与 `TMP_BT_LS` 清单排查旧插件和冲突。
  目标不存在时，`FILES` 和 `SHA256` 子命令可以返回非零，例如 `rc=1` 并显示
  `No such file or directory`。逐条核对原因，不能把权限错误、通信失败或输出缺失当成文件不存在。
- **诊断未覆盖** `/tmp/disable_hook`、`/mnt/disable_hook`、`/mnt/disable.txt`。
  未显示这些路径不能证明它们不存在。请结合自己此前禁用插件的操作记录判断，并将未采集项记为“诊断未覆盖”。
  安装步骤会删除 `/tmp/disable_hook`。若已知或怀疑人为禁用、发现冲突、报告不完整或状态无法解释，
  立即停止，不安装，也不要自行移除禁用标记或其它用户设置。

## 安装（一次）

相机在正常大容量存储模式连 USB 后运行：

```powershell
.\a6400_win_deploy.exe --no-auto-driver
$installExit = $LASTEXITCODE
"INSTALL_EXIT=$installExit"
if ($installExit -ne 0) { throw '安装失败：保留输出并停止，不重复安装' }
```

安装器必须输出 `V3_CLITE_DEPLOY_OK package=2142f061b68cefdc version=V4.1-SLEM-hany`，
且 PowerShell 显示 `INSTALL_EXIT=0`。只看到上传进度或窗口消失不能判定成功。
安装成功行及文件回读仅说明安装步骤完成。冷启动、首次触摸、菜单、滤镜调参与拍摄仍须分别验收。
（`version=V4.1-SLEM-hany` 为上游遗留字符串，与本包功能无关。）

安装器使用以下文件路径。安装文件核验不涵盖首次装载后的 LUT 初始化、历史恢复、参数提交或拍摄结果。

| 设备路径 | 内容 |
|---|---|
| `/etc/a6400-autoexec.so` | 机身原 `/usr/lib/libAK8975.so` + 624 B stub 现场合成（sha 随相机原文件固定） |
| `/tmp/autoexec.sh` | `local-boot-package/bootstrap-local.sh`（sha `a3fe542165c968f2797288d0fb24a4ccecba10fe8dd52afa09029e3de1d3d73e`） |
| `/tmp/a6400-film-boot-v15.tar` | RAM 运行包（593920 B，sha `79080a52f631e0cf26703f05db693a4cca4eba45902320fdd09c7b76d817cb03`） |
| `/etc/ld.so.preload` | 单行 `/etc/a6400-autoexec.so` |

## 首次启动与使用

1. 安装完成后拔 USB。保持**蓝牙开**、**触控开**。正常关机，取出电池等 10 秒，再装回开机。
2. 开机后等待系统进入取景 HUD（给 RAM 展开与 guard 安装留出时间，约 5–10 秒）。
3. **在屏幕上做一次自然触摸并松开**（任意非按钮区域即可）。这一步触发一次性装载：
   guard 写入的触摸释放钩子在该次松手时 `dlopen` 组件并 attach，之后悬浮层常驻。
   - 若未出现预期，不必反复重启；先记录现象（见测试验收方案）。
4. 按住 **MENU + AEL** 约 1–2 秒召出悬浮层；`Previous`/`Next` 翻五页；
   `Close` 或 60 秒倒计时结束自动关闭。
5. 五页内容：
   - 第 1 页 `Shutter Sound | 1/5`：`Sound unavailable`、`Native MENU touch: ON/OFF`（点击切换）、
     `Previous`/`Next`、`Close in Ns`/`Close`。
   - 第 2 页 `LUT Filter | 2/5`：`Filter: <名称> >`（点击循环选择）、状态行、`Save`、`Cancel`。
     选择与 Cancel 不提交所选外观，Save 只提交本次滤镜选择。
     首次初始化仍可能根据既有 LUT 历史或中断日志自动恢复三表，即使本次没有点 Save。
   - 第 3 页（只读参数）：显示已保存外观及参数（`Contrast`、`Highlights`、`Shadows`、`Fade`、
     `Saturation` 与 `Curve Black`、`Curve Shadow`、`Curve Mid`、`Curve Hi`、`Curve White` 共 10 项；
     其余显示 `unavailable`；已保存为 OFF 时显示 `Filter OFF; parameters inactive`）。
     本页只看已保存值，不显示第 4/5 页未保存的暂存修改。
   - 第 4 页 `Tone`（4/5）：5 行 `Contrast`/`Highlights`/`Shadows`/`Fade`/`Saturation`，每行 `-`/数值/`+`。
     仅已保存非 OFF 可调，按一次 `+`/`-` 变化一档；状态行区分 `Saved - use -/+ to edit`、
     `Edited - Save or Cancel`、`Save failed E-xxx` 等。已保存 OFF 显示 `--` 且不可编辑。
   - 第 5 页 `Curve`（5/5）：5 行 `Black`/`Shadow`/`Mid`/`Highlight`/`White`，操作同第 4 页。
     第 4/5 页共用同一份暂存值；两页中任一处点一次 `Save` 合并提交，`Cancel`、`Close`、
     菜单关闭或 60 秒超时丢弃暂存。第 2 页若已选未保存滤镜，须先 Save 或 Cancel，
     第 4/5 页会显示 `Save or Cancel filter first` 并禁止编辑。
6. 本包保留完整 LUT 历史恢复。首次触摸即可能触发写表，不能以未点 Save 判断没有写入。
   记录首次触摸有无重启、MENU+AEL 五页内容及第 2 页完整状态行。
   只有第 2 页显示真实 Filter 名称且无错误，才可按 V07 选择 Filter 并点 Cancel。
   V04–V09 全部通过后才执行滤镜 Save、取景与成片测试；第 4/5 页调参按 V13 起在已保存非 OFF 外观上进行。
   若出现 `LUT unavailable`、E 码、未知状态或其他异常，拍照记录并立即停止，
   不要点 Save 或强制切回 OFF。

## 卸载 / 回退

正常卸载前先在第 2 页选择 OFF 并点 Save，确认状态，并拍摄 JPEG 确认成片恢复基线（已知取景不随滤镜变化，不能只看取景）。卸载不会恢复外观表。
若已出现崩溃或触摸异常，不要为保存 OFF 反复触发故障，按《恢复说明.md》处理。

相机正常且大容量存储可连时：

```powershell
.\a6400_win_deploy.exe --rollback --no-auto-driver
$rb = $LASTEXITCODE
"ROLLBACK_EXIT=$rb"
if ($rb -ne 0) { throw '卸载失败：保留输出并停止' }
```

应退出 0 并输出 `V3_CLITE_ROLLBACK_OK`。它删除 `/etc/a6400-autoexec.so`、`/tmp/autoexec.sh`、
`/tmp/a6400-film-boot-v15.tar`，并从 `/etc/ld.so.preload` 移除本 hook 行（为空则删除该文件），
同时按安装器列举的路径清理旧辅助文件和指定的 `.pre-v3c-backup` 备份，详见《恢复说明.md》。
**不会**还原任意安装前快照，也不会改变已写入的相机外观表值（需在机身内改回/关闭滤镜）。
之后关机、取电池 10 秒、重启并验证原厂功能与 JPEG 色彩基线。

## 已知边界（必须先读）

- 本包机身运行包冻结为 test06（Windows 安装器为 InstallerR1），所有实机项均为 NOT_RUN；test05 的用户实机验收不能代替本包验收。离线检查涵盖静态身份、
  交叉编译、脚本与包的哈希一致性（见 `工程源码/` 与 `离线交付清单.json`）。
- 本包仅将 Windows 安装器替换为冻结 InstallerR1；机身运行包、manifest、五页组件及非安装器配套资料均与 test06 相同。R1 经离线模拟终端验证（17 个拒绝用例、首错保留、旧版错误掩盖对照），未执行 EXE、未直接访问设备；用户现场反馈仅原样记录，不能据此认定首次失败原因或已安装状态；本包实机状态仍为 `NOT_RUN`。
- 已知取景限制（未解决）：用户实机确认滤镜只影响 JPEG 成片，实时取景不随滤镜变化；实机必须核对 JPEG，
  不要把取景未变化当作本包新增失败，也不能把取景变化当作通过依据。
- MTF2 布局常量已按 FW1.11 原件指令逐项核对（见上）；但「静态核对通过」不等于实机触控时序与
  命中表现已验证，V21 仍需按实际屏幕结果记录。悬浮层自身的触摸（第 4/5 页 `+`/`-`、按钮/翻页/关闭）
  由本组件自带布局与适配逻辑处理，需按 V13 起实测命中与单步范围。
- 装载链（preload hook 构造器 → bootstrap → guard → 自然释放 → attach）为 A9 V8.1 硬件验收流程的
  FW1.11 重绑定。test02 首触及菜单成功、test03 出现 E-202 RL 均来自用户反馈。
  test04 的安装反馈不能代替 test05 的实机验收；test05 已验收不能代替 test06 的实机验收。
- 首次启动前的 `/etc/ld.so.preload` 必须没有其它插件；本安装器整行覆盖该文件。
- 若出现黑屏、反复重启、触摸失灵或异常，停止测试并按 `恢复说明.md` 操作，不要反复重启试 guard。
