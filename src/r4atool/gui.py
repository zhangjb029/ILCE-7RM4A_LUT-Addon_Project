"""Two-tab window: deploy T09, and the force-rollback (dat4) tab.

Tab 1 wraps the frozen T09 installer. All camera work happens in a worker
thread; the UI only reads results back on the main thread through a queue.
Deploy is gated on the diagnostic report: only a body the report shows as clean
stock gets an enabled deploy button. Rollback is a fixed-list cleanup and is
offered whenever the body is not clean stock.

Tab 2 is the same force-rollback transaction as the A9 tool's last tab, with
the versions changed for this body: write /setting/updater/dat4 to 1.10 so the
stock 1.11 update package installs again, or put 1.11 back.
"""
import queue
import threading
import tkinter as tk
from tkinter import messagebox, ttk

from . import __version__
from . import errors, firmware_reset, journal, t09_deploy, usbdev
from .t09_deploy import STATE_LABELS, STOCK, CURRENT


class App:
    def __init__(self, root: tk.Tk, auto_verify: bool = True):
        self.root = root
        self.root.title(f'ILCE-7RM4A 悬浮菜单部署工具  v{__version__}')
        self.root.geometry('1000x760')
        self.root.minsize(860, 600)
        self._scroll_canvases: list = []
        self.queue: queue.Queue = queue.Queue()
        self.busy = False
        self.assets = None
        self.assets_error = None
        self.diag = None
        self.reset_value = None
        self.reset_root = journal.sessions_root() / 'firmware'
        self._build()
        self.root.bind_all('<MouseWheel>', self._on_wheel)
        self.root.protocol('WM_DELETE_WINDOW', self.on_close)
        self.root.after(100, self._drain)
        self.log('尚未连接相机。请先点「① 校验安装包」，然后按页面步骤操作。')
        self.log(f'会话目录（诊断报告、部署日志和回退备份都写在这里）：{journal.sessions_root()}')
        if auto_verify:
            self.root.after(200, self.on_verify_assets)

    # -- plumbing ---------------------------------------------------------
    def log(self, message: str) -> None:
        self.log_box.configure(state='normal')
        self.log_box.insert('end', message + '\n')
        self.log_box.see('end')
        self.log_box.configure(state='disabled')

    def _post(self, callback, *args) -> None:
        self.queue.put((callback, args))

    def _drain(self) -> None:
        while True:
            try:
                callback, args = self.queue.get_nowait()
            except queue.Empty:
                break
            callback(*args)
        self.root.after(100, self._drain)

    def _background(self, work, done) -> None:
        def run():
            try:
                result = work()
            except BaseException as error:  # reported to the user, never swallowed
                self._post(done, None, error)
            else:
                self._post(done, result, None)
        threading.Thread(target=run, daemon=True).start()

    def _set_busy(self, busy: bool) -> None:
        self.busy = busy
        self._refresh()

    def _menu_progress(self, message: str) -> None:
        """Called from worker threads; marshals the line onto the log pane."""
        self._post(self.log, message)

    def on_close(self) -> None:
        if self.busy:
            self.log('任务仍在进行，请等待结果后关闭；不会强杀当前机身操作。')
            return
        self.root.destroy()

    # -- layout -----------------------------------------------------------
    def _build(self) -> None:
        ttk.Style().configure('TNotebook.Tab', padding=(16, 6))
        self.notebook = ttk.Notebook(self.root)
        self.notebook.pack(fill='both', expand=True, padx=10, pady=(8, 0))
        self.tab_deploy = ttk.Frame(self.notebook)
        self.tab_reset = ttk.Frame(self.notebook)
        self.notebook.add(self.tab_deploy, text='部署 T09')
        self.notebook.add(self.tab_reset, text='强制回退')

        body_deploy = self._scroll_body(self.tab_deploy)
        body_reset = self._scroll_body(self.tab_reset)
        self._build_deploy_tab(body_deploy)
        self._build_reset_tab(body_reset)

        log_frame = ttk.LabelFrame(self.root, text='日志')
        log_frame.pack(fill='x', expand=False, padx=10, pady=6)
        self.log_box = tk.Text(log_frame, height=9, wrap='word', state='disabled')
        self.log_box.pack(fill='both', expand=True, padx=10, pady=8)
        self._refresh()

    def _scroll_body(self, tab) -> ttk.Frame:
        outer = ttk.Frame(tab)
        outer.pack(fill='both', expand=True)
        canvas = tk.Canvas(outer, highlightthickness=0, borderwidth=0, height=120)
        bar = ttk.Scrollbar(outer, orient='vertical', command=canvas.yview)
        canvas.configure(yscrollcommand=bar.set)
        canvas.pack(side='left', fill='both', expand=True)
        bar.pack(side='right', fill='y')
        body = ttk.Frame(canvas)
        window = canvas.create_window((0, 0), window=body, anchor='nw')

        def fit(_event=None):
            canvas.configure(scrollregion=canvas.bbox('all'))
            canvas.itemconfigure(window, width=canvas.winfo_width())

        body.bind('<Configure>', fit)
        canvas.bind('<Configure>', fit)
        self._scroll_canvases.append(canvas)
        return body

    def _on_wheel(self, event):
        widget = event.widget
        for _ in range(16):
            if widget is None:
                return None
            if widget in self._scroll_canvases:
                widget.yview_scroll(-1 if event.delta > 0 else 1, 'units')
                return 'break'
            widget = getattr(widget, 'master', None)
        return None

    # -- tab 1: deploy T09 ------------------------------------------------
    def _build_deploy_tab(self, parent) -> None:
        warn = ttk.LabelFrame(parent, text='使用前必读')
        warn.pack(fill='x', padx=10, pady=8)
        ttk.Label(warn, justify='left', wraplength=900, text=(
            f'本页封装 A7R4A FW1.11 的 T09 六页悬浮菜单 + Addon 加载入口部署包（test09-Compat，'
            f'package_id {t09_deploy.PACKAGE_ID}，{t09_deploy.INSTALLER_REVISION}）。\n'
            '· 只支持 ILCE-7RM4A 固件 1.11。先确认相机系统信息里的型号和版本。\n'
            '· 安装前先做只读诊断。只有诊断显示「原厂干净，可部署」才允许部署；其它状态一律不覆盖安装。\n'
            '· 安装会写入 /etc/ld.so.preload、/etc/a6400-autoexec.so、/tmp/autoexec.sh、'
            '/tmp/a6400-film-boot-v15.tar，并删除 /tmp/disable_hook。升级安装时安装器会把旧文件另存为 '
            '*.pre-v3c-backup（卸载时一并清理）。\n'
            '· 首次触摸后的 LUT 初始化可能自动恢复既有历史及未完成事务，涉及外观表写入，不能当成只读测试；'
            '卸载也不会自动撤销这些变化。\n'
            '· 已知取景限制：滤镜只影响 JPEG 成片，实时取景不随滤镜变化；请用 JPEG 成片核对。\n'
            '· test09 默认不再禁用 LUT 内核模块：是否开启由你手动决定，开启前请先读《T09-恢复说明.md》。\n'
            '· 诊断未检查 /tmp/disable_hook、/mnt/disable_hook、/mnt/disable.txt；'
            '若你曾人为禁用插件，请先停止并保留现状。\n'
            '· 失败或出现崩溃、反复重启时不要重复安装；保留窗口日志与 sessions 目录，按随包《T09-恢复说明.md》处理。'
        )).pack(anchor='w', padx=10, pady=8)

        verify = ttk.LabelFrame(parent, text='① 校验安装包（离线，不连接相机）')
        verify.pack(fill='x', padx=10, pady=8)
        self.verify_var = tk.StringVar(
            value='尚未校验。点下面的按钮校验内置 T09 安装包并运行离线冒烟测试。')
        ttk.Label(verify, textvariable=self.verify_var, wraplength=900,
                  justify='left').pack(anchor='w', padx=10, pady=(8, 4))
        self.verify_btn = ttk.Button(verify, text='校验安装包', command=self.on_verify_assets)
        self.verify_btn.pack(anchor='w', padx=10, pady=(0, 10))

        diag = ttk.LabelFrame(parent, text='② 只读诊断（连接相机，不写入机身）')
        diag.pack(fill='x', padx=10, pady=8)
        ttk.Label(diag, justify='left', wraplength=900, text=(
            '相机 USB 连接模式设为「大容量存储」，USB LUN 设为「多重」，只连接这一台相机。\n'
            '安装器会临时开启服务终端，结束时尝试关闭。诊断只读，不写入机身。'
        )).pack(anchor='w', padx=10, pady=(8, 4))
        self.diag_var = tk.StringVar(value='尚未诊断。诊断结果决定下面两个按钮是否可用。')
        ttk.Label(diag, textvariable=self.diag_var, wraplength=900,
                  justify='left').pack(anchor='w', padx=10, pady=(0, 4))
        self.diag_btn = ttk.Button(diag, text='只读诊断', command=self.on_diag)
        self.diag_btn.pack(anchor='w', padx=10, pady=(0, 10))

        deploy = ttk.LabelFrame(parent, text='③ 部署 T09（会写入相机）')
        deploy.pack(fill='x', padx=10, pady=8)
        self.deploy_var = tk.StringVar(
            value='需要先校验安装包并完成只读诊断，且状态为「原厂干净，可部署」。')
        ttk.Label(deploy, textvariable=self.deploy_var, wraplength=900,
                  justify='left').pack(anchor='w', padx=10, pady=(8, 4))
        self.auto_driver_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(
            deploy, variable=self.auto_driver_var,
            text='自动安装/绑定 libusb-win32 驱动（需要管理员权限；默认关闭，自己装过驱动就不用勾）',
        ).pack(anchor='w', padx=10, pady=(0, 4))
        self.deploy_btn = ttk.Button(deploy, text='部署 T09', command=self.on_deploy)
        self.deploy_btn.pack(anchor='w', padx=10, pady=(0, 10))

        rollback = ttk.LabelFrame(parent, text='④ 卸载 / 回退')
        rollback.pack(fill='x', padx=10, pady=8)
        self.rollback_var = tk.StringVar(
            value='部署过或诊断发现旧文件时，先卸载回退。')
        ttk.Label(rollback, textvariable=self.rollback_var, wraplength=900,
                  justify='left').pack(anchor='w', padx=10, pady=(8, 4))
        ttk.Label(rollback, justify='left', wraplength=900, text=(
            '正常卸载前先在悬浮菜单第 2 页把 LUT 滤镜选回 OFF 并 Save，'
            '再拍摄 JPEG 确认成片恢复原厂基线；若已出现崩溃或触摸异常，不要反复触发，'
            '按《T09-恢复说明.md》处理。卸载不会恢复已保存的外观表。'
        )).pack(anchor='w', padx=10, pady=(0, 4))
        self.rollback_btn = ttk.Button(rollback, text='卸载 / 回退 T09', command=self.on_rollback)
        self.rollback_btn.pack(anchor='w', padx=10, pady=(0, 10))

        guide = ttk.LabelFrame(parent, text='⑤ 之后怎么做')
        guide.pack(fill='x', padx=10, pady=8)
        ttk.Label(guide, justify='left', wraplength=900, text=(
            '1. 点「校验安装包」，等日志出现「内置 T09 资源校验通过」和「离线冒烟测试通过」。\n'
            '2. 相机设为「大容量存储」、USB LUN「多重」、蓝牙开、触控开；连接 USB，点「只读诊断」。\n'
            '3. 只有诊断显示「原厂干净，可部署」时，「部署 T09」按钮才会启用。\n'
            '4. 点「部署 T09」，等待日志出现 '
            f'V3_CLITE_DEPLOY_OK package={t09_deploy.PACKAGE_ID} 且退出码 0。\n'
            '   失败时不要重复安装：保留日志和 sessions 目录，按《T09-恢复说明.md》处理。\n'
            '5. 部署成功后拔 USB，保持蓝牙开、触控开，正常关机、取电池等 10 秒，再装回开机。\n'
            '6. 开机后等系统进入取景 HUD（约 5–10 秒），在屏幕上做一次自然触摸并松开'
            '（任意非按钮区域即可）——这一步触发一次性装载。\n'
            '7. 按住 MENU + AEL 约 1–2 秒召出悬浮层；Previous/Next 翻六页，Close 或 60 秒倒计时关闭。\n'
            '   第 1 页：快门声 + Load Addon 入口（默认不加载，点击后才在后台校验并加载 Addon）；'
            '第 2 页：LUT Filter（选择 / Save / Cancel）；\n'
            '   第 3 页：已保存参数（只读）；第 4 页 Tone 调参；第 5 页 Curve 调参；'
            '第 6 页 Addon Debug（只读）。\n'
            '8. 已知取景限制：滤镜只影响 JPEG 成片，实时取景不随滤镜变化；请用 JPEG 成片核对。\n'
            '9. 已知现场问题（用户报告，根因未定案）：Load Addon、Addon Tab7、LUT 内核模块有崩溃或重启报告，'
            '首次点击前请先读《T09-README.md》的已知边界；出现崩溃立即停止，不要反复重试。\n'
            '10. 想恢复原厂：先按「④ 卸载 / 回退」卸载，再关机取电池 10 秒重启；'
            '需要整机恢复原厂固件时，用「强制回退」页把机身版本写成 1.10，再跑原厂 1.11 更新包。'
        )).pack(anchor='w', padx=10, pady=8)

    def _refresh(self) -> None:
        def normal(ok):
            return 'normal' if ok else 'disabled'

        idle = not self.busy
        assets_ok = self.assets is not None
        state = self.diag.get('state') if isinstance(self.diag, dict) else None
        self.verify_btn.configure(state=normal(idle))
        self.diag_btn.configure(state=normal(idle and assets_ok))
        self.deploy_btn.configure(
            state=normal(idle and assets_ok and t09_deploy.can_deploy(state)))
        self.rollback_btn.configure(
            state=normal(idle and assets_ok and t09_deploy.can_rollback(state)))
        self._refresh_reset()

    def on_verify_assets(self) -> None:
        if self.busy:
            return
        self._set_busy(True)
        self.assets = None
        self.assets_error = None
        self.verify_var.set('正在校验内置 T09 安装包…')

        def work():
            self._post(self.log, '正在校验内置 T09 安装包（离线）…')
            summary = t09_deploy.verify_assets()
            self._post(self.log, (
                f'内置 T09 资源校验通过：{summary["files"]} 个文件，{summary["bytes"]} 字节，'
                f'安装器 sha256 {summary["installer_sha256"][:12]}…'))
            self._post(self.log, '正在运行安装器离线冒烟测试（不连接相机）…')
            result = t09_deploy.run_smoke()
            if not result.ok:
                raise t09_deploy.failure_error(result)
            return summary, result

        self._background(work, self._verify_done)

    def _verify_done(self, result, error) -> None:
        self._set_busy(False)
        if error is not None:
            self.assets = None
            self.assets_error = error
            first = str(error).splitlines()[0] if str(error) else type(error).__name__
            self.verify_var.set(f'校验失败：{first}')
            self.log(errors.user_message(error))
            return
        summary, smoke = result
        self.assets = summary
        self.assets_error = None
        self.verify_var.set(
            f'校验通过：{summary["files"]} 个文件，安装器 sha256 '
            f'{summary["installer_sha256"][:12]}…，离线冒烟测试通过（退出码 {smoke.exit_code}）。')
        self.log('离线冒烟测试通过（WIN_ONECLICK_SMOKE_OK）。')
        self._refresh()

    def on_diag(self) -> None:
        if self.busy or self.assets is None:
            return
        self._set_busy(True)
        self.diag = None
        self.diag_var.set('正在连接相机做只读诊断（不会写入机身）…')
        auto = bool(self.auto_driver_var.get())

        def work():
            self._post(self.log, '正在连接相机做只读诊断（不会写入机身）…')
            result = t09_deploy.run_installer(
                'diag', progress=self._menu_progress, auto_driver=auto)
            if not result.ok:
                raise t09_deploy.failure_error(result)
            return result

        self._background(work, self._diag_done)

    def _diag_done(self, result, error) -> None:
        self._set_busy(False)
        if error is not None:
            self.diag = None
            self.diag_var.set('诊断失败：没有拿到可用结果。请查看日志，修正后重试。')
            self.log(errors.user_message(error))
            return
        self.diag = result.diag
        text = t09_deploy.summary_text(result.diag) if result.diag else '诊断报告无法解析'
        if result.report_path is not None:
            text += f'\n诊断报告：{result.report_path}'
        self.diag_var.set(text)
        self.log(f'只读诊断完成：{result.diag["label"] if result.diag else "未知"}')
        self.log(text)
        if result.session_dir is not None:
            self.log(f'会话目录：{result.session_dir}')
        self._refresh()

    def on_deploy(self) -> None:
        if self.busy or self.assets is None:
            return
        state = self.diag.get('state') if isinstance(self.diag, dict) else None
        if not t09_deploy.can_deploy(state):
            return
        if not messagebox.askyesno(
                '部署 T09',
                '会把 T09 六页悬浮菜单 + Addon 加载入口部署到相机（写入 /etc/ld.so.preload、'
                '/etc/a6400-autoexec.so、/tmp/autoexec.sh、/tmp/a6400-film-boot-v15.tar）。\n\n'
                '· 只支持 ILCE-7RM4A 固件 1.11，诊断必须为「原厂干净，可部署」\n'
                '· 首次触摸后的 LUT 初始化可能写入外观表\n'
                '· 部署后需要关机、取电池 10 秒、重启，再在屏幕上做一次自然触摸并松开\n'
                '· 已知现场问题（用户报告，根因未定案）：Load Addon、Addon Tab7、LUT 内核模块有崩溃或重启报告\n'
                '· 失败时不要重复安装；保留日志和 sessions 目录\n\n确定继续吗？',
                default='no'):
            return
        self._set_busy(True)
        self.deploy_var.set('正在部署 T09…')
        auto = bool(self.auto_driver_var.get())

        def work():
            self._post(self.log, '开始部署 T09（会写入相机）…')
            result = t09_deploy.run_installer(
                'deploy', progress=self._menu_progress, auto_driver=auto)
            if not result.ok:
                raise t09_deploy.failure_error(result)
            return result

        self._background(work, self._deploy_done)

    def _deploy_done(self, result, error) -> None:
        self._set_busy(False)
        if error is not None:
            self.deploy_var.set('部署失败：请查看日志。不要重复安装，先保留日志和 sessions 目录。')
            self.log(errors.user_message(error))
            return
        self.log(
            f'部署成功：V3_CLITE_DEPLOY_OK package={t09_deploy.PACKAGE_ID}'
            f'（退出码 {result.exit_code}）')
        if result.session_dir is not None:
            self.log(f'会话目录：{result.session_dir}')
        self.diag = {
            'state': CURRENT,
            'label': STATE_LABELS[CURRENT],
            'reasons': ['部署命令已返回成功；建议重新做一次只读诊断核对文件与哈希'],
        }
        self.deploy_var.set(
            '部署完成。请关机、取电池 10 秒、重启，然后在屏幕上做一次自然触摸并松开，'
            '再按住 MENU + AEL 召出六页悬浮层（第 1 页可点 Load Addon 加载 Addon，默认不加载）。')
        self.log(
            '请拔掉 USB，保持蓝牙开、触控开，正常关机、取电池等 10 秒再装回开机；'
            '开机后等约 5–10 秒，在屏幕上做一次自然触摸并松开，然后按住 MENU + AEL 约 1–2 秒召出悬浮层。')
        self._refresh()

    def on_rollback(self) -> None:
        if self.busy or self.assets is None:
            return
        state = self.diag.get('state') if isinstance(self.diag, dict) else None
        if not t09_deploy.can_rollback(state):
            return
        if not messagebox.askyesno(
                '卸载 / 回退 T09',
                '会删除 T09 的启动文件和 hook，并清理 /etc/ld.so.preload 中的本插件行'
                '（包括安装器留下的 .pre-v3c-backup 备份）。\n\n'
                '· 若相机还能正常操作：先到悬浮菜单第 2 页把 LUT 滤镜选回 OFF 并 Save，'
                '再拍摄 JPEG 确认成片恢复基线\n'
                '· 卸载不会恢复已写入的外观表；不会还原任意安装前快照\n'
                '· 若已出现崩溃或触摸异常，不要反复触发故障，按《T09-恢复说明.md》处理\n\n'
                '确定继续吗？',
                default='no'):
            return
        self._set_busy(True)
        self.rollback_var.set('正在卸载 / 回退 T09…')
        auto = bool(self.auto_driver_var.get())

        def work():
            self._post(self.log, '开始卸载 / 回退 T09…')
            result = t09_deploy.run_installer(
                'rollback', progress=self._menu_progress, auto_driver=auto)
            if not result.ok:
                raise t09_deploy.failure_error(result)
            return result

        self._background(work, self._rollback_done)

    def _rollback_done(self, result, error) -> None:
        self._set_busy(False)
        if error is not None:
            self.rollback_var.set('卸载失败：请查看日志，保留日志和 sessions 目录。')
            self.log(errors.user_message(error))
            return
        self.log(f'卸载成功：V3_CLITE_ROLLBACK_OK（退出码 {result.exit_code}）')
        if result.session_dir is not None:
            self.log(f'会话目录：{result.session_dir}')
        self.diag = None
        self.diag_var.set(
            '已卸载。请关机、取电池 10 秒、重启，确认原生功能与 JPEG 色彩基线；'
            '需要时重新点「只读诊断」核对状态。')
        self.rollback_var.set('卸载完成。请关机、取电池 10 秒、重启并验证原厂功能。')
        self.log(
            '已卸载。请关机、拔 USB、取下电池约 10 秒再开机，确认原生功能正常；'
            '想重新部署时，先重新做一次只读诊断。')
        self._refresh()

    # -- tab 2: force rollback (dat4) -------------------------------------
    def _build_reset_tab(self, parent) -> None:
        self.reset_root = journal.sessions_root() / 'firmware'
        self.reset_value = None

        warn = ttk.LabelFrame(parent, text='使用前必读')
        warn.pack(fill='x', padx=10, pady=8)
        ttk.Label(warn, justify='left', wraplength=900, text=(
            '这一步不改固件内容，只改相机自己报告的版本号（/setting/updater/dat4，2 个字节）。\n'
            '· 官方更新器只肯刷"包版本高于机身自报版本"的相机。把机身写成 1.10，原厂 1.11 更新包就又能装了。\n'
            '· 支持机身自报 1.11 / 1.12 / 1.13：都先写成 1.10，再刷原厂 1.11 更新包；'
            '1.12 / 1.13 刷完即降级到 1.11。\n'
            '· 更新包会把固件分区换回原厂——T09 悬浮菜单、Addon 与其它分区改动就此消失。\n'
            '· A9 上已实机验证：更新跑完后更新器自己会把版本号写回包版本（6.00），不需要手动改回来。\n'
            '· A7R4A 上还有两点尚未实机验证：服务模式 FileControl 能否读写 dat4；'
            '原厂 1.11 更新后是否自动写回 1.11。\n'
            '· 跑官方更新程序之前，要在设备管理器里把相机的驱动从 libusb-win32 换回 Windows 的'
            '「USB 大容量存储设备」。\n'
            '· 更新期间请接电源或保证电量充足，中途绝不能拔线。'
        )).pack(anchor='w', padx=10, pady=8)

        read = ttk.LabelFrame(parent, text='① 读取当前版本')
        read.pack(fill='x', padx=10, pady=8)
        self.reset_status_var = tk.StringVar(value='尚未读取。先读一次，确认相机现在报告什么版本。')
        ttk.Label(read, textvariable=self.reset_status_var, wraplength=900,
                  justify='left').pack(anchor='w', padx=10, pady=(8, 4))
        self.reset_status_btn = ttk.Button(read, text='读取版本', command=self.on_reset_status)
        self.reset_status_btn.pack(anchor='w', padx=10, pady=(0, 10))

        open_gate = ttk.LabelFrame(parent, text='② 打开更新门（把机身改成 1.10）')
        open_gate.pack(fill='x', padx=10, pady=8)
        ttk.Label(open_gate, justify='left', wraplength=900, text=(
            '写入后必须完整断电重启，再去相机菜单 → 设置 → 版本 里确认显示的已经是 1.10。\n'
            '跑官方更新程序之前，还要在设备管理器里把相机的驱动从 libusb-win32 换回 Windows 的'
            '「USB 大容量存储设备」——官方更新程序认不出 libusb 那一套。'
        )).pack(anchor='w', padx=10, pady=(8, 4))
        self.reset_open_btn = ttk.Button(open_gate, text='写入 1.10', command=self.on_reset_open)
        self.reset_open_btn.pack(anchor='w', padx=10, pady=(0, 10))

        close_gate = ttk.LabelFrame(parent, text='③ 关闭更新门（把机身改回 1.11）')
        close_gate.pack(fill='x', padx=10, pady=8)
        ttk.Label(close_gate, justify='left', wraplength=900, text=(
            '只在两种情况下用：改了 1.10 又不打算更新了，或者更新一直失败想先恢复原样。\n'
            '更新成功的话，更新器应会把版本写回 1.11（A9 上已验证，A7R4A 尚未实机验证），不需要这一步。'
        )).pack(anchor='w', padx=10, pady=(8, 4))
        self.reset_close_btn = ttk.Button(close_gate, text='写回 1.11', command=self.on_reset_close)
        self.reset_close_btn.pack(anchor='w', padx=10, pady=(0, 10))

        guide = ttk.LabelFrame(parent, text='④ 之后怎么做')
        guide.pack(fill='x', padx=10, pady=8)
        ttk.Label(guide, justify='left', wraplength=900, text=(
            '1. 点「写入 1.10」，等日志出现「事务结果：WRITE_VERIFIED」。\n'
            '2. 正常关机，拔掉 USB，取下电池等约 10 秒，再装回开机。\n'
            '3. 相机菜单 → 设置 → 版本：确认显示的是 1.10。\n'
            '   如果仍然显示原来的版本（1.11/1.12/1.13），说明没写进去——回来点「读取版本」看 dat4 的实际值，不要直接去更新。\n'
            '4. 把相机的驱动换回 Windows 自带的「USB 大容量存储设备」（官方更新程序认不出 libusb）：\n'
            '   设备管理器 → 展开「libusb-win32 devices」→ 右键 ILCE-7RM4A → 更新驱动程序\n'
            '   → 浏览我的电脑以查找驱动程序 → 让我从计算机上的可用驱动程序列表中选取\n'
            '   → 勾选「显示兼容硬件」→ 在列表里选中「USB 大容量存储设备」→ 下一步，等它装完。\n'
            '   资源管理器里重新出现存储卡，就说明换回来了。\n'
            '5. 用 USB 线把相机连到电脑（连接模式选「大容量存储」），运行原厂 1.11 更新程序，按提示走完。\n'
            '   （官方 1.11 更新包不在本工具内，请使用你自备的原厂更新程序。）\n'
            '6. 更新结束后相机自报版本应回到 1.11（原本 1.12/1.13 即降级到 1.11），T09 等分区改动随之消失。\n\n'
            '关于设置：更新脚本可能覆盖 /setting 下的配置；如果更新后发现某项目仍非原厂，'
            '请按原厂更新流程重新核对。'
        )).pack(anchor='w', padx=10, pady=8)

        self._update_reset_text()
        self._refresh_reset()

    def _refresh_reset(self) -> None:
        def normal(ok):
            return 'normal' if ok else 'disabled'

        busy = self.busy
        value = self.reset_value
        self.reset_status_btn.configure(state=normal(not busy))
        self.reset_open_btn.configure(
            state=normal(not busy and firmware_reset.can_open_gate(value)))
        self.reset_close_btn.configure(
            state=normal(not busy and firmware_reset.can_close_gate(value)))

    def _reset_connect(self, work):
        """Relaxed identity: this tab must reach a body it has just set to 1.10."""
        handle = usbdev.connect(
            usbdev.load_current_receipt(identity_check=firmware_reset.check_identity),
            progress=self._menu_progress,
            guard_factory=lambda transport: firmware_reset.Dat4Guard(transport, allow_write=True),
            identity_check=firmware_reset.check_identity)
        try:
            firmware_reset.check_identity(handle.identity)
            return work(handle)
        finally:
            handle.close()

    def on_reset_status(self) -> None:
        if self.busy:
            return
        self._set_busy(True)

        def work():
            return self._reset_connect(
                lambda handle: firmware_reset.status(handle.camera, handle.identity,
                                                    self.reset_root, progress=self._menu_progress))

        self._background(work, self._reset_done)

    def on_reset_open(self) -> None:
        if self.busy or not firmware_reset.can_open_gate(self.reset_value):
            return
        current = firmware_reset.describe(self.reset_value)
        downgrade = ''
        if self.reset_value in (firmware_reset.V112, firmware_reset.V113):
            downgrade = f'· 当前机身自报 {current}，刷完原厂 1.11 更新包即降级到 1.11\n'
        if not messagebox.askyesno(
                '把机身版本改成 1.10',
                f'会把相机自报的固件版本由 {current} 改成 1.10。\n\n'
                '· 固件内容不变，只改版本号\n'
                '· 改完相机菜单里的版本会显示 1.10\n'
                '· 之后必须用原厂 1.11 更新包刷一次，否则版本号会一直停在 1.10\n'
                f'{downgrade}'
                '· 刷完版本号应由更新器自动写回 1.11（A9 已验证，A7R4A 尚未实机验证）\n\n确定继续吗？',
                default='no'):
            return
        self._set_busy(True)

        def work():
            return self._reset_connect(
                lambda handle: firmware_reset.open_gate(handle.camera, handle.guard,
                                                        handle.identity, self.reset_root,
                                                        progress=self._menu_progress))

        self._background(work, self._reset_done)

    def on_reset_close(self) -> None:
        if self.busy or not firmware_reset.can_close_gate(self.reset_value):
            return
        if not messagebox.askyesno(
                '把机身版本改回 1.11',
                '会把相机自报的固件版本由 1.10 改回 1.11。\n\n'
                '如果你其实打算更新，请直接去跑原厂 1.11 更新包，不需要这一步。\n\n确定继续吗？',
                default='no'):
            return
        self._set_busy(True)

        def work():
            return self._reset_connect(
                lambda handle: firmware_reset.close_gate(handle.camera, handle.guard,
                                                         handle.identity, self.reset_root,
                                                         progress=self._menu_progress))

        self._background(work, self._reset_done)

    def _reset_done(self, result, error) -> None:
        self._set_busy(False)
        if error is not None:
            self.log(errors.user_message(error))
        elif isinstance(result, journal.Session):
            self.log(f'事务结果：{result.state}')
            self.log(f'日志：{result.directory}')
            if result.action == 'firmware_status':
                self.reset_value = bytes.fromhex(result.payload['dat4'])
            elif result.state in ('WRITE_VERIFIED', 'ALREADY_AT_TARGET_NO_WRITE'):
                self.reset_value = bytes.fromhex(result.payload['target'])
            if result.action == 'firmware_open_gate' and self.reset_value == firmware_reset.V110:
                self.log('已改成 1.10。请关机、拔 USB、取下电池约 10 秒再开机，'
                         '然后到相机菜单 → 设置 → 版本 确认显示 1.10。')
                self.log('跑官方更新程序之前，记得先把相机的驱动换回去：设备管理器 → '
                         'libusb-win32 devices → 右键 ILCE-7RM4A → 更新驱动程序 → 浏览我的电脑 → '
                         '从列表中选取 → 显示兼容硬件 → USB 大容量存储设备 → 下一步。')
            elif result.action == 'firmware_close_gate' and self.reset_value == firmware_reset.V111:
                self.log('已改回 1.11。请关机、拔 USB、取下电池约 10 秒再开机，'
                         '然后在相机菜单 → 设置 → 版本 确认显示 1.11。')
        self._update_reset_text()
        self._refresh_reset()

    def _update_reset_text(self) -> None:
        value = self.reset_value
        if value is None:
            self.reset_status_var.set('尚未读取。先读一次，确认相机现在报告什么版本。')
        elif value == firmware_reset.V111:
            self.reset_status_var.set(
                '当前机身自报版本 1.11（dat4 = 11 01）：这是原厂状态。'
                '要整机回退，可以把它改成 1.10，再用原厂 1.11 更新包刷一次。')
        elif value in (firmware_reset.V112, firmware_reset.V113):
            version = firmware_reset.describe(value)
            self.reset_status_var.set(
                f'当前机身自报版本 {version}（dat4 = {value.hex(" ")}）：'
                '可以把它改成 1.10，再用原厂 1.11 更新包降级到 1.11。')
        elif value == firmware_reset.V110:
            self.reset_status_var.set(
                '当前机身自报版本 1.10（dat4 = 10 01）：更新门已打开。'
                '请去跑原厂 1.11 更新包；更新成功后版本应自动回到 1.11。')
        else:
            self.reset_status_var.set(
                f'当前 dat4 = {value.hex()}（版本 {firmware_reset.describe(value)}）：'
                '不是 1.10–1.13 中支持的状态，这个工具不处理这种状态，不会做任何写入。')


def main() -> int:
    root = tk.Tk()
    App(root)
    root.mainloop()
    return 0
