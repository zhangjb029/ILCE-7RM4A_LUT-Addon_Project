# ILCE-7RM4A LUT&Addon 部署工具

面向 Sony ILCE-7RM4A 的 Windows 桌面小工具：部署 **T09 六页悬浮菜单 + Addon 加载入口**（test09-Compat，package_id `e6a3fd83037ad321`，InstallerR2；部署要求固件 1.11），并在需要整机回退时把机身自报版本号 `/setting/updater/dat4` 改成 1.10（支持机身自报 1.11 / 1.12 / 1.13），使原厂 1.11 更新包可以重新刷入；1.12 / 1.13 刷完即降级到 1.11。

程序包 `r4atool`；本版发行物 `ILCE-7RM4A_LUT&Addon_Project_v1.1.0.exe`（源码包 `ILCE-7RM4A_LUT&Addon_Project_v1.1.0-source.zip`）。v1.0.x 的「T06R1 部署工具」自 v1.1.0 起换到 T09 包并更名。

界面只有两个选项卡：

| 选项卡 | 作用 |
|---|---|
| **部署 T09** | 校验内置冻结安装包 → 只读诊断 → 按诊断结果决定能否部署 → 部署 / 卸载回退 |
| **强制回退** | 读写 `/setting/updater/dat4`：把机身自报版本 1.11 / 1.12 / 1.13 写成 1.10（或写回 1.11） |

> 本工具与 Sony 无关，不附带原厂 1.11 更新程序。修改相机会影响保修，操作前请阅读随包附带的《T09-README.md》和《T09-恢复说明.md》。

## 证据等级与已知限制

- 冻结包内的《T09-README.md》《T09-恢复说明.md》记录的是打包时状态：**test09 实机状态 NOT_RUN**（离线测试包）。test05、T06R1 的用户实机验收不能代替 test09 的验收；用户已在本机安装运行 test09 并报告了若干现场现象（见下），这些是**用户报告**，不等同于本工具对每一项的复测，也不改变冻结包里的 NOT_RUN 记录。
- **已知现场问题（用户报告，根因未定案）**：test07 系列打开 LUT 内核模块后随即崩溃并重启；T07R2/T07R3 断电后再点 `Load Addon` 崩溃；安装 test09 后用户报告 `Load Addon` 仍有概率导致崩溃（取景页直接点击成功，原生菜单为背景时曾崩溃）。test09 依据 compat 应用层修复，不能据此声称这些现场问题已消除。首次 `Load Addon` 或切 LUT 内核模块开关前，请先读《T09-README.md》的「已知边界」。
- 已知取景限制（未解决）：滤镜只影响 JPEG 成片，实时取景不随滤镜变化；请用 JPEG 成片核对。用户报告在悬浮菜单改 LUT 后，用机身内置创意风格切换一下可刷新取景颜色（用户报告；本工具不做此处理）。
- 「强制回退」页的机制与 A9 工具的最后一个选项卡同源：写 `dat4` → 跑原厂更新包 → 更新器把版本写回包版本。A9 上已实机验证；**在 A7R4A 上有两点尚未实机验证**：服务模式 FileControl 能否读写 `dat4`，以及原厂 1.11 更新跑完后是否自动把版本写回 1.11。对机身自报 1.12 / 1.13 写 1.10 后用原厂 1.11 更新包降级的路径同样尚未实机验证。
- 两个选项卡的身份检查不同：**部署 T09** 只接受 **ILCE-7RM4A / 固件 1.11**；**强制回退** 只校验机型和序列号指纹，因此机身自报 1.10、1.11、1.12、1.13 都能连接。其它机型在连接身份检查时被拒绝。
- 如果你的设备版本是 1.12 / 1.13，请使用「强制回退」把版本号写成 1.10 后更新 1.11 版本的固件包，再刷入本插件。
- 原厂 1.11 固件更新包官方下载链接：
  - Windows: https://di.update.sony.net/NEX/xve6527e26/Update_ILCE7RM4AV111.exe
  - MacOS: https://di.update.sony.net/NEX/xve6527e26/Update_ILCE7RM4AV111.dmg
- 安装会写入 `/etc/ld.so.preload`、`/etc/a6400-autoexec.so`、`/tmp/autoexec.sh`、`/tmp/a6400-film-boot-v15.tar`，并删除 `/tmp/disable_hook`。从旧版（test07 / test08 等）直接升级时，安装器先把已有目标另存为 `*.pre-v3c-backup` 再替换（`--rollback` 会把它们一并清理）。首次触摸后的 LUT 初始化可能写入外观表，卸载不会自动撤销这些变化。
- 内置 T09 安装器的 `--diag` 输出以下段落：VERSION、MOUNTS、PRELOAD、FILES、SHA256、HOOK_ERR、BOOT_LOG、TMP_BT_LS、PS、RUNTIME_LOG、MANIFEST、JOB_LOG、IM_MAPS。它**不检查** `/mnt/disable_hook`、`/mnt/disable.txt`、`/tmp/disable_hook`、`/tmp_bt/r4a-v81.DISABLE`；若曾人为禁用插件，请先停止并保留现状。

## 使用（发行版 exe）

双击 `ILCE-7RM4A_LUT&Addon_Project_v1.1.0.exe`。所有会话记录（部署日志、诊断报告、回退备份）写在 **exe 同目录的 `sessions/`** 下，窗口日志区开头会显示实际路径。

### 选项卡 1：部署 T09

页面从上到下是五块：

1. **① 校验安装包**（离线，不连接相机）
   启动后会自动校验内置的 7 个冻结文件（`assets.json`、`manifest.json`、boot tar 的 8 个成员逐项核对大小与 SHA256），并运行安装器 `--smoke-test`。日志出现「内置 T09 资源校验通过」和「离线冒烟测试通过」才继续。校验失败时不要绕过，重新解压完整的发行包。
2. **② 只读诊断**（连接相机，不写入机身）
   相机 USB 连接模式设为「大容量存储」，USB LUN 设为「多重」，蓝牙开、触控开，只连接这一台相机。点「只读诊断」后安装器临时开启服务终端、跑只读诊断并写出报告（保存到本次会话目录的 `diag.txt`），结束后尝试关闭。
   诊断输出被解析为以下状态之一，并据此门控按钮：

   | 机身状态 | 含义 | 可用的操作 |
   |---|---|---|
   | 原厂干净，可部署 | preload 不存在，三个目标文件都不存在，无旧插件文件 | 部署 T09 |
   | 已安装当前 T09 包 | 三文件齐全，preload 指向 hook，`autoexec.sh` 与 boot tar 哈希与当前包一致（升级安装留下的 `.pre-v3c-backup` 备份不算冲突） | 卸载 / 回退 |
   | 已安装其它内容/旧版本 | 三文件齐全但哈希与当前包不符 | 卸载 / 回退 |
   | 安装不完整或状态不一致 | 只有部分目标存在，或 preload 与文件不一致 | 卸载 / 回退 |
   | 存在冲突或旧插件文件 | preload 含其它条目，或存在 charo 文件、未安装时的 `.pre-v3c-backup` 等旧文件，或未安装但残留运行日志 | 卸载 / 回退 |
   | 状态不明 | 报告缺失、段落不全、返回码异常或 FILES 与 SHA256 互相矛盾 | 只允许卸载 / 回退 |

   **只有「原厂干净，可部署」才启用「部署 T09」按钮**，其它状态一律不覆盖安装。诊断失败或报告无法解析时，两个写入按钮都保持禁用。

   > 关于 `/tmp/a6400-autoexec.so`：ILCE-7RM4A 上 `/etc` 与 `/tmp` 都是 `/dev/nflasha10` 的挂载点，`/tmp/a6400-autoexec.so` 与 `/etc/a6400-autoexec.so` 是同一个文件的两个路径。诊断的 `/tmp/a6400-*` 列表在已安装状态下必然会把它列出来；只要 `/etc/a6400-autoexec.so` 存在，它就按别名处理、不算旧插件文件（诊断摘要会加一行说明）。只有 `/etc/a6400-autoexec.so` 不存在而 `/tmp/a6400-autoexec.so` 存在时，才判为旧插件文件冲突。
   >
   > 关于 `.pre-v3c-backup`：T09 安装器覆盖已有目标前会先把旧文件另存为 `<原名>.pre-v3c-backup`，所以从 test07 / test08 直接升级后机身会多出这类备份。三个目标文件齐全时，分类器按「升级备份」处理并在诊断摘要里列出（不算冲突）；三文件不全时仍按旧插件文件冲突处理。`--rollback` 按安装器的固定清单清理这些备份。
3. **③ 部署 T09**（会写入相机）
   可勾选「自动安装/绑定 libusb-win32 驱动（需要管理员权限；默认关闭，自己装过驱动就不用勾）」。点按钮后先弹出确认框，确认后运行安装器部署。成功标志：日志出现 `V3_CLITE_DEPLOY_OK package=e6a3fd83037ad321` 且退出码 0。
   **失败时不要重复安装**：保留窗口日志与 `sessions/` 目录，按《T09-恢复说明.md》处理。
4. **④ 卸载 / 回退**
   正常卸载前先在悬浮菜单第 2 页把 LUT 滤镜选回 OFF 并 Save，再拍摄 JPEG 确认成片恢复原厂基线；若已出现崩溃或触摸异常，不要反复触发，按《T09-恢复说明.md》处理。卸载会过滤 `/etc/ld.so.preload` 中的 `a6400-autoexec` 行、删除 `/etc/a6400-autoexec.so`、`/tmp/autoexec.sh`、`/tmp/a6400-film-boot-v15.tar` 及旧版 charo 文件、日志和 `.pre-v3c-backup` 备份，成功标志 `V3_CLITE_ROLLBACK_OK`。卸载不会恢复已写入的外观表。
5. **⑤ 之后怎么做**
   页面内写明了完整步骤：部署成功后拔 USB → 保持蓝牙开、触控开 → 正常关机、取电池等 10 秒 → 装回开机 → 等 5–10 秒进入取景 HUD → 在屏幕上做一次自然触摸并松开（任意非按钮区域） → 按住 **MENU + AEL** 约 1–2 秒召出悬浮层。Previous/Next 翻六页，Close 或 60 秒倒计时关闭：
   - 第 1 页：快门声页 + `Load Addon` 入口（状态行；`Native MENU touch`；Addon 默认不加载，点击后才由后台 worker 校验并加载）
   - 第 2 页：LUT Filter（`Filter: <名称>` 循环选择 / Save / Cancel）
   - 第 3 页：已保存参数（只读 10 项）
   - 第 4 页：Tone 五行（Contrast / Highlights / Shadows / Fade / Saturation）
   - 第 5 页：Curve 五行（Black / Shadow / Mid / Highlight / White）
   - 第 6 页：Addon Debug（只读 8 行：Load / Addon / Step·Check / Tab7·Sound / Input·Touch / PB ctx·Focus / EXIF·Owner / LUT）

   已知取景限制：滤镜只影响 JPEG 成片，实时取景不随滤镜变化；请用 JPEG 成片核对。

### 选项卡 2：强制回退（写 dat4 为 1.10）

这一步不改固件内容，只改相机自己报告的版本号。官方更新器只肯刷「包版本高于机身自报版本」的相机；把机身写成 1.10，原厂 1.11 更新包就又能装了。支持机身自报 **1.11 / 1.12 / 1.13**：三种都会先写成 1.10，再刷原厂 1.11 更新包；1.12 / 1.13 刷完即降级到 1.11。更新包会把固件分区换回原厂，T09 悬浮菜单、Addon 和其它分区改动随之消失。

步骤：

1. 点「读取版本」，确认相机当前报告 1.11、1.12 或 1.13（日志出现 `事务结果：READ_ONLY_COMPLETE`）。
2. 点「写入 1.10」，确认后等日志出现 `事务结果：WRITE_VERIFIED`。
3. 正常关机，拔掉 USB，取下电池等约 10 秒，再装回开机。
4. 相机菜单 → **设置 → 版本**：确认显示的是 **1.10**。如果仍显示原来的版本（1.11 / 1.12 / 1.13），说明没写进去——回来点「读取版本」看 `dat4` 实际值，不要直接去更新。
5. 把相机驱动从 libusb-win32 换回 Windows 自带的「USB 大容量存储设备」（官方更新程序认不出 libusb）：
   设备管理器 → 展开「libusb-win32 devices」→ 右键 **ILCE-7RM4A** → 更新驱动程序 → 浏览我的电脑以查找驱动程序 → 让我从计算机上的可用驱动程序列表中选取 → 勾选「显示兼容硬件」→ 选中「USB 大容量存储设备」→ 下一步。资源管理器重新出现存储卡即说明换回来了。
6. 相机连接模式选「大容量存储」，用 USB 线连到电脑，运行你自备的原厂 1.11 更新程序，按提示走完。更新结束后版本号应回到 1.11（原本 1.12 / 1.13 即降级到 1.11），T09 等分区改动消失。

「写回 1.11」只在两种情况下使用：改了 1.10 又不打算更新了，或者更新一直失败想先恢复原样。更新成功的话更新器应会自己写回 1.11（A9 已验证，A7R4A 尚未实机验证），不需要这一步。

写入前会先把原值快照和 journal 落盘到 `sessions/firmware/`，回读不一致时不会重试、不会自动回滚。`dat4` 不是 1.10–1.13 中支持的状态时，工具不处理这种状态，不做任何写入。

## 从源码运行与开发

需要 Python 3.11+（开发时用 3.14）；依赖全部 vendored 在 `src/vendor/`，不需要 `pip install`。

```powershell
Set-Location -LiteralPath 'F:\固件\ILCE-7RM4A_T06R1_Project'
$env:PYTHONPATH = "$PWD\src"
python -X utf8 -m r4atool
```

### 单元测试

```powershell
python -X utf8 -m unittest discover -s tests -t .
```

覆盖：`verify_assets`（含篡改检测）、诊断报告解析与状态分类（含 `F:\固件\analysis\...`、`F:\固件\T06R1\...`、`F:\固件\T09\...` 下真实报告，存在时运行；含 `/tmp/a6400-autoexec.so` 挂载别名与 `.pre-v3c-backup` 升级备份用例）、安装器封装（假 runner + 真实子进程超时）、`dat4` 白名单与事务（含 1.12 / 1.13 编码与写 1.10 路径）、USB 身份门与 receipt、错误提示映射、Tkinter 窗口门控。

### 打包 EXE

```powershell
powershell -File build/build_exe.ps1 -OutputDirectory dist
```

脚本拒绝已存在的 `OutputDirectory`，产物为 `dist\ILCE-7RM4A_LUT&Addon_Project_v1.1.0.exe`（onefile，默认窗口模式，无控制台）。版本号同时写在 `pyproject.toml`、`src/r4atool/__init__.py`、`build/r4atool.spec` 与 `build/build_exe.ps1`。

自检（不连相机）：

```powershell
$env:R4ATOOL_SELFCHECK = '1'
$env:R4ATOOL_SELFCHECK_GUI = '1'
.\dist\ILCE-7RM4A_LUT&Addon_Project_v1.1.0.exe
Get-Content .\dist\selfcheck.txt    # 应出现 SELFCHECK_OK
```

自检会校验内置 7 个冻结文件、运行 `--smoke-test`、加载 libusb 后端、核对 `dat4` 编码（1.10 / 1.11 / 1.12 / 1.13）与打开更新门的门控、构造两选项卡窗口并核对选项卡标题（`部署 T09`、`强制回退`）。调试时可加 `R4ATOOL_CONSOLE=1` 用控制台模式打包，日志直接打印到终端。

### 目录结构

```
src/r4atool/
  gui.py              两个选项卡的窗口
  t09_deploy.py       冻结包校验、安装器封装、诊断报告解析与状态分类
  firmware_reset.py   强制回退：dat4 读写与白名单
  usbdev.py           服务模式连接、身份检查、receipt
  journal.py          sessions/ 事务记录与快照
  errors.py           错误提示映射
src/data/t09/         冻结的 T09 安装包、资源清单与随包说明（T09-README.md / T09-恢复说明.md）
src/vendor/           pmca / pyusb / libusb / importlib_resources / Cryptodome shim
tests/                离线单测（Fake 传输，不碰真实 USB）
build/                PyInstaller spec、entry、打包脚本
```

## 安全边界

- 默认不自动安装或绑定驱动；勾选「自动安装/绑定 libusb-win32 驱动」才调用随包的 `wdi-simple.exe`，需要管理员权限。
- 部署封装只调用冻结安装器的既有动作（`--smoke-test`、`--diag`、`--rollback`、无参数部署），不修改安装器、boot tar 或 hook 内容。
- 强制回退的报文白名单只放行服务模式连接、`0xFF01` 上的只读查询和已武装的单次 `dat4` 写入；每会话最多写一次。
- 本仓库不包含原厂更新程序、分区表、引导程序或 WBI 快照，也不会写入这些区域。

第三方组件与商标声明见 `NOTICE`，许可证见 `LICENSE`。
