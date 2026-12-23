"""Turn exceptions into one sentence the user can act on.

The user is not a developer: an exception type and a stack trace tell them
nothing. Every message here answers "what do I do next".

That said, a report that only says "something unexpected happened" cannot be
fixed either. So each message ends with a short, factual block naming the
exception, its message, the transport's note and the innermost code location —
enough to identify the fault without printing a stack trace at the user.
"""
import traceback
from pathlib import Path

# Matched against "<ExceptionType>: <message>". First hit wins.
FAILURE_HINTS = (
    (
        'Service device not found',
        '相机已经切到服务模式，但 Windows 还没给这个新设备（054C:0336）装驱动。\n'
        '请打开 Zadig → Options → List All Devices，选新出现的 Sony 设备 → 安装 libusb-win32；'
        '装好后点「重试」。相机不要拔线。',
    ),
    (
        'Camera busy during identity request',
        '读相机信息超时（相机一直回「忙」）。常见原因有三种：相机还停在上一次的服务模式、'
        'USB 驱动被换过、或者有别的软件（Imaging Edge 之类）正占用相机。\n'
        '处理：关机再开机 → 拔掉 USB 重插 → 关掉其他占用相机的软件 → 再点「读取版本」。',
    ),
    (
        '没找到相机',
        '没有找到相机。请确认三件事：\n'
        '① 相机已开机，USB 连接模式选的是「大容量存储」，USB LUN 设为「多重」；\n'
        '② 已经给这台相机装过 libusb-win32 驱动（Zadig，或 T06R1 安装器的驱动流程）；\n'
        '③ 换一根数据线或换一个 USB 口再试。',
    ),
    (
        '找到多台相机',
        '现在连接了不止一台相机。请只连接一台 ILCE-7RM4A，拔掉其他相机和读卡器，再试。',
    ),
    (
        'already in service mode',
        '相机停在服务模式，Windows 里没有它的存储设备。请把相机拔掉重插，回到「大容量存储」模式，再试。',
    ),
    (
        'Only ILCE-7RM4A with firmware 1.11',
        '这个选项卡只支持 ILCE-7RM4A 固件 1.11。你连接的机型或版本不符，已经停止，没有写入任何东西。\n'
        '其他机型的参数地址不同，强行写入可能损坏相机配置。\n'
        '如果相机显示的是 1.10、1.12 或 1.13：可以切到「强制回退」页（那个选项卡不限制版本），'
        '把机身写成 1.10 后跑原厂 1.11 更新包刷到 1.11；或者先用原厂更新包升到 1.11 再回来部署。',
    ),
    (
        'Pipe error',
        'USB 传输中途断了。相机此时可能已经从 USB 上消失，需要关机再开机、重新插线才能连回来。\n'
        '如果每次都在同一处断：先换一个 USB 口和一根线再试；换了仍然断在同一处，'
        '那就多半不是线的问题。请保留窗口日志和 sessions 目录，把它贴到项目的 Issues 里——'
        '反复重试通常没用。',
    ),
    (
        'Multiple service devices',
        '同时出现了多台服务模式设备。请只连接一台相机，拔掉其它相机，再试一次。',
    ),
    (
        'Service response exceeded',
        '读取超时：相机在时限内没有把这一段数据传完，程序按约定停止，没有重试。\n'
        '如果每次都在同一处停下，先换一根线和一个 USB 口再试；换了仍然一样，'
        '说明不是线的问题，请把「技术细节」原样反馈。',
    ),
    (
        'Operation not supported or unimplemented',
        'USB 驱动层回了一个「不支持这个操作」（libusb -12，LIBUSB_ERROR_NOT_SUPPORTED）。\n'
        '在 Windows 上通常是两种情况之一：\n'
        '① 相机这个接口没有绑定 libusb 兼容的驱动——用 Zadig 重新装一次'
        '（Options → List All Devices，选中相机那一项，装 libusb-win32），装完拔线重插；\n'
        '② 传输中途相机掉线或者被重置了——关机重开，换一根线、换一个 USB 口再试。',
    ),
    # ---- T06R1 frozen installer failures -----------------------------------
    (
        '内置 T06R1 资源校验失败',
        '随程序附带的 T06R1 安装包文件校验不通过（大小或 SHA256 与冻结清单不一致）。\n'
        '可能是下载不完整或文件被改动过。请重新下载/解压完整的发行包，不要在这种状态下部署。',
    ),
    (
        '安装器离线冒烟测试失败',
        '内置的 a6400_win_deploy.exe 没有通过离线冒烟测试（--smoke-test 未输出 WIN_ONECLICK_SMOKE_OK）。\n'
        '这发生在连接相机之前，机身没有被写入。请重新下载/解压完整的发行包再试。',
    ),
    (
        'original libAK8975 identity mismatch',
        '安装器读到的机身原厂库 /usr/lib/libAK8975.so 与 ILCE-7RM4A FW 1.11 的预期身份不符'
        '（预期 45428 字节、sha256 286e6848…）。\n'
        '常见原因：相机不是 ILCE-7RM4A 1.11，或者这个原厂库已被其它工具改过。\n'
        '安装器在读取阶段就停下了，发生在任何上传之前，机身没有被写入。请保留完整日志。',
    ),
    (
        'AK size',
        '安装器读取机身原厂库 /usr/lib/libAK8975.so 时失败（AK 阶段报错），发生在任何上传之前，机身没有被写入。\n'
        '不要重复安装。请保留完整日志，按 T06R1《恢复说明.md》核对；若相机正常，可先做只读诊断确认状态。',
    ),
    (
        'AK sha256',
        '安装器读取机身原厂库 /usr/lib/libAK8975.so 时失败（AK 阶段报错），发生在任何上传之前，机身没有被写入。\n'
        '不要重复安装。请保留完整日志，按 T06R1《恢复说明.md》核对；若相机正常，可先做只读诊断确认状态。',
    ),
    (
        'AK chunk=',
        '安装器读取机身原厂库时在某个分块出错（InstallerR1 会报告 AK 分块位置与首个错误分块）。\n'
        '这发生在任何上传之前，机身没有被写入。不要重复安装；请保留完整日志，换一根线/换 USB 口后先做只读诊断。',
    ),
    (
        'AK transfer sha256 mismatch',
        '安装器读到的机身原厂库传输校验不一致（AK 传输 sha256 不符），发生在任何上传之前，机身没有被写入。\n'
        '不要重复安装；请保留完整日志，换一根线/换 USB 口后先做只读诊断。',
    ),
    (
        'AK stub rejected',
        '安装器拒绝了随包的 hook-stub.bin 或合成结果（AK stub 阶段），发生在任何上传之前，机身没有被写入。\n'
        '这说明内置安装包文件可能不完整，请重新下载/解压发行包。',
    ),
    (
        'AK patch rejected',
        '安装器拒绝了合成出的 hook（AK patch 阶段），发生在任何上传之前，机身没有被写入。\n'
        '请保留完整日志并重新下载/解压发行包；不要重复安装。',
    ),
    (
        '已連線相機，但部署過程發生錯誤',
        '安装器已经连上相机，但在部署/卸载中途出错（退出码 2）。\n'
        '不要重复安装！请保留完整日志和 sessions 目录，按 T06R1《恢复说明.md》处理；'
        '相机还能正常连接时，回到「部署 T06R1」页做一次只读诊断，再根据诊断结果决定是否卸载。',
    ),
    (
        '尚未完成連線',
        '安装器没有连上相机。请确认：\n'
        '① 相机已开机，USB 连接模式为「大容量存储」，USB LUN 设为「多重」；\n'
        '② 相机接口已绑定 libusb-win32 驱动（可用 Zadig 安装，或勾选「自动安装/绑定驱动」并以管理员身份运行本程序）；\n'
        '③ 只连接这一台相机，关掉 Imaging Edge 等其它相机软件；\n'
        '④ 换一根线或换一个 USB 口再试。',
    ),
    (
        'Operation timed out',
        '安装器等待相机连接超时：相机可能没有开机、不在「大容量存储」模式，或者没有绑定 libusb-win32 驱动。\n'
        '请检查连接模式与驱动后重新点「只读诊断」。',
    ),
)

FALLBACK = (
    '遇到未预期的问题：这不是程序认识的已知故障，没有现成的处理建议。\n'
    '请把窗口下方日志整段复制下来，尤其是下面「技术细节」那几行——'
    '它们记录了程序收到的原始错误类型、错误内容和出错时 USB 传输所处的阶段，'
    '是定位这个问题的唯一线索。\n'
    '如果相机已经发生了部分改动，请保留 sessions 目录，并在相机上确认功能是否正常。'
)


_PACKAGE = Path(__file__).resolve().parent


def _is_ours(filename: str) -> bool:
    """True for a frame in this package, as opposed to vendored pyusb."""
    try:
        return Path(filename).resolve().parent == _PACKAGE
    except OSError:
        return False


def _detail(error: BaseException) -> str:
    """The raw failure, plus whatever the transport attached to it.

    ``usbdev._read_bounded`` adds a note naming the phase, frame and byte
    counters at the moment the read failed. That note is the difference between
    "something went wrong" and a report that can be acted on, so it travels with
    every message instead of only living in a traceback nobody sees.

    The innermost frame is named too — but on this path it is usually inside
    vendored ``libusb1.py``, which points at pyusb rather than at what the tool
    was doing. Two of this package's own frames follow it for that reason.
    """
    lines = [f'{type(error).__name__}: {error}']
    for note in getattr(error, '__notes__', None) or ():
        lines.extend(f'    {part}' for part in str(note).splitlines())
    frames = traceback.extract_tb(error.__traceback__) if error.__traceback__ else []
    if frames:
        last = frames[-1]
        lines.append(f'    位置：{Path(last.filename).name}:{last.lineno} {last.name}()')
        ours = [frame for frame in frames[:-1] if _is_ours(frame.filename)]
        for frame in ours[-2:]:
            lines.append(f'      ← {Path(frame.filename).name}:{frame.lineno} {frame.name}()')
    return '\n'.join(lines)


def user_message(error: BaseException) -> str:
    """The advice for a known failure, then the original error underneath.

    The hint alone was enough while every failure came from this tool's own
    vocabulary. A remote report showed the fallback text with nothing to act
    on and no way to tell what had happened, so the exception itself — and the
    transport's note — now always reaches the user.
    """
    text = f'{type(error).__name__}: {error}'
    detail = f'\n\n技术细节：\n{_detail(error)}'
    for needle, hint in FAILURE_HINTS:
        if needle in text:
            return f'{hint}{detail}'
    return f'{FALLBACK}{detail}'
