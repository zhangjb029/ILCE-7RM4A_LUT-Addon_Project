# ILCE-7RM4A_LUT&Addon_Project

**v1.1.0** · 给 Sony **ILCE-7RM4A**（固件 **1.11**）装上一套 **六页悬浮菜单 + Addon 加载入口** 的 Windows 小工具。

> **去下载、去实机部署**
> 打开 [v1.1.0 Release](https://github.com/zhangjb029/ILCE-7RM4A_T06R1_Project/releases/tag/v1.1.0)，下载 **`ILCE-7RM4A_LUT.Addon_Project_v1.1.0.exe`**（约 37.9 MB）就够了。下载后先核对 SHA-256，再照[一步一步做](#一步一步做)操作；遇到问题查[出问题了怎么办](#出问题了怎么办)。
> 本工具与 Sony 无关。修改相机会影响保修，请先读完[先看这里：证据等级与已知限制](#先看这里证据等级与已知限制)再动手。

![部署 T09 选项卡](docs/assets/img/tool-deploy.png)

## 目录

- [它做什么](#它做什么)
- [先看这里：证据等级与已知限制](#先看这里证据等级与已知限制)
- [前提](#前提)
- [下载安装包](#下载安装包)
- [一步一步做](#一步一步做)
  - [第 0 步：确认相机](#第-0-步确认相机)
  - [第 1 步：拿到程序并校验](#第-1-步拿到程序并校验)
  - [第 2 步：过 Windows 这一关](#第-2-步过-windows-这一关)
  - [第 3 步：连接相机](#第-3-步连接相机)
  - [第 4 步：给相机装驱动](#第-4-步给相机装驱动)
  - [第 5 步：① 校验安装包](#第-5-步校验安装包)
  - [第 6 步：② 只读诊断](#第-6-步只读诊断)
  - [第 7 步：③ 部署 T09 ⚠ 会写入相机](#第-7-步部署-t09会写入相机)
  - [第 8 步：首次启动（关键）](#第-8-步首次启动关键)
  - [第 9 步：使用六页悬浮菜单](#第-9-步使用六页悬浮菜单)
  - [第 10 步：卸载 / 回退 T09](#第-10-步卸载--回退-t09)
- [强制回退：写 dat4=1.10，用原厂 1.11 更新包整机恢复](#强制回退写-dat4110用原厂-111-更新包整机恢复)
- [出问题了怎么办](#出问题了怎么办)
- [把相机还给 Windows](#把相机还给-windows)
- [它改了什么、没改什么](#它改了什么没改什么)
- [自己构建、测试与发布](#自己构建测试与发布)
- [版本与发行说明](#版本与发行说明)
- [致谢与许可](#致谢与许可)

## 它做什么

一个 Windows 桌面工具，只有两个选项卡：

| 选项卡 | 作用 |
|---|---|
| **部署 T09** | 校验内置的冻结安装包 → 连接相机做只读诊断 → 只有机身处于「原厂干净，可部署」时才允许部署；也在这里卸载 / 回退 |
| **强制回退** | 读写 `/setting/updater/dat4`：把机身自报的固件版本写成 1.10，让原厂 1.11 更新包可以重新刷入（整机回到原厂） |

**本版内置的冻结安装包是 T09**：`A7R4A-FW1.11-V81Overlay-test09-Compat-20261225`（package_id `e6a3fd83037ad321`，InstallerR2）。它给 ILCE-7RM4A 固件 1.11 装上：

- 一套 **六页悬浮菜单**（按住 MENU + AEL 召出，见[第 9 步](#第-9-步使用六页悬浮菜单)）：
  第 1 页快门声 + `Load Addon` · 第 2 页 LUT 滤镜 · 第 3 页已保存参数 · 第 4 页 Tone 调参 · 第 5 页 Curve 调参 · 第 6 页 Addon Debug；
- 一个 **Addon 加载入口**：`Load Addon` 默认不加载，点了才由后台线程校验并加载；
- **LUT 内核模块不再默认禁用**：是否在菜单里开启由你决定（有已知风险，见下）。

v1.1.0 相对 v1.0.x 换了包（T06R1 五页 → T09 六页 + Addon）、产品更名、文件名带 `_v1.1.0`。完整变更见 [v1.1.0 发行说明](docs/releases/v1.1.0.md)。

## 先看这里：证据等级与已知限制

- **T09 的实机状态**：冻结包里的《T09-README.md》记录的 test09 实机状态是 **NOT_RUN**（离线测试包）。test05、T06R1 的实机验收不能代替 test09 的验收。用户已在本机安装并运行 test09；下面这些现场现象是**用户报告**，不是本工具逐项复测，也不改变包里的 NOT_RUN 记录。
- **已知现场问题（用户报告，根因未定案）**：test07 系列打开 LUT 内核模块后随即崩溃并重启；T07R2 / T07R3 断电后再点 `Load Addon` 崩溃；安装 test09 后用户报告 `Load Addon` 仍有概率导致崩溃（取景页直接点击成功，原生菜单为背景时曾崩溃）。test09 依据应用层兼容修复，**不能据此声称这些现场问题已消除**。首次点 `Load Addon` 或切 LUT 内核模块开关前，请先读随包《T09-README.md》的「已知边界」。
- **已知取景限制（未解决）**：滤镜只影响 JPEG 成片，实时取景不随滤镜变化；请用 JPEG 成片核对。用户报告在悬浮菜单改 LUT 后用机身内置创意风格切换一下可刷新取景颜色（用户报告，本工具不做此处理）。
- **强制回退的未验证点**：「强制回退」的机制与 A9 工具的最后一个选项卡同源（A9 上已实机验证）；**在 A7R4A 上有两点尚未实机验证**：服务模式 FileControl 能否读写 `dat4`，以及原厂 1.11 更新跑完后是否自动把版本写回 1.11。对机身自报 1.12 / 1.13 写 1.10 后用原厂 1.11 更新包降级的路径同样尚未实机验证。
- **两个选项卡的身份检查不同**：**部署 T09** 只接受 **ILCE-7RM4A / 固件 1.11**；**强制回退** 只校验机型和序列号指纹，所以机身自报 1.10、1.11、1.12、1.13 都能连。其它机型在连接身份检查时被拒绝，不会写入。
- **诊断不检查禁用标记**：内置安装器的 `--diag` 不检查 `/mnt/disable_hook`、`/mnt/disable.txt`、`/tmp/disable_hook`、`/tmp_bt/r4a-v81.DISABLE`。若你曾人为禁用插件，请先停止并保留现状。
- 除以上几条之外，**由本工具完成的写入操作（部署、卸载、强制回退）未经 A7R4A 实机逐项复测**；离线单测、静态核对和 exe 自检只证明对应那一层。

## 前提

- Sony **ILCE-7RM4A**，固件 **1.11**。其它机型、其它固件版本部署页一律拒绝。
- Windows 10 或 Windows 11。
- 一根**能传数据**的 USB 线（不是只能充电的线）；有电的电池。
- 跑原厂更新程序时（只在[强制回退](#强制回退写-dat4110用原厂-111-更新包整机恢复)才需要）：满电或接电源，以及**自备**原厂 1.11 更新包：
  - Windows：https://di.update.sony.net/NEX/xve6527e26/Update_ILCE7RM4AV111.exe
  - macOS：https://di.update.sony.net/NEX/xve6527e26/Update_ILCE7RM4AV111.dmg
- 不需要安装 Python，不需要安装程序；只有让本工具**自动装驱动**时才需要以管理员身份运行。
- 如果相机之前装过别的插件、或人为禁用过插件，先读完[先看这里](#先看这里证据等级与已知限制)与随包《T09-恢复说明.md》。

## 下载安装包

- Release 页面：https://github.com/zhangjb029/ILCE-7RM4A_T06R1_Project/releases/tag/v1.1.0
- 附件（**只下载 exe 即可**）：

| 附件（GitHub 页面上的名字） | 大小 | SHA-256 |
|---|---:|---|
| `ILCE-7RM4A_LUT.Addon_Project_v1.1.0.exe` | 39,742,836 B（约 37.9 MB） | `7e294b172652a2c45f5f081f0c75654f4301bbc298227a507a8a26a259376763` |
| `ILCE-7RM4A_LUT.Addon_Project_v1.1.0-source.zip` | 25,024,266 B | `efbd209b006d25ecf0d2ddff744eac8f1f423ec7b4bf7b2941e9ce54d9ddb8e9` |
| `SHA256SUMS.txt` | 219 B | — |

> **文件名里的 `&` 怎么变成了 `.`？** GitHub Releases 不接受附件名里的 `&`，上传时自动把它替换成 `.`。文件字节没有变：本地构建产物和 `SHA256SUMS.txt` 里用的是原名 `ILCE-7RM4A_LUT&Addon_Project_v1.1.0.exe` / `ILCE-7RM4A_LUT&Addon_Project_v1.1.0-source.zip`，哈希就是上表这两个。

校验（PowerShell）：

```powershell
Get-FileHash -LiteralPath '.\ILCE-7RM4A_LUT.Addon_Project_v1.1.0.exe' -Algorithm SHA256
# Hash 一栏应为 7E294B172652A2C45F5F081F0C75654F4301BBC298227A507A8A26A259376763
```

把 exe 放到一个固定的位置（比如 `C:\R4ATool\`），别在压缩包里直接运行。没有安装程序，也没有卸载程序。运行时它会在 exe 旁边建 `sessions\` 文件夹，用来放诊断报告、部署日志与回退备份（窗口日志区开头会显示实际路径）——**不要删**。

## 一步一步做

下面是完整流程。如果你是一个 AI agent 在照着执行：**标了 ⚠ 的步骤会写入相机，请先取得使用者确认再动手。**

### 第 0 步：确认相机

相机上 **MENU → 设置 → 版本**：机身必须是 **ILCE-7RM4A**，版本必须是 **1.11**。

不符就停手。不同固件版本的参数地址不同，程序本来也会拒绝：

- 机身自报 **1.12 / 1.13**：只能用「强制回退」写 1.10，再跑原厂 1.11 更新包刷回 1.11（见[强制回退](#强制回退写-dat4110用原厂-111-更新包整机恢复)）；
- 机身自报 **1.10**：先用原厂更新包升到 1.11。

### 第 1 步：拿到程序并校验

从 [Release](#下载安装包) 下载 `ILCE-7RM4A_LUT.Addon_Project_v1.1.0.exe`，按上一节核对 SHA-256。校验值对不上就别运行；重新下载。

### 第 2 步：过 Windows 这一关

双击 exe。Windows 可能弹「Windows 已保护你的电脑」，点 **「更多信息」→「仍要运行」**。

exe 没有数字签名（证书一年几百美元）。杀毒软件也可能报毒，因为它要直接访问 USB 设备。源码就在本仓库里，想确认可以自己读。

打开后窗口标题是 `ILCE-7RM4A 悬浮菜单部署工具  v1.1.0`，上方两个选项卡：**部署 T09**、**强制回退**，底部是日志。启动后程序会自动跑一次「① 校验安装包」（离线，不连相机）——第一次做可以跳到[第 5 步](#第-5-步校验安装包)看输出。

### 第 3 步：连接相机

1. 保证相机电池有电。关掉 Imaging Edge 等其它会占用相机的软件；电脑上**只连这一台相机**（拔掉其它相机和读卡器）。
2. 相机上设置：
   - **USB 连接模式 → 大容量存储**
   - **USB LUN 设置 → 多重**
   - **蓝牙 → 开**
   - **触控 → 开**
   - 飞行模式 → 关
3. 用能传数据的 USB 线把相机连到电脑，相机开机。

### 第 4 步：给相机装驱动

本工具和内置安装器通过 libusb 与相机通讯。这台相机第一次给本工具用时，需要让 Windows 把相机接口绑定到 **libusb-win32** 驱动。两种方式选一种：

**方式 A：让本工具自动装（第一次最省事）**

在「部署 T09」页的 **「③ 部署 T09（会写入相机）」** 里勾选
**「自动安装/绑定 libusb-win32 驱动（需要管理员权限；默认关闭，自己装过驱动就不用勾）」**，弹出 UAC 时点允许。
这个勾对后面的只读诊断、部署、卸载都生效；已经装过驱动的话不用勾，取消勾选即可。
（它调用随包的 `wdi-simple.exe` + `libusb0.dll` 来安装驱动。）

**方式 B：用 Zadig（A9 工具也是这么装的）**

1. 相机关机 → 插 USB 线 → 相机开机。这时资源管理器里应该能看到存储卡。
2. 打开 **[Zadig](https://zadig.akeo.ie/)**（免费、免安装）。
3. **Options → List All Devices**。
4. 在下拉列表里选中你的相机，可能显示为 `Sony Digital Still Camera` 之类。
5. 确认右侧目标驱动是 **libusb-win32**，不是的话点箭头切换。
6. 点 **Install Driver**（或 **Replace Driver**），等它完成。

> **不要选中 `USB Input Device` / VID `054C` PID `0994`。** 那是相机的 USB *输入*接口，不是本工具要操作的那个。改错了会让电脑上的输入设备出问题。

**会看到：** 装好后资源管理器里看不到存储卡了，还可能弹「需要格式化」。**这是正常的，不要格式化。** 文末[把相机还给 Windows](#把相机还给-windows)讲了怎么恢复。

**如果程序提示 `Service device not found`**（`054C:0336`）：相机已经切到服务模式，但 Windows 还没给这个**新出现**的 USB 设备装驱动。相机不要拔线，再打开 Zadig → Options → List All Devices，给列表里新出现的 Sony 设备（名字里通常带 `(Interface 1)`）也装一次 libusb-win32，然后回到程序点「重试」。重试凭据一小时后失效；失效了就拔掉相机、回到大容量存储模式，重新点诊断。

### 第 5 步：校验安装包

这一块**离线，不连接相机**。启动时程序会自动跑一次，也可以随时点 **「校验安装包」** 重跑。

**正常的话**，日志出现：

```
内置 T09 资源校验通过：7 个文件，26920157 字节，安装器 sha256 9266b497e6a2…
离线冒烟测试通过（WIN_ONECLICK_SMOKE_OK）。
```

① 区的状态行变成：`校验通过：7 个文件，安装器 sha256 9266b497e6a2…，离线冒烟测试通过（退出码 0）。`

校验的是随程序附带的 7 个 T09 冻结文件（逐项大小与 SHA-256）以及安装器自己的离线冒烟测试。校验没过时状态行显示「校验失败：…」，日志会给出原因——通常是下载不完整或文件被改动过，**重新下载完整的 exe**，不要绕过。

### 第 6 步：只读诊断

确认[第 3 步](#第-3-步连接相机)的相机设置，点 **「只读诊断」**。

程序会调用内置安装器：临时开启服务终端、跑只读诊断（不写入机身）、结束时尝试关闭。报告保存在 `sessions\deploy\<时间戳>-diag\diag.txt`，日志里会显示「诊断报告：…」和「会话目录：…」。

诊断完成后，页面显示 **机身状态**、理由、以及报告路径。按状态决定能点什么：

| 诊断显示的机身状态 | 含义 | 能点的操作 |
|---|---|---|
| **原厂干净，可部署** | `preload` 不存在，三个目标文件都不存在，也没有旧插件文件 | **部署 T09** |
| 已安装当前 T09 包 | 三个目标文件齐全，哈希与当前包一致，`preload` 指向本 hook（升级安装留下的 `.pre-v3c-backup` 不算冲突） | 卸载 / 回退 T09 |
| 已安装其它内容/旧版本 | 三个目标文件齐全，但哈希与当前包不符（例如装着 T06R1 或 test07 / test08） | 卸载 / 回退 T09 |
| 安装不完整或状态不一致 | 只有部分目标存在或 `preload` 与文件不一致 | 卸载 / 回退 T09 |
| 存在冲突或旧插件文件 | `preload` 含其它条目，或存在 charo 文件、未安装时的 `.pre-v3c-backup` 等旧文件，或未安装但残留运行日志 | 卸载 / 回退 T09 |
| 状态不明 | 报告缺失、段落不全、返回码异常，或 FILES 与 SHA256 互相矛盾 | 卸载 / 回退 T09 |

**只有「原厂干净，可部署」才启用「部署 T09」**，其它状态一律不覆盖安装。诊断失败或报告无法解析时，两个写入按钮都保持禁用；看日志提示修正后重新诊断。

两点说明（升级或诊断里看到 `/tmp/a6400-autoexec.so`、`.pre-v3c-backup` 时不用慌）：

- **`/tmp/a6400-autoexec.so`**：ILCE-7RM4A 上 `/etc` 与 `/tmp` 是 `/dev/nflasha10` 的同一个挂载点，`/tmp/a6400-autoexec.so` 与 `/etc/a6400-autoexec.so` 是同一个文件的两个路径。只要 `/etc/a6400-autoexec.so` 存在，它按挂载别名处理，不算旧插件文件；诊断摘要会附一行说明。只有 `/etc/a6400-autoexec.so` 不存在而 `/tmp/a6400-autoexec.so` 存在时，才判为旧插件文件冲突。
- **`*.pre-v3c-backup`**：T09 安装器覆盖已有目标前，会先把旧文件另存为 `<原名>.pre-v3c-backup`。所以从 test07 / test08 直接升级后机身会多出 `/tmp/a6400-autoexec.so.pre-v3c-backup`、`/tmp/a6400-film-boot-v15.tar.pre-v3c-backup`。三个目标文件齐全时，分类器把它当「安装器升级备份」并在摘要里说明（不算冲突）；三个目标不齐全时仍按旧插件文件冲突处理。`--rollback` 会按安装器的固定清单清理这些备份。

### 第 7 步：部署 T09（会写入相机）

只有诊断显示「原厂干净，可部署」时，**「部署 T09」** 按钮才可用。

1. 点 **「部署 T09」**，确认框里会列出将要写入的文件。确认后点「是」。
2. 等它跑完。**期间不要拔线，不要操作相机。**
3. **成功标志**：日志出现
   ```
   部署成功：V3_CLITE_DEPLOY_OK package=e6a3fd83037ad321（退出码 0）
   ```
   安装器原始输出里还会有 `V3_CLITE_DEPLOY_OK package=e6a3fd83037ad321 version=V4.1-SLEM-hany`（`version=V4.1-SLEM-hany` 是上游遗留字符串，与本包功能无关；只看到上传进度或窗口消失不能算成功）。
4. 成功后页面提示：请拔掉 USB、关机、取电池 10 秒、重启，然后做一次自然触摸并按住 MENU + AEL。

**如果失败：不要重复安装。** 保留窗口日志和 `sessions` 目录，按随包[《T09-恢复说明.md》](src/data/t09/T09-恢复说明.md)处理。

### 第 8 步：首次启动（关键）

1. 部署成功后**拔掉 USB**。
2. 保持**蓝牙开**、**触控开**。
3. 正常关机，**取出电池等 10 秒**，再装回开机。
4. 开机后等系统进入取景 HUD（给 RAM 展开与 guard 安装留时间，约 **5–10 秒**）。
5. **在屏幕上做一次自然触摸并松开**（任意非按钮区域即可）。这一步触发一次性装载：之后悬浮层常驻。若没有出现预期效果，不必反复重启，先记录现象。
6. 按住 **MENU + AEL** 约 **1–2 秒**，召出悬浮层。

### 第 9 步：使用六页悬浮菜单

- 标题显示 `1/6`…`6/6`；`Previous` / `Next` 翻页（六页循环）；`Close` 关闭，或打开后 **60 秒**倒计时自动关闭（从打开悬浮层起计时，操作不会延长）。关闭后再按 MENU + AEL 可重新打开。
- 第 1 页按 `Previous` 或第 5 页按 `Next` 进入第 6 页。
- 悬浮层打开期间会暂时抑制 Addon（若已加载），关闭后恢复。

| 页码 | 标题 | 内容与操作 |
|---|---|---|
| 1/6 | `Shutter Sound \| 1/6` | 快门声状态、**`Load Addon`** 按钮、加载状态行、`Native MENU touch: ON/OFF` 开关。首次进入显示 `Addon: verify on load`（还没做整文件校验，点了才校验）；点 `Load Addon` 后悬浮层立即关闭，后台线程校验并加载，之后重新打开看状态。 |
| 2/6 | `LUT Filter \| 2/6` | `Filter: <名称> >`（点击循环选择）；`Save` 提交本次滤镜选择，`Cancel` 放弃；状态行。 |
| 3/6 | 已保存参数（只读） | 已保存外观及 10 个参数：`Contrast`、`Highlights`、`Shadows`、`Fade`、`Saturation`、`Curve Black`、`Curve Shadow`、`Curve Mid`、`Curve Hi`、`Curve White`。已保存为 OFF 时显示 `Filter OFF; parameters inactive`。 |
| 4/6 | `Tone` | 5 行：`Contrast`、`Highlights`、`Shadows`、`Fade`、`Saturation`，每行 `-` / 数值 / `+`。 |
| 5/6 | `Curve` | 5 行：`Black`、`Shadow`、`Mid`、`Highlight`、`White`，每行 `-` / 数值 / `+`。 |
| 6/6 | `Addon Debug`（只读） | 8 行加载诊断：`Load`、`Addon`、`Step`/`Check`、`Tab7`/`Sound`、`Input`/`Touch`、`PB ctx`/`Focus`、`EXIF`/`Owner`、`LUT`。 |

**LUT 滤镜（第 2 页）与调参（第 4、5 页）的规则**

- 第 2 页点 `Filter: <名称> >` 循环选择，再点 `Save` 才提交；点 `Cancel` 不提交。**首次进入第 2 页**可能依据既有 LUT 历史或中断日志自动恢复三表——即使这次没点 Save，也可能有写入。
- 第 4、5 页每按一次 `+` 或 `-` 只变化一档。范围：`Fade` 0..9，其余 `-9..9`；`Curve` 的 `Black` 0..9、`White` `-9..0`、`Shadow` / `Mid` / `Highlight` `-9..9`；到边后继续点不越界。
- **只有已保存的非 OFF 外观可编辑**；已保存 OFF 时两页显示 `--` 和 `Filter OFF - inactive`，按钮不生效。
- 第 4、5 页共用同一份暂存值：改完在第 4 或第 5 页点一次 `Save` 合并提交两页；`Cancel`、`Close`、MENU+AEL 关闭或 60 秒超时都会丢弃未保存的暂存值。状态行区分 `Saved - use -/+ to edit`、`Edited - Save or Cancel`、`Save failed E-xxx`。
- 第 2 页若已选了还没保存的滤镜，必须先 `Save` 或 `Cancel`，否则第 4 / 5 页显示 `Save or Cancel filter first` 并禁止编辑。
- **取景限制**：滤镜只影响 JPEG 成片，实时取景不随滤镜变化；请拍 JPEG 成片核对。不要把取景未变化当成失败，也不要把取景变化当成通过依据。

**Addon 加载（第 1 页）与 Addon Debug（第 6 页）**

- 启动**不会自动加载** Addon。点 `Load Addon` 后，后台线程验证 `/tmp_bt/addon_a7r4a_stage2.so`（普通文件、精确 700,304 字节、SHA-256 `d60ef177…7623`）、读选项并 `dlopen`。
- 第 1 页状态行常见值：

  | 状态行 | 含义 |
  |---|---|
  | `Addon: verify on load` | 尚未加载；点 `Load Addon` 才开始 |
  | `Loading...` / `Addon: loading` | 已排队 / 后台加载中 |
  | `Addon initializing` / `Addon: checking` | 校验通过，内层初始化中 |
  | `Addon Loaded` + `Addon: ready` | 加载成功（也可能显示 `Addon: sound unavailable`、`Addon: focus unavailable`、`Addon: touch unavailable`） |
  | `Addon: waiting for Tab7`、`Addon partial` / `Addon: Tab7 failed`、`Addon inactive`、`Addon: self-test failed`、`Addon: stopped`、`Addon: status unavailable` | 中间或失败状态 |
  | `Load Addon (Retry)` + `Addon: bad payload E<code>` | 失败：E-1 未放置、E-2 非普通文件、E-3 大小不符、E-4 SHA-256 不符；`Addon: invalid options` 为 E-5、`Addon: dlopen failed` 为 E-6、`Addon: thread start failed` 为 E-9 |

  失败**不会自动重试**，可手动点重试；成功后不会重复加载。加载器日志与注入日志都在 RAM（`/tmp_bt/a7r4_addon_loader.log`、`/tmp_bt/a7r4_addon.log`），重启即消失。加载成功后，若内层就绪且输入 / 触摸可用，`Native MENU touch` 会显示 `Owned by Addon`，V8.1 的触摸开关不再可开。
- 第 6 页 `Addon Debug` 只读：`Load`（本次进程尝试次数、外层步骤 idle/thread/verify/options/open/status/done 与返回值）、`Addon`（内层状态）、`Step`/`Check`、`Tab7`/`Sound`、`Input`/`Touch`、`PB ctx`/`Focus`、`EXIF`/`Owner`、`LUT`（应用层开关阶段）。`--` 表示无记录，`E0` 仅表示外层返回 0。进入时刷新，之后仅在第 6 页可见时每 250 ms 至多检查一次；查看不会触发加载、LUT 开关、读卡或写配置。**崩溃后无法回看。**
- **已知风险**：用户报告 test07 系列在 Tab7 打开 **LUT 内核模块**后随即崩溃并重启；test09 不再默认禁用该模块（是否开启由你在菜单里决定）。内嵌 `fl4.ko` 与上游逐字节相同，FL4 回滚异常未消除；首次开启仍在原生菜单调用上下文，原生菜单并发读取、彻底断电重载均未实机验证。首次开启前请先读《T09-恢复说明.md》；出现任何崩溃 / 重启 / 卡死立即停止，拍屏幕照片并保留重启前可取的 `/tmp_bt/` 日志，**不要反复重试**。
- **E-3 搁置**：T07R2 复刷后曾出现 `Lut unavailable` E 码（离线定位为 `LUT unavailable | E%d`，更可能为 `E-3` 或 `E-203`，根因未定案）；test09 未修改三表引擎与历史恢复。若再现，拍第 2 页完整状态行并停止，不要反复 Load Addon 或换包。
- Addon 侧 LUT 与 V8.1 的 LUT 是两套引擎，互不排斥，也不保证叠加效果。

### 第 10 步：卸载 / 回退 T09

**正常卸载**（相机还能正常操作）：

1. 在悬浮菜单**第 2 页把滤镜选回 OFF 并 `Save`**，确认状态。
2. 拍一张 JPEG，确认成片恢复原厂基线（不能只看实时取景）。
3. 回到电脑，在「部署 T09」页点 **「④ 卸载 / 回退 T09」**（先确认已完成只读诊断；诊断状态非「原厂干净」时按钮可用），确认。
4. **成功标志**：日志出现
   ```
   卸载成功：V3_CLITE_ROLLBACK_OK（退出码 0）
   ```
5. 拔 USB → 关机 → **取电池等 10 秒** → 重启，确认原厂功能与 JPEG 色彩基线；需要时重新做一次只读诊断核对状态。

卸载会删除 `/etc/a6400-autoexec.so`、`/tmp/autoexec.sh`、`/tmp/a6400-film-boot-v15.tar`，从 `/etc/ld.so.preload` 删掉本 hook 行（为空则删除该文件），并按安装器固定清单清理旧辅助文件和 `.pre-v3c-backup` 备份。**卸载不会恢复外观表**（已 Save 的滤镜 / 参数需要自己在机身里改回，或走强制回退整机恢复），也不会还原任意安装前快照。

**如果已经出现异常**（崩溃、反复重启、触摸失灵、拍摄异常）：

- 立即停止测试，保留本次输出、屏幕照片 / 录像，以及重启前能取到的 `/tmp_bt/a7r4_addon.log`、`/tmp_bt/a7r4_addon_loader.log`、`/tmp_bt/r4a_opts`（注意 `/tmp_bt` 是 RAM，重启即消失）。
- 相机仍能正常开机、只是悬浮层异常：尽量用本页的「卸载 / 回退 T09」卸载，或重启后在正常模式下进大容量存储再卸载。
- 卡在启动阶段：可取电池等 10 秒重启一次；仍异常时**不要连续重启**。本包不附带自动救砖脚本；完整 1.11 分区备份保存在 `F:\固件\sessions\ff01_backups\ff01_backup_ILCE-7RM4A_1.11_20261207_130609`（manifest sha256 `d07bc18c…be7b9`）。该备份可读、通道可用都不等于整分区恢复写入已验证，不要用其它机型 / 固件版本的恢复工具或旧快照回写。
- 不要为了消除加载项去删 `/tmp_bt` 里的文件或改写受保护分区；应急开关（`/mnt/disable_hook`、`/mnt/disable.txt`、`/tmp/disable_hook`、`/tmp_bt/r4a-v81.DISABLE`）只是调试用，不能替代卸载。详见随包[《T09-恢复说明.md》](src/data/t09/T09-恢复说明.md)。

## 强制回退：写 dat4=1.10，用原厂 1.11 更新包整机恢复

![强制回退选项卡](docs/assets/img/tool-reset.png)

第二个选项卡用来把相机**整体**刷回原厂——不是把某个分区写回备份，而是让 Sony 自己的更新包重写固件。

**它改的是什么**：`/setting/updater/dat4`，2 个字节，小端 BCD 的版本串。这不是「副本」——它就是相机在「设置 → 版本」里显示的那个值的来源。

官方更新器只在「包版本高于机身自报版本」时才肯刷，所以把机身写成 **1.10**，**1.11** 的更新包就又能装了。支持机身自报 **1.11 / 1.12 / 1.13**：都会先写成 1.10，再刷原厂 1.11 更新包；**1.12 / 1.13 刷完即降级到 1.11**。更新会把固件分区整块换回原厂，T09 悬浮菜单、Addon 与其它分区改动随之消失。

### 怎么做

1. 相机设为「大容量存储」，USB 连电脑（驱动仍按[第 4 步](#第-4-步给相机装驱动)）。切到 **「强制回退」** 选项卡 → 点 **「读取版本」**。
   日志出现 `事务结果：READ_ONLY_COMPLETE`，状态行会告诉你当前机身自报版本（例如 `当前机身自报版本 1.11（dat4 = 11 01）：这是原厂状态…`）。
   - 读到的 `dat4` 必须是 1.10 / 1.11 / 1.12 / 1.13 之一；**其它值本工具不处理，不会做任何写入。**
   - 强制回退页只校验机型和序列号指纹，不要求固件是 1.11。
2. 点 **「写入 1.10」**，确认。日志出现 `事务结果：WRITE_VERIFIED`。
3. 正常关机，**拔掉 USB**，**取下电池等约 10 秒**，再装回开机。
4. **相机 MENU → 设置 → 版本，确认显示的是 1.10。** 如果仍显示原来的版本（1.11 / 1.12 / 1.13），说明没写进去——回来点「读取版本」看 `dat4` 的实际值，**不要直接去更新**。
5. **把相机的驱动换回 Windows 自带的「USB 大容量存储设备」**（官方更新程序认不出 libusb）。操作见[把相机还给 Windows](#把相机还给-windows)。资源管理器里重新出现存储卡就说明换回来了。
6. 相机连接模式选「大容量存储」，USB 连电脑，运行你自备的 **原厂 1.11 更新程序**，按提示走完。
  - Windows：https://di.update.sony.net/NEX/xve6527e26/Update_ILCE7RM4AV111.exe
  - macOS：https://di.update.sony.net/NEX/xve6527e26/Update_ILCE7RM4AV111.dmg
8. 更新结束后，版本号应回到 1.11（原本 1.12 / 1.13 即降级到 1.11），T09 等分区改动消失。

**更新期间请接电源或保证电量充足，中途绝不能拔线。**

### 改回去

如果写了 1.10 又改主意、或者更新一直失败，点 **「写回 1.11」** 可以把版本号恢复原样（只在读到 1.10 时可用）。更新成功的话不需要这一步。

### 已知限制

- 「写 `dat4` → 跑官方更新 → 版本自动写回」这条完整链路**只在 A9（6.00）上实机验证过**。**在 A7R4A 上有两点尚未实机验证**：服务模式 FileControl 能否读写 `dat4`；原厂 1.11 更新跑完后是否自动把版本写回 1.11。
- 更新脚本可能覆盖 `/setting` 下的配置（参考 A9 同类流程；A7R4A 上未逐项核对）。更新后若发现某项设置不是原厂状态，按原厂更新流程重新核对。
- 更新中途失败、断电、半途拔线这些情况都没有试过。
- 只支持 ILCE-7RM4A。不附带原厂 1.11 更新程序，请自备。
  - Windows：https://di.update.sony.net/NEX/xve6527e26/Update_ILCE7RM4AV111.exe
  - macOS：https://di.update.sony.net/NEX/xve6527e26/Update_ILCE7RM4AV111.dmg
- 写入前程序会先把原值快照和 journal 落盘到 `sessions\firmware\`；回读不一致时不会重试、不会自动回滚。每会话最多写一次。

## 出问题了怎么办

先看窗口底部日志的提示（它通常已经给出了下一步）。下表是常见的几条：

| 日志里看到 | 意思 | 怎么办 |
|---|---|---|
| `内置 T09 资源校验失败` | 随程序附带的 T09 文件大小或 SHA-256 与冻结清单不符 | 重新下载完整的 exe；校验不过不要部署（此时还没连相机，机身没有写入） |
| `安装器离线冒烟测试失败` | 内置 `a6400_win_deploy.exe` 没过 `--smoke-test` | 重新下载完整的 exe；发生在连接相机之前，机身没有被写入 |
| 没有找到相机 | 没匹配到相机 | 检查：相机开着、USB 连接模式为「大容量存储」、USB LUN 为「多重」、相机已绑定 libusb-win32 驱动、只连一台相机、换线 / 换 USB 口 |
| `尚未完成連線` / `Operation timed out` | 安装器没连上相机或等待超时 | 同上；并确认驱动（可勾选自动装驱动并以管理员运行），关掉 Imaging Edge |
| `Service device not found` | 相机已进服务模式，但新设备 `054C:0336` 没驱动 | 相机不要拔线，用 Zadig 给新出现的 Sony 设备装 libusb-win32 → 点「重试」（见[第 4 步](#第-4-步给相机装驱动)） |
| `Operation not supported or unimplemented`（libusb -12） | 接口没绑 libusb 驱动，或传输中掉线 | 用 Zadig 重装 libusb-win32 后拔线重插；或关机重开、换线 / 换口 |
| `Pipe error` | USB 传输中途断了 | 关机再开机、重新插线。**每次都断在同一处就别再重试**，把日志贴到 Issues |
| `Service response exceeded` | 相机在时限内没把数据传完，程序按约定停止，没有重试 | 先换线、换 USB 口；换过仍停在同一处就保留「技术细节」反馈 |
| `Camera busy during identity request` | 相机一直回「忙」 | 关机再开机 → 拔掉 USB 重插 → 关掉 Imaging Edge 等 → 再点「读取版本」 |
| `already in service mode` | 相机停在服务模式，Windows 看不到它的存储设备 | 拔掉重插，回到「大容量存储」模式再试 |
| 找到多台相机 / `Multiple service devices` | 连着不止一台 | 只连一台 ILCE-7RM4A，拔掉其它相机和读卡器 |
| `Only ILCE-7RM4A with firmware 1.11` | 部署页只支持 ILCE-7RM4A / 1.11 | 机型或版本不符，**已经停止，没有写入**。1.12 / 1.13 走「强制回退」写 1.10 后刷原厂 1.11 包；1.10 先用原厂包升到 1.11 |
| `original libAK8975 identity mismatch` | 读到的机身原厂库 `/usr/lib/libAK8975.so` 与 FW1.11 预期不符 | 多为机型 / 版本不符或原厂库被其它工具改过；**在读取阶段就停下，尚未上传、机身没有写入**；保留完整日志 |
| `AK size` / `AK sha256` / `AK chunk=` / `AK transfer sha256 mismatch` / `AK stub rejected` / `AK patch rejected` | 安装器在 AK 阶段（读取机身原厂库 / 合成 hook）失败 | **发生在任何上传之前，机身没有写入**；不要重复安装，保留完整日志，按《T09-恢复说明.md》核对；换线 / 换口后先做只读诊断 |
| `已連線相機，但部署過程發生錯誤`（退出码 2） | 安装器连上了相机，但部署 / 卸载中途出错 | **不要重复安装！** 保留日志和 `sessions` 目录，按《T09-恢复说明.md》处理；相机还能连时回「部署 T09」页做只读诊断，再按结果决定是否卸载 |
| `遇到未预期的问题` | 不在已知列表里的异常 | 把日志整段（尤其「技术细节」几行）与 `sessions` 目录保留；相机可能有部分改动时先确认相机状态 |
| 相机上：黑屏、反复重启、触摸失灵 | 可能已进入异常状态 | 立即停止；取电池等 10 秒重启一次；仍异常不要连续重启；按《T09-恢复说明.md》与[第 10 步](#第-10-步卸载--回退-t09)「异常时」处理 |
| 第 1 页 `Addon: bad payload E…` / `Addon: dlopen failed` / `Addon: invalid options` / `Addon: self-test failed` 等 | Addon 加载失败 | 不会自动重试。记录第 6 页 `Addon Debug` 画面；可手动点 `Load Addon (Retry)` 一次；反复失败就停止并保留屏幕照片 |
| 第 2 页 `LUT unavailable` E 码（如 E-3 / E-203） | LUT 三表引擎异常（E-3 搁置项） | 拍第 2 页完整状态行并停止；**不要点 Save、不要强制切回 OFF、不要反复 Load Addon 或换包** |
| 第 4 / 5 页 `Save or Cancel filter first` | 第 2 页有未保存的滤镜选择 | 回第 2 页点 `Save` 或 `Cancel` 再回来调参 |

求助时请提供：窗口底部日志整段（含「技术细节」）、`sessions` 目录下对应会话的 `journal.json`（提供 `state` 与 `error` 字段即可）、以及你做了什么。**不要**把整份相机备份或 `Backup-original.bin` 贴出来（含相机配置数据）。

## 把相机还给 Windows

不用这个工具了，或者要让官方更新程序、资源管理器重新认出相机时（跑原厂更新程序前必须先做这一步）：

1. 关掉本工具。
2. 右键「开始」→ **设备管理器**。
3. 展开 **libusb-win32 devices**，右键下面的 `ILCE-7RM4A`（或 Sony 相机那一项）。
4. **更新驱动程序** → **浏览我的电脑以查找驱动程序** → **让我从计算机上的可用驱动程序列表中选取**。
5. 勾选 **显示兼容硬件**，在列表里选中 **USB 大容量存储设备**，点 **下一步**，等它装完。
6. 资源管理器里重新出现存储卡，就说明换回来了。

只改相机那一条，别动别的 USB 设备。如果设备管理器里仍有服务模式留下的未知设备 / 另一条 libusb 设备，拔掉相机重插一次让它回到大容量存储模式。

## 它改了什么、没改什么

- **部署 T09 写入的固定文件**：
  `/etc/a6400-autoexec.so`（机身原 `/usr/lib/libAK8975.so` + 624 B stub 现场合成）、
  `/tmp/autoexec.sh`、`/tmp/a6400-film-boot-v15.tar`（RAM 运行包）、
  `/etc/ld.so.preload`（单行 `/etc/a6400-autoexec.so`）；
  并删除 `/tmp/disable_hook`。安装器整行覆盖 `/etc/ld.so.preload`：安装前该文件里不能有其它插件条目。
- **升级安装**（从 test07 / test08 直接升上来）：安装器保留现有 hook，只备份并原子替换 `/tmp/autoexec.sh` 与 `/tmp/a6400-film-boot-v15.tar`；旧文件另存为 `*.pre-v3c-backup`（卸载时按固定清单清理）。若相机当前已经出现崩溃、反复加载失败、触摸异常或状态不可解释，**不要直接覆盖安装**，先按《T09-恢复说明.md》处理。
- **运行期间还可能发生**：首次触摸后的 LUT 初始化可能自动恢复既有 LUT 历史及未完成事务，涉及外观表写入（三表 `0x30004/5/6`）——即使没点 Save 也可能写入。首次启用、参数 Save、LUT 滤镜 Save 都会写机身设置 / 外观表。
- **不碰**：引导程序、更新系统、分区表、WBI、备份 / 恢复分区；本工具不做整分区刷写，也不附带原厂更新程序或分区镜像。安装沿用文件级部署，不会自动恢复整分区。
- **卸载清掉的**：`/etc/a6400-autoexec.so`、`/tmp/autoexec.sh`、`/tmp/a6400-film-boot-v15.tar`、`/etc/ld.so.preload` 里的本 hook 行（为空则删文件）；固定清单里的 `.pre-v3c-backup` 副本、`/tmp/a6400-charo-*` 旧文件、`/tmp/a6400-hook-err.log`、`/tmp/a6400-ui-hang.log`。**不恢复**外观表、不还原任意安装前快照、不恢复安装时被删掉的 `/tmp/disable_hook`。
- **`/tmp_bt`**：RAM 临时文件系统；`addon_a7r4a_stage2.so`、日志与选项都在里面，重启即消失。回滚不依赖也不承诺清理其它 `/tmp_bt` 下的注入文件。
- **`/setting/updater/dat4`**：只有「强制回退」页会改它（2 个字节）；部署与卸载不碰它。

## 自己构建、测试与发布

需要 Python 3.11+（开发时用 3.14）；依赖全部 vendored 在 `src/vendor/`，**不需要 `pip install`**。

```powershell
Set-Location -LiteralPath 'F:\固件\ILCE-7RM4A_T06R1_Project'
$env:PYTHONPATH = "$PWD\src"
python -X utf8 -m r4atool
```

### 单元测试

```powershell
python -X utf8 -m unittest discover -s tests -t .
```

当前 170 项。覆盖：`verify_assets`（含篡改检测与 `addon_sha256`）、诊断报告解析与状态分类（含 `F:\固件\analysis\...`、`F:\固件\T06R1\...`、`F:\固件\T09\...` 下真实报告，存在时运行；含 `/tmp/a6400-autoexec.so` 挂载别名与 `.pre-v3c-backup` 升级备份用例）、安装器封装（假 runner + 真实子进程超时）、`dat4` 白名单与事务（含 1.12 / 1.13 编码与写 1.10 路径）、USB 身份门与 receipt、错误提示映射、Tkinter 窗口门控。

### 打包 EXE

```powershell
powershell -File build/build_exe.ps1 -OutputDirectory dist
```

脚本拒绝已存在的 `OutputDirectory`，产物为 `dist\ILCE-7RM4A_LUT&Addon_Project_v1.1.0.exe`（onefile，默认窗口模式，无控制台）。版本号同时写在 `pyproject.toml`、`src/r4atool/__init__.py`、`build/r4atool.spec` 与 `build/build_exe.ps1`。

自检（不连相机）：

```powershell
$env:R4ATOOL_SELFCHECK = '1'
$env:R4ATOOL_SELFCHECK_GUI = '1'
& '.\dist\ILCE-7RM4A_LUT&Addon_Project_v1.1.0.exe'
Get-Content .\dist\selfcheck.txt    # 应出现 SELFCHECK_OK
```

自检会校验内置 7 个冻结文件（26,920,157 B）、运行 `--smoke-test`、加载 libusb 后端、核对 `dat4` 编码（1.10 / 1.11 / 1.12 / 1.13）与更新门的门控、构造两选项卡窗口并核对选项卡标题（`部署 T09`、`强制回退`）。调试时可加 `R4ATOOL_CONSOLE=1` 用控制台模式打包，日志直接打印到终端。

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
docs/releases/        发行说明（v1.0.0 / v1.0.1 / v1.1.0）
docs/assets/img/      本 README 的界面截图
```

## 版本与发行说明

| 版本 | 日期 | 说明 |
|---|---|---|
| [v1.1.0](docs/releases/v1.1.0.md) | 2026-12-26 | 内置包换成 T09（六页悬浮菜单 + Addon 加载入口，package_id `e6a3fd83037ad321`，InstallerR2）；更名 `ILCE-7RM4A_LUT&Addon_Project`，文件名带 `_v1.1.0`；分类器识别 `.pre-v3c-backup` 升级备份 |
| [v1.0.1](docs/releases/v1.0.1.md) | 2026-12-24 | 修复 T06R1 已安装状态误判；「强制回退」支持机身自报 1.12 / 1.13 |
| [v1.0.0](docs/releases/v1.0.0.md) | 2026-12-23 | 初版：ILCE-7RM4A T06R1 五页悬浮菜单部署工具 |

## 致谢与许可

- 「强制回退」选项卡（写 `dat4` → 跑官方更新 → 版本自动写回）的机制与 **[ILCE-9_Slog_Project](https://github.com/zhangjb029/ILCE-9_Slog_Project)**（A9 工具）同源；A9 的 README 与「把相机还给 Windows」、故障排查等操作说明也是本说明的参考素材。
- 冻结安装包（`src/data/t09/`）与其中的 `a6400_win_deploy.exe`、`hook-stub.bin`、`libusb0.dll`、`wdi-simple.exe`、`local-boot-package/`，以及包内 RAM 运行包里的 `addon_a7r4a_stage2.so` 等来自 A6400 Extra Menu / V81 overlay 项目的 T09 交付；它们保留各自作者与上游的条款，本仓库的 MIT 许可不覆盖这些文件（见 [NOTICE](NOTICE)）。
- 第三方组件（pmca、pyusb、libusb-1.0、importlib_resources、Cryptodome shim）的许可与来源见 [NOTICE](NOTICE)；本项目代码见 [LICENSE](LICENSE)。

Sony、ILCE-7RM4A 及相关标记是 Sony Group Corporation 的商标。本项目与 Sony 无关，也未获 Sony 认可或支持。
