# A7R4A FW1.11 V8.1 六页悬浮菜单 + Addon 兼容修复测试包（test09-Compat）

目标为 **ILCE-7RM4A / 固件 1.11**。本包为 `A7R4A-FW1.11-V81Overlay-test09-Compat-20261225`，package_id `e6a3fd83037ad321`。
历史：test01 因首次触摸崩溃停止交付；test02/03/04 的现场现象保留在各历史记录中；test05（三页版）与 T06R1（五页版，机身运行包 test06，新增第 4 页 Tone、第 5 页 Curve 参数编辑）已由用户实机验收通过；原 test06 未修订安装器未安装成功，不记为验收。test07 系列新增第 1 页手动 Addon 加载入口（test07-AsyncLoader 为 A7R3 式异步 worker 线程模型）；用户报告 test07-AsyncLoader 首次 `Load Addon` 后 Tab7 可显示，但在 Tab7 打开 LUT 内核模块后随即崩溃并重启、之后反复 `Load Addon` 崩溃（根因未定案，无现场日志）。test08 在 test07-AsyncLoader 基础上默认禁用注入的 LUT 内核模块（`fl4.ko`）、移除持久化诊断写入并让注入自检失败时 fail-closed。**本包 test09 以 `compat_t07r3` 兼容性修复候选为基础（T07R3 overlay + rev2/main 注入源），不沿用 test08 的整项禁用策略，而是应用 26 项应用层修复（见下），并新增第 6 页 `Addon Debug`。** 用户另报告 T07R2/T07R3 在断电后再次点击 `Load Addon` 即崩溃、未见 Tab7；T07R2 复刷后出现的 `Lut unavailable` E 码属 E-3 搁置项，本包未针对其修改。**本包实机状态 NOT_RUN，不得说成已验收。**
取景未解决（已知取景限制）：用户实机确认滤镜只影响 JPEG 成片，实时取景不随滤镜变化；本轮不修取景，实机以 JPEG 成片为准。
首次触摸后的 LUT 初始化可能自动恢复既有历史及未完成事务，涉及三表写入，不能当成只读测试。
本包安装器为 **InstallerR2**（同 test08：在已冻结的 InstallerR1 基础上仅把安装暂存 `/tmp_bt/v3c_up` 的 tmpfs 从 size=2048k 提高到 size=4096k；文件名、界面文字与 `V4.1-SLEM-hany` 等为上游遗留字符串，正式身份以本包 manifest 的 package_id 为准）。

## test09 兼容性修复内容（compat_t07r3，应用层）

- **注入侧（stage2）**：自检失败 fail-closed（拒绝核心库缺失、空集与不匹配，保留白平衡库可选性；失败写 `A7R4_SELFTEST_FAIL_NO_HOOK` 后停止安装任何 hook）；移除 `tab7_bc`（属性 `0x01070bff`）的 `Backup_write` 诊断写、内核日志清除与卡上备用内核模块路径；启动/选项解析统一为 17 键（`options.h`：`parse trigger syssnd mode preview refresh sdscan calib adf sel vol tabtext tabmgr tabroot tabplace tabpopup lut`），`lut` 只接受 0（`lut=1` 等非法值会被拒绝加载），未知/重复/越界/截断/超过 255 字节均拒绝。Stage2 持有 20 B `r4a_compat_v1` 记录（abi/phase/features/inhibit/epoch）与可选 44 B `r4a_debug_v1` 只读诊断记录。
- **加载器与状态**：外层加载器句柄与内层状态分离；首次打开悬浮层不做整文件摘要探测（界面显示 `Addon: verify on load`），点击后仍由后台 worker 验证（普通文件、精确 700,304 B 与内置 SHA-256）。加载器**只读** `/tmp_bt/a7r4_opts`：不存在时按内存默认文本继续，存在但非法则 `Addon: invalid options`（E-5）拒绝加载；**不再在磁盘创建该文件**。`pthread_create`/`pthread_detach` 经 `dlsym` 解析；detach 失败仅记录 `ADDON_DETACH_FAILED`。
- **触摸/输入与回放框**：输入不可用时不声明触摸就绪（`Touch -3`）；悬浮层打开期间抑制 Addon 菜单/手势/回放框并在退出时清旧队列；回放框修复 EXIF 方向缺省、双面底色还原、局部重绘、迟到回调与每个事件独立保存原处理函数；显示准备失败返回 -6、刷新准备失败 -7、缺少照片数据源 -8。
- **LUT 应用层**：只允许菜单显式开启；拒绝接管未知同名模块及从卡加载备用模块；要求 ABI 2、能力查询与 OFF 确认；状态查询只读，控制失败保留原参数，写入与退出互斥，退出失败停止拆除，关闭不卸载内核；扫描与提交分离（第二次 OFF 失败即中止本轮并保留旧选择/目录），包名/标签同步发布，修正 PF2 大小写目录拼接、空包选择行置灰（保留无包时先开引擎再刷新）；保留 7 款 ZPLOOK01 与 18 款 ZVLOOK01 包格式。**未改变内嵌 `fl4.ko` 原件，未消除 FL4 回滚异常。**
- **声音/卡目录**：目录扫描检查可读范围、路径分隔符与完整路径长度（完整路径最长 127 字节），不再访问声明范围之外的文件名。
- **第 6 页 Addon Debug**：见下。

## 六页悬浮菜单与 Addon 加载入口（test09 更新）

- 六页循环：第 1 页快门声（含 `Load Addon`、状态行、`Native MENU touch`）、第 2 页 `LUT Filter`、第 3 页已保存参数只读、第 4 页 `Tone`、第 5 页 `Curve`、第 6 页 `Addon Debug`。标题 `1/6`…`6/6`；第 1 页按 `Previous` 或第 5 页按 `Next` 进入第 6 页；`Close`、MENU+AEL、60 秒超时行为不变。
- 第 6 页 `Addon Debug | 6/6` 只读 8 行：`Load`（本次进程尝试次数、外层步骤 idle/thread/verify/options/open/status/done 与返回值）、`Addon`（内层状态）、`Step`/`Check`（内层步骤与自检返回值）、`Tab7`/`Sound`、`Input`/`Touch`、`PB ctx`/`Focus`、`EXIF`/`Owner`（`Addon` 仅在阶段 ready 且同时具备输入与触摸能力时显示）、`LUT`（应用层开关阶段）。`--` 表示无记录；`E0` 仅表示外层返回 0。进入时刷新，此后仅在第 6 页可见时每 250 ms 至多检查一次、只重绘变化行；查看不会触发加载、LUT 开关、读卡或写配置。详细判读见测试验收方案阶段 9。
- 第 1 页状态与按钮（外层加载器状态 + 内层 `compat_v1` 状态）：
  - 首次进入第 1 页：`Load Addon` / `Addon: verify on load`（尚未做整文件校验，点击后才由 worker 验证）。
  - 已排队/后台加载中：`Loading...` / `Addon: loading`。
  - 加载成功后：`Addon initializing` / `Addon: checking`，随后按内层阶段变为 `Addon Loaded` + `Addon: ready`（或 `Addon: sound unavailable`、`Addon: focus unavailable`、`Addon: touch unavailable`）；中间可出现 `Addon: waiting for Tab7`、`Addon partial` / `Addon: Tab7 failed`、`Addon inactive` / `Addon: invalid options`、`Addon: self-test failed`、`Addon: thread failed`、`Addon: stopped`、`Addon: disabled`、`Addon: status unavailable`、`Addon: stopping`。
  - 失败：`Load Addon (Retry)` + `Addon: bad payload E<code>`（E-1 未放置，-2 非普通文件，-3 大小不符，-4 SHA-256 不符）、`Addon: invalid options`（E-5）、`Addon: dlopen failed E-6`、`Addon: thread start failed E-9`。失败不自动重试（可手动重试）；成功后不重复加载。
  - 加载器写入 `/tmp_bt/a7r4_addon_loader.log`（含 `R4A_ADDON_LOAD_BEGIN/VERIFY/OPTS/LOAD_END`、`R4A_ADDON_DLOPEN_OK/FAIL`、`R4A_ADDON_SPAWN_FAIL`；`R4A_ADDON_OPTS ... defaults=<0|1>`）；注入自身日志仍为 `/tmp_bt/a7r4_addon.log`。两者均在 RAM，重启消失。
  - 本加载器不使用 SD 卡，SD 只保留注入自身原有的快门音效/LUT 读取。
  - 点击 `Load Addon`：先关闭/隐藏 V8.1 悬浮层；下一次 ticker 只在 UI 线程创建并 detach 一个后台 worker；worker 完成校验、选项读取与 `dlopen("/tmp_bt/addon_a7r4a_stage2.so", RTLD_NOW|RTLD_LOCAL)`；后续 ticker 非阻塞 poll 并刷新界面。
  - `Native MENU touch` 仅在内层阶段 ready 且同时具备输入与触摸能力时显示 `Owned by Addon` 并禁止 V8.1 开启；此前维持 V8.1 原有开关行为。加载后 V8.1 悬浮层仍可 MENU+AEL 打开，打开期间对 Addon 置抑制位（`inhibit`/`epoch`），关闭后恢复。
- 选项默认文本（仅内存，不写盘）：`parse=1 trigger=1 syssnd=0 mode=3 preview=0 refresh=1 sdscan=1 calib=1 adf=1`。
- 色彩语义与五页功能保持 test06/test08 口径：V8.1 的 27 款 R15NH、schema7 存储、Tone/Curve 参数编辑、MTF2 原生触控与三表引擎不变；Addon 侧 LUT 属另一套引擎（ABI 2 应用层），两者不互斥也不保证叠加效果。

## LUT 内核模块（test09 不再默认禁用）

- test09 **不**沿用 test08 的「默认禁用 `fl4.ko`」策略：Tab7 第 4 页「LUT 内核模块」开关按 compat 应用层逻辑工作（仅菜单显式开启、ABI 2/能力/OFF 确认、失败保留原状态等）。options 的 `lut` 键只接受 0，加载期不会自动开启。
- **已知风险保留**：内嵌 `fl4.ko` 与上游/rev2/main 逐字节相同（`8bbb438a…17762`），上游记录其偶发自动重启，FL4 回滚 +1→0 异常未消除；首次开启仍在原生菜单调用上下文，原生菜单并发读取、彻底断电重载均未实机验证。用户报告 test07 打开该开关后随即崩溃，根因未定案。执行 L06–L08 前请阅读《恢复说明.md》；任何崩溃/重启立即停止并保存日志与屏幕，不反复重试。

## 从旧版本升级 / 切换

- 从 test07-AsyncLoader / test07-InstallerR2 / test08-NoKmod 直接升级：若相机当前运行正常、无异常，可用本包 `--no-auto-driver` 安装一次；安装器检测到现有 `/etc/ld.so.preload` 与 `/etc/a6400-autoexec.so` 会保留现有 hook，只备份并原子替换 `/tmp/autoexec.sh` 与 `/tmp/a6400-film-boot-v15.tar`（旧文件保留 `.pre-v3c-backup`）。安装输出 `V3_CLITE_DEPLOY_OK package=e6a3fd83037ad321` 后，关机取电池 10 秒，装回冷启动，再按测试验收方案 L01 起验证。**若相机当前已出现崩溃、反复 `Load Addon` 失败、触摸异常或状态不可解释，不要直接覆盖安装**：先按《恢复说明.md》处理（正常 `--rollback` 或取电池 10 秒冷启动核对原生功能与 JPEG 基线），确认正常后再安装本包；仍异常则停止并保留现象。
- 从 T06R1 / test05 切换：仅在旧版运行正常且无报错时切换。test05 正常退出前先在第 2 页选择 OFF 并点 Save，确认状态，再拍摄 JPEG 确认成片恢复基线（不能只看实时取景）；如有异常或无法确认 JPEG 恢复，立即停止换包。确认正常后，在原目录用原安装器执行 `--rollback --no-auto-driver`，核对退出码 0 和 `V3_CLITE_ROLLBACK_OK`，关机取电池 10 秒，重启确认原生功能正常，再执行本包安装前诊断。T06R1 与 test09 同用 schema7（512 B、27 bank），不新增存储字段，参数银行保留；首次打开先见上次保存的外观/参数，加载注入前先记录或选择 OFF 并 Save 并核对 JPEG 基线。
- 若仍安装 test04、test03（曾显示 `E-202 RL`）或 test02，使用对应原目录及原安装器执行同样的卸载检查。不得覆盖安装，也不要手工删除禁用标记。卸载失败、成功标志缺失或重启异常时停止换包。旧 schema6 仅用于识别和恢复；显式 Save 成功后才升级到 schema7。旧版处于 E-202 或其他异常时，不要点 Save 或强制切回 OFF。

## 内容与预期行为

- 六页悬浮菜单（页数 6，循环不变）：第 1 页快门声页，第 2 页滤镜选择/Save/Cancel，第 3 页已保存参数只读，第 4 页 Tone 调参，第 5 页 Curve 调参，第 6 页 Addon Debug。Landscape 640×480 原生 Widget 层，60 秒自动关闭（从打开悬浮层计时，操作不延长），Previous/Next 六页循环。
- 第 4 页 `Tone`（4/6）5 行：`Contrast`、`Highlights`、`Shadows`、`Fade`、`Saturation`。第 5 页 `Curve`（5/6）5 行：`Black`、`Shadow`、`Mid`、`Highlight`、`White`。每行有 `-` / 数值 / `+`；按一次 `+` 或 `-` 只变化一档。基础范围 `Fade 0..9`、其余 `-9..9`；曲线端点收紧为 `Black 0..9`、`White -9..0`，`Shadow`/`Mid`/`Highlight` 仍为 `-9..9`；到边界后继续点不越界。
- 仅已保存的非 OFF 外观可编辑；已保存 OFF 时两页显示 `--` 和 `Filter OFF - inactive`，按钮不生效。参数不可用或 LUT 故障时显示对应状态并禁止编辑，不盲试写入。
- 第 4、5 页共用同一份暂存值；第 2 页已选未保存滤镜时须先 Save 或 Cancel，否则第 4/5 页显示 `Save or Cancel filter first` 且禁止编辑。编辑后状态显示 `Edited - Save or Cancel`；在第 4 或第 5 页点一次 `Save` 合并提交两页暂存值（一次存档）。`Cancel`、`Close`、MENU+AEL 关闭或 60 秒超时都会丢弃未保存的暂存值；第 3 页始终只显示已保存值。
- 滤镜后端：复用 A7R4A R15 直接 LUT 与 FW1.11 原生三表（`0x30004/5/6`）事务；`r4a_lut_owner` 在 FW1.11 原生 `libbackup.so`/三表引擎上运行。沿用 A9 菜单顺序和稳定 ID，OFF 为 0；顺序为 0、19、20、1、2、3、21、22、23、4–18、24–27。历史拟合报告的 10–18 和 24–27 部分名称与 A9 菜单不同，按 A9 实际选择映射到 refits[id-1]，未按旧报告重排。
- 表 0/2 使用 A9 表 0，表 1 使用 A9 表 1，均保留有符号 8 位，尾部 65 字节保留本机原值；默认零调参下，FW1.11 原厂代码先按有符号字节缩放，再打包低 7 位，默认调参下 1–8 档离线对照均为零差异。非零调参由现有引擎公式生成；测试强制重建，不能证明取景已刷新，也不保证实拍与 A9 等色。
- 旧 schema6 仅用于识别和恢复；选择、Cancel、翻页和首触不升级，显式 Save 成功后升级到 schema7（包括同 ID 和 OFF）；新建记录使用 schema7；test06/test07/test08/test09 不新增存储字段，保持 test05 schema7 兼容。旧版不能直接读取新版配置，禁止手删配置或直接降级；卸载不恢复色表。
- 菜单触控：沿用 V8 的 MTF2 原生 MENU 触控分派（`Native MENU touch: ON/OFF` 开关；Addon 就绪接管后为 `Owned by Addon` 且禁止 V8.1 开启）。MTF2 的 23 个偏移、10 组指纹、2 个虚表以及全部布局/步长常量（`0x186ac`、`0x166b4`、`0x9350`/`0x1118`、`0x64c`/`0x1070`/`0x36a8`、`0x5c04`/`0x60d8`、`0x21`）均已按 FW1.11 原件的实际指令核对（`tests/check_fw111_mtf2_profile.py`、`tests/check_fw111_mtf2_layout.py`）。
- 装载链：`/etc/ld.so.preload` → `/etc/a6400-autoexec.so`（由机身原 `/usr/lib/libAK8975.so` + 624 B 构造器 stub 现场生成）→ `/tmp/autoexec.sh`（RAM 展开）→ `r4a-v81-overlay` guard（ptrace 写 `libObj.so` 的 0x625ee8 自然触摸释放钩子）→ 首次自然触摸释放时 `dlopen` 组件并 attach。
- 启动脚本把 `/tmp_bt` tmpfs 扩到 16 MiB 以容纳 RAM 包、展开副本、六页组件与 Addon 载荷（RAM 峰值估算见 `证据/delivery_build.json`）。`prepare.sh`/`runtime-start.sh` 逐项校验所有成员 SHA-256；`addon_a7r4a_stage2.so` 校验失败则拒绝启动。
- 装载与脚本按 FW1.11 原件离线核对（原厂库 SHA、hook 字节、表布局、交叉编译）；payload/hook 跳转链与 624 B preload 构造器 stub 另经 Unicorn 离线执行仿真（`tests/check_fw111_payload_emulation.py`）；**尚未实机验证**任何一步（包括 ptrace、/tmp_bt 挂载、自然释放时序与 attach 结果）。

## 文件

- `a6400_win_deploy.exe`：InstallerR2（在 InstallerR1 基础上仅把安装暂存 `/tmp_bt/v3c_up` 的 tmpfs 从 size=2048k 提高到 size=4096k；同 test08，未改动机身载荷、校验门限与其他文件）。
- `wdi-simple.exe`、`libusb0.dll`：Windows libusb-win32 驱动安装辅助（仅在未加 `--no-auto-driver` 时使用）。
- `hook-stub.bin`：624 B ARM 构造器 stub（与机身原 libAK8975.so 现场合成为 `/etc/a6400-autoexec.so`）。
- `local-boot-package/`：`manifest.json`、`bootstrap-local.sh`（→ `/tmp/autoexec.sh`）、`persistent/a6400-film-boot-v15.tar`（RAM 运行包；名字 `a6400-*` 为安装器固定名）。
- `原件身份.json`、`离线交付清单.json`、`SHA256SUMS.txt`、`验收记录.csv`、`恢复说明.md`、`测试验收方案.md`、`工程源码/`。

包内成分（RAM 包 `a6400-film-boot-v15.tar` 成员）：

| 成员 | 字节 | SHA-256 |
|---|---:|---|
| `addon_a7r4a_stage2.so` | 700304 | `d60ef177f4a8ba6947e0d0a82c1e1a2d3d63e0f2c639e3cef2e18dd4fb737623` |
| `prepare.sh` | 3386 | `9285be850c291b048d6bd32d1dacd766de1bc6e647d896ba379c322dd44e4c16` |
| `r4a-check-persist.req` | 516 | `46e9e7fb139a4995a5d65ca08a8ffb77bb2407109288ac4578ba3406d34e6640` |
| `r4a-install-persist.req` | 516 | `f2bd6b08d4b0bec43e6713e296515abb4b8609df90bf324cecfc2d6a02959d79` |
| `r4a-remove-persist.req` | 516 | `0e9abd586e8096b883f170c6176e0c4a7ce07460b538c7efbadd705da1f0e014` |
| `r4a-v81-overlay-guard.elf` | 68360 | `7d8db7100e3d16a7ad644885409f47d4b50c89cc849118e922b6ea7fe23b05bd` |
| `r4a-v81-overlay.so` | 550328 | `a63e50880104c24b90577ff6b070b57d03c7c39fde8f036534d5ceb04569db9b` |
| `runtime-start.sh` | 6576 | `ab24d3ce50dfaa1e459e14d7ad855a8defe3039d0ffcfefe1cf806c898ae4cad` |

组件：`r4a-v81-overlay.so`（即工作区 `r4a-v81-overlay-component.so`，sha256 `a63e50880104c24b90577ff6b070b57d03c7c39fde8f036534d5ceb04569db9b`，550,328 B；ELF 布局 232 RELATIVE / 6 GLOB_DAT / 92 JUMP_SLOT、gap 0、`relsz=1904`、`pltrelsz=736`）。
Guard：`r4a-v81-overlay-guard.elf`，sha256 `7d8db7100e3d16a7ad644885409f47d4b50c89cc849118e922b6ea7fe23b05bd`。
Addon 载荷：`addon_a7r4a_stage2.so`，sha256 `d60ef177f4a8ba6947e0d0a82c1e1a2d3d63e0f2c639e3cef2e18dd4fb737623`（700,304 B，随 RAM 包展开，默认不加载；导出 `r4a_compat_v1` 20 B 与 `r4a_debug_v1` 44 B 记录、新增导入 `pthread_detach`；内嵌 `fl4.ko` 与上游/rev2/main 逐字节相同）。

## 上机前准备（仅检查电脑与相机状态）

在新目录完整解压 `A7R4A-FW1.11-V81Overlay-test09-Compat-20261225.zip`；建议使用尚不存在的短路径 `F:\固件\T09`。若该位置已有任何内容，禁止覆盖，改用新的空目录。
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
.\a6400_win_deploy.exe --diag --no-auto-driver --diag-out ..\A7R4A-FW1.11-V81Overlay-test09-Compat-20261225-T09-before.txt
if ($LASTEXITCODE -ne 0) { throw '诊断失败：停止并保存输出' }
```

确认整个诊断退出码为 0，控制台出现 `V3_CLITE_DIAG_OK saved=`，且报告完整可读。逐项核对以下内容。
- 全新安装或已卸载状态：`PRELOAD` 显示 `/etc/ld.so.preload` 为空或明确不存在，`FILES`、`SHA256` 应能确认 `/etc/a6400-autoexec.so`、`/tmp/autoexec.sh`、`/tmp/a6400-film-boot-v15.tar` 不存在。若从 test07-AsyncLoader / test07-InstallerR2 / test08-NoKmod 直接升级，则 `PRELOAD` 应为单行 `/etc/a6400-autoexec.so`，`FILES` 显示这三个现有文件，`SHA256` 返回现有摘要；这是旧包仍安装的状态，安装器会保留 hook 并替换 `/tmp/autoexec.sh` 与 `/tmp/a6400-film-boot-v15.tar`。安装器整行覆盖 `/etc/ld.so.preload`（仅在新建 hook 时），不合并其它插件条目；若 PRELOAD 含其它条目或文件状态不可解释，停止并先按《恢复说明.md》处理。
  目标不存在时，`FILES` 和 `SHA256` 子命令可以返回非零，例如 `rc=1` 并显示 `No such file or directory`。逐条核对原因，不能把权限错误、通信失败或输出缺失当成文件不存在。
- **诊断未覆盖** `/tmp/disable_hook`、`/mnt/disable_hook`、`/mnt/disable.txt`。未显示这些路径不能证明它们不存在。请结合自己此前禁用插件的操作记录判断，并将未采集项记为“诊断未覆盖”。
  安装步骤会删除 `/tmp/disable_hook`。若已知或怀疑人为禁用、发现冲突、报告不完整或状态无法解释，立即停止，不安装，也不要自行移除禁用标记或其它用户设置。

## 安装（一次）

相机在正常大容量存储模式连 USB 后运行：

```powershell
.\a6400_win_deploy.exe --no-auto-driver
$installExit = $LASTEXITCODE
"INSTALL_EXIT=$installExit"
if ($installExit -ne 0) { throw '安装失败：保留输出并停止，不重复安装' }
```

安装器必须输出 `V3_CLITE_DEPLOY_OK package=e6a3fd83037ad321 version=V4.1-SLEM-hany`，且 PowerShell 显示 `INSTALL_EXIT=0`。只看到上传进度或窗口消失不能判定成功。安装成功行及文件回读仅说明安装步骤完成；冷启动、首次触摸、菜单、滤镜调参与拍摄仍须分别验收。
（`version=V4.1-SLEM-hany` 为上游遗留字符串，与本包功能无关。）

安装器使用以下文件路径。安装文件核验不涵盖首次装载后的 LUT 初始化、历史恢复、参数提交或拍摄结果。

| 设备路径 | 内容 |
|---|---|
| `/etc/a6400-autoexec.so` | 机身原 `/usr/lib/libAK8975.so` + 624 B stub 现场合成（sha 随相机原文件固定） |
| `/tmp/autoexec.sh` | `local-boot-package/bootstrap-local.sh`（sha `08ba5f0e9d62a9f8ab2041bb2e4e54e9622f833cdd4839b20f738f74430adf66`） |
| `/tmp/a6400-film-boot-v15.tar` | RAM 运行包（1341440 B，sha `5d3eba13549a0bff2caa5261b82c4cc7ae5c437261ffd551415815c7a9ff9ef1`） |
| `/etc/ld.so.preload` | 单行 `/etc/a6400-autoexec.so` |

## 首次启动与使用

1. 安装完成后拔 USB。保持**蓝牙开**、**触控开**。正常关机，取出电池等 10 秒，再装回开机。
2. 开机后等待系统进入取景 HUD（给 RAM 展开与 guard 安装留出时间，约 5–10 秒）。
3. **在屏幕上做一次自然触摸并松开**（任意非按钮区域即可）。这一步触发一次性装载：guard 写入的触摸释放钩子在该次松手时 `dlopen` 组件并 attach，之后悬浮层常驻。若未出现预期，不必反复重启；先记录现象（见测试验收方案）。
4. 按住 **MENU + AEL** 约 1–2 秒召出悬浮层；`Previous`/`Next` 翻六页；`Close` 或 60 秒倒计时结束自动关闭。
5. 六页内容：
   - 第 1 页 `Shutter Sound | 1/6`：`Sound unavailable`、`Load Addon` 按钮（首次进入显示 `Load Addon` / `Addon: verify on load`；点击后由后台 worker 校验）、状态行、`Native MENU touch: ON/OFF`（就绪接管后为 `Owned by Addon`）、`Previous`/`Next`、`Close in Ns`/`Close`。点击 `Load Addon` 后悬浮层立即关闭；下一 ticker 只在 UI 线程创建后台 worker 线程并返回，worker 执行校验、选项读取与 `dlopen`，后续 ticker 非阻塞轮询并刷新界面。
   - 第 2 页 `LUT Filter | 2/6`：`Filter: <名称> >`（点击循环选择）、状态行、`Save`、`Cancel`。选择与 Cancel 不提交所选外观，Save 只提交本次滤镜选择。首次初始化仍可能根据既有 LUT 历史或中断日志自动恢复三表，即使本次没有点 Save。
   - 第 3 页（只读参数，`3/6`）：显示已保存外观及参数（`Contrast`、`Highlights`、`Shadows`、`Fade`、`Saturation` 与 `Curve Black`、`Curve Shadow`、`Curve Mid`、`Curve Hi`、`Curve White` 共 10 项；其余显示 `unavailable`；已保存为 OFF 时显示 `Filter OFF; parameters inactive`）。本页只看已保存值，不显示第 4/5 页未保存的暂存修改。
   - 第 4 页 `Tone`（4/6）：5 行 `Contrast`/`Highlights`/`Shadows`/`Fade`/`Saturation`，每行 `-`/数值/`+`。仅已保存非 OFF 可调，按一次变化一档；状态行区分 `Saved - use -/+ to edit`、`Edited - Save or Cancel`、`Save failed E-xxx` 等。已保存 OFF 显示 `--` 且不可编辑。
   - 第 5 页 `Curve`（5/6）：5 行 `Black`/`Shadow`/`Mid`/`Highlight`/`White`，操作同第 4 页。第 4/5 页共用同一份暂存值；两页中任一处点一次 `Save` 合并提交，`Cancel`、`Close`、菜单关闭或 60 秒超时丢弃暂存。第 2 页若已选未保存滤镜，须先 Save 或 Cancel，第 4/5 页会显示 `Save or Cancel filter first` 并禁止编辑。
   - 第 6 页 `Addon Debug | 6/6`（只读诊断）：8 行 `Load`、`Addon`、`Step`/`Check`、`Tab7`/`Sound`、`Input`/`Touch`、`PB ctx`/`Focus`、`EXIF`/`Owner`、`LUT`。第 1 页按 `Previous` 或第 5 页按 `Next` 进入；不触发加载/读卡/开关，崩溃前无法回看。
6. 本包保留完整 LUT 历史恢复。首次触摸即可能触发写表，不能以未点 Save 判断没有写入。记录首次触摸有无重启、MENU+AEL 六页内容及第 2 页完整状态行。只有第 2 页显示真实 Filter 名称且无错误，才可按 V07 选择 Filter 并点 Cancel。V04–V09 全部通过后才执行滤镜 Save、取景与成片测试；第 4/5 页调参按 V13 起在已保存非 OFF 外观上进行。若出现 `LUT unavailable`、E 码、未知状态或其他异常，拍照记录并立即停止，不要点 Save 或强制切回 OFF。
7. Addon 加载验收见测试验收方案 L01–L13：首次进入第 1 页时应看到 `Load Addon` 和 `Addon: verify on load`，**未点击前不会加载注入**；加载成功后 `/tmp_bt/a7r4_addon_loader.log` 含 `R4A_ADDON_DLOPEN_OK`，注入日志 `/tmp_bt/a7r4_addon.log` 含 `A7R4_ADDON_ALIVE stage2a` 与自检结果；`/tmp_bt/a7r4_opts` 不会被创建。加载后仅当内层 ready 且输入/触摸能力就绪时，原生菜单触摸归注入侧，V8.1 的 `Native MENU touch` 显示 `Owned by Addon` 且不可开启。第 6 页可核对加载各阶段与回放对焦框诊断。

## 卸载 / 回退

正常卸载前先在第 2 页选择 OFF 并点 Save，确认状态，并拍摄 JPEG 确认成片恢复基线（已知取景不随滤镜变化，不能只看取景）。卸载不会恢复外观表。若已出现崩溃或触摸异常，不要为保存 OFF 反复触发故障，按《恢复说明.md》处理。

相机正常且大容量存储可连时：

```powershell
.\a6400_win_deploy.exe --rollback --no-auto-driver
$rb = $LASTEXITCODE
"ROLLBACK_EXIT=$rb"
if ($rb -ne 0) { throw '卸载失败：保留输出并停止' }
```

应退出 0 并输出 `V3_CLITE_ROLLBACK_OK`。它删除 `/etc/a6400-autoexec.so`、`/tmp/autoexec.sh`、`/tmp/a6400-film-boot-v15.tar`，并从 `/etc/ld.so.preload` 移除本 hook 行（为空则删除该文件），同时按安装器列举的路径清理旧辅助文件和指定的 `.pre-v3c-backup` 备份，详见《恢复说明.md》。
**不会**还原任意安装前快照，也不会改变已写入的相机外观表值（需在机身内改回/关闭滤镜）。之后关机、取电池 10 秒、重启并验证原厂功能与 JPEG 色彩基线。

## 已知边界（必须先读）

- 本包为 test09，所有实机项均为 NOT_RUN；test05、T06R1 的用户实机验收不能代替本包验收。用户报告 test07 系列崩溃、T07R2/T07R3 断电后再点 `Load Addon` 崩溃且未见 Tab7、回放对焦框异常与 T07R2 复刷后 `Lut unavailable` E 码等现场现象，根因未由现场日志/串口/dmesg 证实；test09 依据 `compat_t07r3` 的源码级修复与主机验证，不能凭离线验证声称这些现场问题已消除。离线检查涵盖静态身份、交叉编译、host 测试、脚本与包的哈希一致性（见 `工程源码/` 与 `离线交付清单.json`）。
- 已知取景限制（未解决）：用户实机确认滤镜只影响 JPEG 成片，实时取景不随滤镜变化；实机必须核对 JPEG，不要把取景未变化当作本包新增失败，也不能把取景变化当作通过依据。
- MTF2 布局常量已按 FW1.11 原件指令逐项核对（见上）；但「静态核对通过」不等于实机触控时序与命中表现已验证，V21 仍需按实际屏幕结果记录。悬浮层自身的触摸（第 4/5 页 `+`/`-`、按钮/翻页/关闭）由本组件自带布局与适配逻辑处理，需按 V13 起实测命中与单步范围。
- Addon 加载器：只接受固定 eMMC RAM 包展开的 `/tmp_bt/addon_a7r4a_stage2.so`（精确 700,304 B 与 SHA-256 `d60ef177f4a8ba6947e0d0a82c1e1a2d3d63e0f2c639e3cef2e18dd4fb737623`），拒绝符号链接/目录/大小或摘要不符；异步 worker 模型与 test07-AsyncLoader 相同（UI ticker 只创建后台 worker 并轮询结果，校验、选项读取与 `dlopen` 均在 worker 线程执行；成功后不卸载（重启即消失）；`dlopen` 失败不自动重试；加载器不写持久分区，不修改注入二进制）。**加载器只读 `/tmp_bt/a7r4_opts`，不再创建它；存在但非法（含 `lut` 非 0）会被拒绝。** 界面状态同时反映外层加载器与内层阶段/能力（`compat_v1`）；`Owned by Addon` 需内层 ready 且输入与触摸能力就绪。悬浮层打开期间抑制 Addon，退出时恢复。
- **LUT 内核模块（test09 不再默认禁用）**：应用层新增 ABI 2、能力查询、OFF 确认、状态只读、控制失败保留原状态、写入/退出互斥与关闭不卸载内核等保护；但内嵌 `fl4.ko` 与上游/rev2/main 逐字节相同，FL4 回滚 +1→0 异常未消除，首次开启仍在原生菜单调用上下文，原生菜单并发读取与彻底断电重载均未实机验证；用户报告的 test07 打开 LUT 模块后崩溃根因未定案。test09 不能声称“不再崩溃”；L01–L13 实机核对前不得声称修复。
- E-3 搁置：T07R2 复刷后的 `Lut unavailable` E 码（离线定位为 `LUT unavailable | E%d`，无正号 E3 路径；更可能为 `E-3` 或 `E-203`）无根因定案；test09 未修改三表引擎/历史恢复路径，如再现拍照记录并停止，不反复 Load Addon 或换包。
- 首次启动前的 `/etc/ld.so.preload` 必须没有其它插件；本安装器整行覆盖该文件。
- 若出现黑屏、反复重启、触摸失灵或异常，停止测试并按 `恢复说明.md` 操作，不要反复重启试 guard。
