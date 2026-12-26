import tempfile
import tkinter as tk
import unittest
from pathlib import Path
from unittest import mock

from r4atool import errors, firmware_reset, gui, journal
from r4atool.t09_deploy import (
    CURRENT, CONFLICT, OTHER, PARTIAL, STOCK, STATE_LABELS, UNKNOWN, InstallerResult,
)


def _tk_available() -> bool:
    try:
        root = tk.Tk()
        root.withdraw()
        root.destroy()
        return True
    except Exception:
        return False


TK_OK = _tk_available()


def _widget_texts(widget) -> str:
    texts = []
    stack = [widget]
    while stack:
        current = stack.pop()
        try:
            texts.append(str(current.cget('text')))
        except Exception:
            pass
        try:
            stack.extend(current.winfo_children())
        except Exception:
            pass
    return '\n'.join(texts)


def _log_text(app) -> str:
    return app.log_box.get('1.0', 'end')


def _session(action: str, state: str, payload: dict, directory: Path) -> journal.Session:
    return journal.Session(directory, {
        'schema': journal.SCHEMA,
        'action': action,
        'state': state,
        'payload': payload,
        'created': '2026-12-23T12:00:00+00:00',
    })


@unittest.skipUnless(TK_OK, 'no display for tkinter')
class TestGui(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        patcher = mock.patch.object(journal, 'sessions_root', return_value=Path(self._tmp.name))
        patcher.start()
        self.addCleanup(patcher.stop)
        self.root = tk.Tk()
        self.root.withdraw()
        self.app = gui.App(self.root, auto_verify=False)

    def tearDown(self):
        self.root.destroy()
        self._tmp.cleanup()

    def _assets(self):
        self.app.assets = {
            'files': 7,
            'bytes': 100,
            'installer_sha256': '0' * 64,
            'package_id': 'e6a3fd83037ad321',
        }
        self.app._refresh()

    def _diag(self, state):
        self.app.diag = {'state': state, 'label': STATE_LABELS[state], 'reasons': ['test']}
        self.app._refresh()

    # -- structure --------------------------------------------------------
    def test_two_tabs_in_order(self):
        self.assertEqual(len(self.app.notebook.tabs()), 2)
        self.assertEqual(self.app.notebook.tab(0, 'text'), '部署 T09')
        self.assertEqual(self.app.notebook.tab(1, 'text'), '强制回退')

    def test_window_title_carries_the_version(self):
        self.assertIn('ILCE-7RM4A', self.root.title())
        self.assertIn('1.1.0', self.root.title())

    def test_both_tabs_scroll(self):
        self.assertEqual(len(self.app._scroll_canvases), 2)

    def test_startup_log_points_at_sessions_and_first_step(self):
        text = _log_text(self.app)
        self.assertIn('校验安装包', text)
        self.assertIn('会话目录', text)
        self.assertIn(str(Path(self._tmp.name)), text)

    def test_deploy_tab_texts(self):
        joined = _widget_texts(self.app.tab_deploy)
        for needle in ('原厂干净，可部署', 'MENU + AEL', 'T09-恢复说明.md',
                       'T09-README.md', 'Load Addon', 'Addon Debug',
                       'V3_CLITE_DEPLOY_OK package=e6a3fd83037ad321',
                       '大容量存储', 'libusb-win32', '/etc/ld.so.preload',
                       '/tmp/disable_hook', '取电池'):
            self.assertIn(needle, joined, needle)

    def test_reset_tab_texts(self):
        joined = _widget_texts(self.app.tab_reset)
        for needle in ('设置 → 版本', 'libusb', 'USB 大容量存储设备', 'ILCE-7RM4A',
                       '1.10', '1.11', '1.12', '1.13', '尚未实机验证',
                       '/setting/updater/dat4', 'libusb-win32 devices', '显示兼容硬件'):
            self.assertIn(needle, joined, needle)

    # -- tab 1 button gating ----------------------------------------------
    def test_initial_buttons(self):
        self.assertEqual(str(self.app.verify_btn['state']), 'normal')
        self.assertEqual(str(self.app.diag_btn['state']), 'disabled')
        self.assertEqual(str(self.app.deploy_btn['state']), 'disabled')
        self.assertEqual(str(self.app.rollback_btn['state']), 'disabled')

    def test_assets_unlock_diag_only(self):
        self._assets()
        self.assertEqual(str(self.app.diag_btn['state']), 'normal')
        self.assertEqual(str(self.app.deploy_btn['state']), 'disabled')
        self.assertEqual(str(self.app.rollback_btn['state']), 'disabled')

    def test_stock_enables_deploy_only(self):
        self._assets()
        self._diag(STOCK)
        self.assertEqual(str(self.app.deploy_btn['state']), 'normal')
        self.assertEqual(str(self.app.rollback_btn['state']), 'disabled')

    def test_installed_or_unknown_states_enable_rollback_only(self):
        self._assets()
        for state in (CURRENT, OTHER, PARTIAL, CONFLICT, UNKNOWN):
            self._diag(state)
            self.assertEqual(str(self.app.deploy_btn['state']), 'disabled', state)
            self.assertEqual(str(self.app.rollback_btn['state']), 'normal', state)

    def test_busy_disables_every_button(self):
        self._assets()
        self._diag(STOCK)
        self.app._set_busy(True)
        for button in (self.app.verify_btn, self.app.diag_btn,
                       self.app.deploy_btn, self.app.rollback_btn,
                       self.app.reset_status_btn):
            self.assertEqual(str(button['state']), 'disabled')
        self.app._set_busy(False)
        self.assertEqual(str(self.app.deploy_btn['state']), 'normal')

    # -- tab 1 callbacks --------------------------------------------------
    def test_verify_done_success_sets_assets(self):
        smoke = InstallerResult(action='smoke', exit_code=0, output='', markers={'smoke': True}, ok=True)
        self.app._verify_done((self.app.assets or {
            'files': 7, 'bytes': 100, 'installer_sha256': 'f' * 64}, smoke), None)
        self.assertIsNotNone(self.app.assets)
        self.assertIn('校验通过', self.app.verify_var.get())
        self.assertEqual(str(self.app.diag_btn['state']), 'normal')
        self.assertIn('WIN_ONECLICK_SMOKE_OK', _log_text(self.app))

    def test_verify_done_failure_clears_assets_and_shows_hint(self):
        self.app._verify_done(None, ValueError('内置 T09 资源校验失败：a6400_win_deploy.exe'))
        self.assertIsNone(self.app.assets)
        self.assertIn('校验失败', self.app.verify_var.get())
        self.assertIn('重新下载', _log_text(self.app))
        self.assertEqual(str(self.app.diag_btn['state']), 'disabled')

    def test_diag_done_success_shows_state_and_report_path(self):
        report = Path(self._tmp.name) / 'diag.txt'
        result = InstallerResult(
            action='diag', exit_code=0, output='', markers={'diag': True}, ok=True,
            session_dir=Path(self._tmp.name) / 's', report_path=report,
            diag={'state': STOCK, 'label': STATE_LABELS[STOCK], 'reasons': ['ok'], 'notes': []})
        self._assets()
        self.app._diag_done(result, None)
        self.assertIn(STATE_LABELS[STOCK], self.app.diag_var.get())
        self.assertIn(str(report), self.app.diag_var.get())
        self.assertEqual(str(self.app.deploy_btn['state']), 'normal')
        self.assertIn('只读诊断完成', _log_text(self.app))

    def test_diag_done_failure_clears_state(self):
        self._assets()
        self.app._diag_done(None, RuntimeError('boom'))
        self.assertIsNone(self.app.diag)
        self.assertIn('诊断失败', self.app.diag_var.get())
        self.assertEqual(str(self.app.deploy_btn['state']), 'disabled')
        self.assertEqual(str(self.app.rollback_btn['state']), 'disabled')

    def test_deploy_requires_stock_and_confirmation(self):
        self._assets()
        self._diag(CURRENT)
        with mock.patch.object(gui.messagebox, 'askyesno') as ask, \
                mock.patch.object(self.app, '_background') as bg:
            self.app.on_deploy()
            ask.assert_not_called()
            bg.assert_not_called()
        self._diag(STOCK)
        with mock.patch.object(gui.messagebox, 'askyesno', return_value=False) as ask, \
                mock.patch.object(self.app, '_background') as bg:
            self.app.on_deploy()
            ask.assert_called_once()
            bg.assert_not_called()
        self.assertFalse(self.app.busy)

    def test_deploy_confirmed_goes_busy_and_starts_worker(self):
        self._assets()
        self._diag(STOCK)
        with mock.patch.object(gui.messagebox, 'askyesno', return_value=True) as ask, \
                mock.patch.object(self.app, '_background') as bg:
            self.app.on_deploy()
            ask.assert_called_once()
            bg.assert_called_once()
        self.assertTrue(self.app.busy)
        self.assertIn('正在部署', self.app.deploy_var.get())
        self.assertEqual(str(self.app.deploy_btn['state']), 'disabled')
        self.assertIn('确定继续', ask.call_args.args[1])

    def test_deploy_done_success_marks_current(self):
        result = InstallerResult(action='deploy', exit_code=0, output='', markers={}, ok=True,
                                 session_dir=Path(self._tmp.name) / 'deploy')
        self._assets()
        self._diag(STOCK)
        self.app._deploy_done(result, None)
        self.assertEqual(self.app.diag['state'], CURRENT)
        self.assertIn('MENU + AEL', self.app.deploy_var.get())
        self.assertIn('V3_CLITE_DEPLOY_OK package=e6a3fd83037ad321', _log_text(self.app))
        self.assertEqual(str(self.app.deploy_btn['state']), 'disabled')
        self.assertEqual(str(self.app.rollback_btn['state']), 'normal')

    def test_deploy_done_failure_keeps_no_success_log(self):
        error = RuntimeError('AK patch rejected')
        self._assets()
        self._diag(STOCK)
        self.app._deploy_done(None, error)
        self.assertIn('部署失败', self.app.deploy_var.get())
        self.assertIn('不要重复安装', self.app.deploy_var.get())
        self.assertNotIn('V3_CLITE_DEPLOY_OK', _log_text(self.app))
        self.assertFalse(self.app.busy)

    def test_rollback_requires_non_stock_and_confirmation(self):
        self._assets()
        self._diag(STOCK)
        with mock.patch.object(gui.messagebox, 'askyesno') as ask, \
                mock.patch.object(self.app, '_background') as bg:
            self.app.on_rollback()
            ask.assert_not_called()
            bg.assert_not_called()
        self._diag(CURRENT)
        with mock.patch.object(gui.messagebox, 'askyesno', return_value=True) as ask, \
                mock.patch.object(self.app, '_background') as bg:
            self.app.on_rollback()
            ask.assert_called_once()
            bg.assert_called_once()
        self.assertTrue(self.app.busy)
        self.assertIn('正在卸载', self.app.rollback_var.get())
        self.app._set_busy(False)

    def test_rollback_done_success_clears_diag(self):
        result = InstallerResult(action='rollback', exit_code=0, output='', markers={}, ok=True)
        self._assets()
        self._diag(CURRENT)
        self.app._rollback_done(result, None)
        self.assertIsNone(self.app.diag)
        self.assertIn('V3_CLITE_ROLLBACK_OK', _log_text(self.app))
        self.assertIn('取电池', self.app.diag_var.get())
        self.assertEqual(str(self.app.deploy_btn['state']), 'disabled')
        self.assertEqual(str(self.app.rollback_btn['state']), 'disabled')

    def test_rollback_done_failure(self):
        self._assets()
        self._diag(CURRENT)
        self.app._rollback_done(None, RuntimeError('boom'))
        self.assertIn('卸载失败', self.app.rollback_var.get())

    def test_auto_driver_checkbox_defaults_off(self):
        self.assertFalse(self.app.auto_driver_var.get())

    # -- tab 2 reset ------------------------------------------------------
    def test_reset_buttons_follow_the_reported_version(self):
        self.app.reset_value = None
        self.app._refresh_reset()
        self.assertEqual(str(self.app.reset_status_btn['state']), 'normal')
        self.assertEqual(str(self.app.reset_open_btn['state']), 'disabled')
        self.assertEqual(str(self.app.reset_close_btn['state']), 'disabled')

        for version in (firmware_reset.V111, firmware_reset.V112, firmware_reset.V113):
            self.app.reset_value = version
            self.app._refresh_reset()
            self.assertEqual(str(self.app.reset_open_btn['state']), 'normal', version)
            self.assertEqual(str(self.app.reset_close_btn['state']), 'disabled', version)

        self.app.reset_value = firmware_reset.V110
        self.app._refresh_reset()
        self.assertEqual(str(self.app.reset_open_btn['state']), 'disabled')
        self.assertEqual(str(self.app.reset_close_btn['state']), 'normal')

    def test_reset_done_status_v111(self):
        session = _session('firmware_status', 'READ_ONLY_COMPLETE',
                           {'dat4': firmware_reset.V111.hex()}, Path(self._tmp.name) / 'j1')
        self.app._reset_done(session, None)
        self.assertEqual(self.app.reset_value, firmware_reset.V111)
        self.assertIn('1.11', self.app.reset_status_var.get())
        self.assertIn('事务结果：READ_ONLY_COMPLETE', _log_text(self.app))
        self.assertEqual(str(self.app.reset_open_btn['state']), 'normal')

    def test_reset_done_open_gate_guides_the_user(self):
        session = _session('firmware_open_gate', 'WRITE_VERIFIED',
                           {'target': firmware_reset.V110.hex()}, Path(self._tmp.name) / 'j2')
        self.app._reset_done(session, None)
        self.assertEqual(self.app.reset_value, firmware_reset.V110)
        log = _log_text(self.app)
        self.assertIn('事务结果：WRITE_VERIFIED', log)
        self.assertIn('设置 → 版本', log)
        self.assertIn('USB 大容量存储设备', log)
        self.assertEqual(str(self.app.reset_open_btn['state']), 'disabled')
        self.assertEqual(str(self.app.reset_close_btn['state']), 'normal')

    def test_reset_done_close_gate_guides_the_user(self):
        session = _session('firmware_close_gate', 'WRITE_VERIFIED',
                           {'target': firmware_reset.V111.hex()}, Path(self._tmp.name) / 'j3')
        self.app._reset_done(session, None)
        self.assertEqual(self.app.reset_value, firmware_reset.V111)
        self.assertIn('确认显示 1.11', _log_text(self.app))
        self.assertEqual(str(self.app.reset_open_btn['state']), 'normal')
        self.assertEqual(str(self.app.reset_close_btn['state']), 'disabled')

    def test_reset_done_status_v112_and_v113_open_the_gate_buttons(self):
        for version, label in ((firmware_reset.V112, '1.12'),
                               (firmware_reset.V113, '1.13')):
            session = _session('firmware_status', 'READ_ONLY_COMPLETE',
                               {'dat4': version.hex()}, Path(self._tmp.name) / f'j-{label}')
            self.app._reset_done(session, None)
            self.assertEqual(self.app.reset_value, version)
            self.assertIn(label, self.app.reset_status_var.get())
            self.assertIn('降级', self.app.reset_status_var.get())
            self.assertEqual(str(self.app.reset_open_btn['state']), 'normal', label)
            self.assertEqual(str(self.app.reset_close_btn['state']), 'disabled', label)

    def test_reset_done_unknown_value_is_left_alone(self):
        session = _session('firmware_status', 'READ_ONLY_COMPLETE',
                           {'dat4': b'\x00\x07'.hex()}, Path(self._tmp.name) / 'j4')
        self.app._reset_done(session, None)
        self.assertEqual(self.app.reset_value, b'\x00\x07')
        self.assertIn('不会做任何写入', self.app.reset_status_var.get())
        self.assertEqual(str(self.app.reset_open_btn['state']), 'disabled')
        self.assertEqual(str(self.app.reset_close_btn['state']), 'disabled')

    def test_reset_done_error_logs_a_hint(self):
        self.app._reset_done(None, RuntimeError('Service device not found'))
        log = _log_text(self.app)
        self.assertIn('服务模式', log)
        self.assertIn('libusb-win32', log)
        self.assertFalse(self.app.busy)

    def test_reset_open_blocked_unless_body_is_at_111(self):
        self.app.reset_value = firmware_reset.V110
        with mock.patch.object(gui.messagebox, 'askyesno') as ask:
            self.app.on_reset_open()
            ask.assert_not_called()
        self.app.reset_value = firmware_reset.V111
        with mock.patch.object(gui.messagebox, 'askyesno', return_value=False) as ask:
            self.app.on_reset_open()
            ask.assert_called_once()
            self.assertIn('1.10', ask.call_args.args[1])
            self.assertIn('由 1.11 改成 1.10', ask.call_args.args[1])
        for version, label in ((firmware_reset.V112, '1.12'),
                               (firmware_reset.V113, '1.13')):
            self.app.reset_value = version
            with mock.patch.object(gui.messagebox, 'askyesno', return_value=False) as ask:
                self.app.on_reset_open()
                ask.assert_called_once()
                message = ask.call_args.args[1]
                self.assertIn(f'由 {label} 改成 1.10', message)
                self.assertIn('降级到 1.11', message)
        self.assertFalse(self.app.busy)

    def test_reset_close_blocked_unless_body_is_at_110(self):
        self.app.reset_value = firmware_reset.V111
        with mock.patch.object(gui.messagebox, 'askyesno') as ask:
            self.app.on_reset_close()
            ask.assert_not_called()
        self.app.reset_value = firmware_reset.V110
        with mock.patch.object(gui.messagebox, 'askyesno', return_value=True) as ask, \
                mock.patch.object(self.app, '_background') as bg:
            self.app.on_reset_close()
            ask.assert_called_once()
            bg.assert_called_once()
        self.assertTrue(self.app.busy)
        self.app._set_busy(False)

    def test_reset_status_runs_and_reports_connect_failure(self):
        def fake_background(work, done):
            try:
                work()
            except BaseException as error:
                done(None, error)
        with mock.patch.object(self.app, '_background', side_effect=fake_background), \
                mock.patch.object(gui.usbdev, 'connect',
                                  side_effect=RuntimeError('Service device not found')):
            self.app.on_reset_status()
        self.assertFalse(self.app.busy)
        self.assertIn('服务模式', _log_text(self.app))
        self.assertIsNone(self.app.reset_value)

    def test_reset_connect_uses_relaxed_identity_and_write_guard(self):
        captured = {}

        class Handle:
            identity = {'model': 'ILCE-7RM4A', 'firmware': '1.10', 'serial_sha256': 'a' * 64}
            closed = False
            guard = object()
            camera = object()

            def close(self):
                Handle.closed = True

        def fake_connect(receipt, progress=None, *, guard_factory, identity_check):
            captured['receipt'] = receipt
            captured['guard'] = guard_factory('transport')
            captured['identity_check'] = identity_check
            return Handle()

        with mock.patch.object(gui.usbdev, 'connect', side_effect=fake_connect), \
                mock.patch.object(gui.usbdev, 'load_current_receipt', return_value=None) as load:
            result = self.app._reset_connect(lambda handle: handle.guard)
        self.assertIs(result, Handle.guard)
        self.assertTrue(Handle.closed)
        load.assert_called_once_with(identity_check=firmware_reset.check_identity)
        self.assertIs(captured['identity_check'], firmware_reset.check_identity)
        self.assertIsInstance(captured['guard'], firmware_reset.Dat4Guard)
        self.assertTrue(captured['guard'].allow_write)

    def test_close_is_refused_while_busy(self):
        self.app.busy = True
        self.app.on_close()
        self.assertTrue(self.root.winfo_exists())
        self.app.busy = False

    def test_error_hint_mapping_is_used_in_the_log(self):
        self.app.log(errors.user_message(RuntimeError('boom')))
        self.assertIn('未预期的问题', _log_text(self.app))


if __name__ == '__main__':
    unittest.main()
