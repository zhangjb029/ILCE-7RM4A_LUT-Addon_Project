import json
import sys
import tempfile
import unittest
from pathlib import Path

from r4atool import t09_deploy as deploy

BOOT_HASH = deploy.BOOTSTRAP_SHA256
TAR_HASH = deploy.BOOT_TAR_SHA256
HOOK_HASH = 'a' * 64
TARGET = deploy.HOOK_CAMERA_PATH
BOOT = deploy.BOOTSTRAP_PATH
TAR = deploy.BOOT_TAR_PATH


def stock_sections():
    return {
        'PRELOAD': {'rc': 0, 'body': (
            "cat: can't open '/etc/ld.so.preload': No such file or directory\n"
            '__PMCA_RC:0__')},
        'FILES': {'rc': 1, 'body': (
            'ls: /etc/a6400-autoexec.so: No such file or directory\n'
            'ls: /tmp/autoexec.sh: No such file or directory\n'
            'ls: /tmp/a6400-*: No such file or directory\n'
            '__PMCA_RC:1__')},
        'SHA256': {'rc': 1, 'body': (
            "sha256sum: can't open '/etc/a6400-autoexec.so': No such file or directory\n"
            "sha256sum: can't open '/tmp/autoexec.sh': No such file or directory\n"
            "sha256sum: can't open '/tmp/a6400-film-boot-v15.tar': No such file or directory\n"
            '__PMCA_RC:1__')},
    }


def _ls_line(path, size=1234, perms='-rwxr-xr-x'):
    return f'{perms}    1 0        0            {size} Jan  1 00:12 {path}'


def current_sections(extra_files=(), extra_preload=(), hook_hash=HOOK_HASH,
                     boot_hash=BOOT_HASH, tar_hash=TAR_HASH, include_preload=True):
    preload_lines = ([TARGET] if include_preload else []) + list(extra_preload)
    files_lines = [
        _ls_line(TARGET, 68360),
        _ls_line(BOOT, 3470),
        _ls_line(TAR, 1341440, '-rw-r--r--'),
    ] + [_ls_line(name) for name in extra_files]
    sha_lines = [
        f'{hook_hash}  {TARGET}',
        f'{boot_hash}  {BOOT}',
        f'{tar_hash}  {TAR}',
    ]
    return {
        'PRELOAD': {'rc': 0, 'body': '\n'.join(preload_lines + ['__PMCA_RC:0__'])},
        'FILES': {'rc': 0, 'body': '\n'.join(files_lines + ['__PMCA_RC:0__'])},
        'SHA256': {'rc': 0, 'body': '\n'.join(sha_lines + ['__PMCA_RC:0__'])},
    }


def render_report(sections):
    chunks = []
    for label, sec in sections.items():
        chunks.append(f'=== {label} (rc={sec["rc"]}) ===\n{sec["body"]}\n')
    return '\n'.join(chunks)


class TestParseReport(unittest.TestCase):
    def test_parses_sections_and_rc(self):
        text = render_report(stock_sections())
        sections = deploy.parse_diag_report(text)
        self.assertEqual(set(sections), {'PRELOAD', 'FILES', 'SHA256'})
        self.assertEqual(sections['FILES']['rc'], 1)
        self.assertIn('No such file', sections['FILES']['body'])

    def test_handles_crlf_and_cr(self):
        text = '=== PRELOAD (rc=0) ===\r\n/etc/a6400-autoexec.so\r\n__PMCA_RC:0__\r\n' \
               '=== FILES (rc=0) ===\r\nfoo\r'
        sections = deploy.parse_diag_report(text)
        self.assertEqual(sections['PRELOAD']['rc'], 0)
        self.assertEqual(sections['PRELOAD']['body'].splitlines()[0], '/etc/a6400-autoexec.so')
        self.assertEqual(sections['FILES']['rc'], 0)

    def test_unparseable_rc_is_none(self):
        sections = deploy.parse_diag_report('=== FILES (rc=abc) ===\nbody\n')
        self.assertIsNone(sections['FILES']['rc'])

    def test_empty_report_has_no_sections(self):
        self.assertEqual(deploy.parse_diag_report(''), {})

    def test_noise_lines_are_ignored(self):
        sections = current_sections()
        body = sections['FILES']['body']
        body = ('/bin/busybox ls -la /etc/a6400-autoexec.so /tmp/autoexec.sh /tmp/a6400-* 2>&1;'
                'R=$?;echo;echo __PMCA_RC:${R}__\n'
                '[  132.790600] Firmware version = 1.11\n'
                '/usr/share/app # [ 132.753390] dhd_bus_init\n'
                'ion 6.37.39.113 (r722271 CY)\n' + body)
        sections['FILES']['body'] = body
        info = deploy.classify_diag(sections)
        self.assertEqual(info['state'], deploy.CURRENT)


class TestClassify(unittest.TestCase):
    def test_stock(self):
        info = deploy.classify_diag(stock_sections())
        self.assertEqual(info['state'], deploy.STOCK)
        self.assertEqual(info['label'], deploy.STATE_LABELS[deploy.STOCK])
        self.assertTrue(deploy.can_deploy(info['state']))
        self.assertFalse(deploy.can_rollback(info['state']))

    def test_current_package(self):
        info = deploy.classify_diag(current_sections())
        self.assertEqual(info['state'], deploy.CURRENT)
        self.assertFalse(deploy.can_deploy(info['state']))
        self.assertTrue(deploy.can_rollback(info['state']))

    def test_current_allows_runtime_logs(self):
        sections = current_sections(extra_files=[deploy.RUNTIME_LOG_PATHS[0]])
        info = deploy.classify_diag(sections)
        self.assertEqual(info['state'], deploy.CURRENT)
        self.assertEqual(info['runtime_logs'], [deploy.RUNTIME_LOG_PATHS[0]])
        self.assertTrue(any('运行日志' in note for note in info['notes']))

    def test_other_when_hashes_do_not_match(self):
        info = deploy.classify_diag(current_sections(boot_hash='b' * 64))
        self.assertEqual(info['state'], deploy.OTHER)
        self.assertTrue(any('autoexec.sh' in reason for reason in info['reasons']))
        info = deploy.classify_diag(current_sections(tar_hash='c' * 64))
        self.assertEqual(info['state'], deploy.OTHER)
        self.assertTrue(any(deploy.BOOT_TAR_PATH in reason for reason in info['reasons']))

    def test_partial_when_preload_missing_the_hook(self):
        info = deploy.classify_diag(current_sections(include_preload=False))
        self.assertEqual(info['state'], deploy.PARTIAL)

    def test_partial_when_files_missing_but_preload_set(self):
        sections = stock_sections()
        sections['PRELOAD'] = {'rc': 0, 'body': f'{TARGET}\n__PMCA_RC:0__'}
        info = deploy.classify_diag(sections)
        self.assertEqual(info['state'], deploy.PARTIAL)

    def test_partial_when_only_some_files_exist(self):
        sections = current_sections()
        sections['FILES']['body'] = '\n'.join([
            _ls_line(TARGET, 68360),
            'ls: /tmp/autoexec.sh: No such file or directory',
            'ls: /tmp/a6400-*: No such file or directory',
            '__PMCA_RC:1__'])
        sections['SHA256']['rc'] = 1
        sections['SHA256']['body'] = '\n'.join([
            f'{HOOK_HASH}  {TARGET}',
            "sha256sum: can't open '/tmp/autoexec.sh': No such file or directory",
            "sha256sum: can't open '/tmp/a6400-film-boot-v15.tar': No such file or directory",
            '__PMCA_RC:1__'])
        info = deploy.classify_diag(sections)
        self.assertEqual(info['state'], deploy.PARTIAL)
        self.assertFalse(info['present'][BOOT])
        self.assertTrue(info['present'][TARGET])

    def test_conflict_on_other_preload_entries(self):
        sections = current_sections(extra_preload=['/usr/lib/libother.so'])
        info = deploy.classify_diag(sections)
        self.assertEqual(info['state'], deploy.CONFLICT)
        self.assertEqual(info['preload_entries'], [TARGET, '/usr/lib/libother.so'])

    def test_tmp_hook_alias_is_not_a_conflict(self):
        # /etc and /tmp are two mount points of /dev/nflasha10, so the
        # `/tmp/a6400-*` glob always lists /etc/a6400-autoexec.so under its
        # /tmp name too. That alias must not look like a legacy hook.
        sections = current_sections(extra_files=[deploy.LEGACY_HOOK_PATH])
        info = deploy.classify_diag(sections)
        self.assertEqual(info['state'], deploy.CURRENT, info['reasons'])
        self.assertEqual(info['legacy'], [])
        self.assertEqual(info['unexpected'], [])
        self.assertTrue(any('别名' in note for note in info['notes']), info['notes'])

    def test_upgrade_backup_files_are_allowed_when_installed(self):
        # T09's installer copies each existing target to <name>.pre-v3c-backup
        # before replacing it; an upgrade from test07/test08 leaves these behind.
        sections = current_sections(extra_files=[TAR + '.pre-v3c-backup'])
        info = deploy.classify_diag(sections)
        self.assertEqual(info['state'], deploy.CURRENT, info['reasons'])
        self.assertEqual(info['backups'], [TAR + '.pre-v3c-backup'])
        self.assertEqual(info['legacy'], [])
        self.assertTrue(any('备份' in note for note in info['notes']), info['notes'])

    def test_backup_file_without_a_complete_install_is_a_conflict(self):
        sections = stock_sections()
        sections['FILES']['body'] = '\n'.join([
            'ls: /etc/a6400-autoexec.so: No such file or directory',
            'ls: /tmp/autoexec.sh: No such file or directory',
            _ls_line(TAR + '.pre-v3c-backup', 1234),
            '__PMCA_RC:1__'])
        info = deploy.classify_diag(sections)
        self.assertEqual(info['state'], deploy.CONFLICT)
        self.assertEqual(info['backups'], [TAR + '.pre-v3c-backup'])

    def test_conflict_on_unexpected_tmp_file(self):
        sections = current_sections(extra_files=['/tmp/a6400-mystery.bin'])
        info = deploy.classify_diag(sections)
        self.assertEqual(info['state'], deploy.CONFLICT)
        self.assertEqual(info['unexpected'], ['/tmp/a6400-mystery.bin'])

    def test_conflict_on_stale_runtime_log_with_nothing_installed(self):
        sections = stock_sections()
        sections['FILES']['body'] = '\n'.join([
            'ls: /etc/a6400-autoexec.so: No such file or directory',
            'ls: /tmp/autoexec.sh: No such file or directory',
            _ls_line(deploy.RUNTIME_LOG_PATHS[0], 10),
            '__PMCA_RC:1__'])
        info = deploy.classify_diag(sections)
        self.assertEqual(info['state'], deploy.CONFLICT)

    def test_conflict_on_stock_body_with_legacy_file(self):
        sections = stock_sections()
        sections['FILES']['body'] = '\n'.join([
            'ls: /etc/a6400-autoexec.so: No such file or directory',
            'ls: /tmp/autoexec.sh: No such file or directory',
            _ls_line(deploy.LEGACY_HOOK_PATH, 10),
            '__PMCA_RC:1__'])
        info = deploy.classify_diag(sections)
        self.assertEqual(info['state'], deploy.CONFLICT)

    def test_unknown_when_required_section_missing(self):
        sections = stock_sections()
        del sections['SHA256']
        info = deploy.classify_diag(sections)
        self.assertEqual(info['state'], deploy.UNKNOWN)
        self.assertTrue(any('SHA256' in r for r in info['reasons']))

    def test_unknown_when_preload_rc_is_nonzero(self):
        sections = stock_sections()
        sections['PRELOAD']['rc'] = 2
        self.assertEqual(deploy.classify_diag(sections)['state'], deploy.UNKNOWN)

    def test_unknown_when_files_rc_is_unexpected(self):
        sections = stock_sections()
        sections['FILES']['rc'] = 2
        self.assertEqual(deploy.classify_diag(sections)['state'], deploy.UNKNOWN)

    def test_unknown_when_files_and_sha_disagree(self):
        sections = stock_sections()
        sections['SHA256'] = {'rc': 0, 'body': f'{BOOT_HASH}  {BOOT}\n__PMCA_RC:0__'}
        info = deploy.classify_diag(sections)
        self.assertEqual(info['state'], deploy.UNKNOWN)

    def test_unknown_when_preload_has_a_permission_error(self):
        sections = stock_sections()
        sections['PRELOAD']['body'] = "cat: can't open '/etc/ld.so.preload': Permission denied\n"
        self.assertEqual(deploy.classify_diag(sections)['state'], deploy.UNKNOWN)

    def test_unknown_when_glob_listing_is_missing(self):
        sections = stock_sections()
        sections['FILES']['body'] = '\n'.join([
            'ls: /etc/a6400-autoexec.so: No such file or directory',
            'ls: /tmp/autoexec.sh: No such file or directory',
            '__PMCA_RC:1__'])
        info = deploy.classify_diag(sections)
        self.assertEqual(info['state'], deploy.UNKNOWN)

    def test_unknown_when_a_hash_is_missing_but_files_exist(self):
        sections = current_sections()
        sections['SHA256']['rc'] = 1
        sections['SHA256']['body'] = '\n'.join([
            f'{HOOK_HASH}  {TARGET}',
            "sha256sum: can't open '/tmp/autoexec.sh': No such file or directory",
            f'{TAR_HASH}  {TAR}',
            '__PMCA_RC:1__'])
        info = deploy.classify_diag(sections)
        self.assertEqual(info['state'], deploy.UNKNOWN)

    def test_unknown_is_not_deployable_but_rollback_is_allowed(self):
        info = deploy.classify_diag({})
        self.assertEqual(info['state'], deploy.UNKNOWN)
        self.assertFalse(deploy.can_deploy(info['state']))
        self.assertTrue(deploy.can_rollback(info['state']))

    def test_summary_text_handles_minimal_dict(self):
        text = deploy.summary_text({'state': deploy.STOCK, 'label': '原厂干净，可部署',
                                    'reasons': ['ok']})
        self.assertIn('原厂干净，可部署', text)
        self.assertIn('ok', text)


class TestRealReports(unittest.TestCase):
    BEFORE = Path(r'F:\固件\analysis\a7r4a_v81_overlay_fw111\delivery'
                  r'\A7R4A-FW1.11-V81Overlay-test03-20261221-T03-before.txt')
    AFTER = Path(r'F:\固件\analysis\a7r4a_v81_overlay_fw111\delivery'
                 r'\A7R4A-FW1.11-V81Overlay-test01-20261219\after-diag.txt')
    T06R1 = Path(r'F:\固件\T06R1\a6400-diag-20261223-230521.txt')
    T09_FIRST = Path(r'F:\固件\T09\a6400-diag-20261226-124043.txt')
    T09_INSTALLED = Path(r'F:\固件\T09\a6400-diag-20261226-124655.txt')
    T09_OLD_PACKAGE = Path(
        r'F:\固件\A7R4A-FW1.11-V81Overlay-test09-Compat-20261225-T09-before.txt')
    T09_AFTER = Path(
        r'F:\固件\A7R4A-FW1.11-V81Overlay-test09-Compat-20261225-T09-after.txt')
    T09_R3_DIAG = Path(r'F:\固件\A7R4A-diag-after3.txt')

    def _info(self, path):
        sections = deploy.parse_diag_report(path.read_text(encoding='utf-8', errors='replace'))
        return deploy.classify_diag(sections)

    @unittest.skipUnless(BEFORE.is_file(), 'real before-install report not present')
    def test_real_clean_before_report_is_stock(self):
        info = self._info(self.BEFORE)
        self.assertEqual(info['state'], deploy.STOCK, info['reasons'])

    @unittest.skipUnless(AFTER.is_file(), 'real after-install report not present')
    def test_real_old_test01_after_report_is_other(self):
        info = self._info(self.AFTER)
        self.assertEqual(info['state'], deploy.OTHER, info['reasons'])
        self.assertEqual(info['legacy'], [])
        self.assertEqual(info['unexpected'], [])

    @unittest.skipUnless(T06R1.is_file(), 'real T06R1 report not present')
    def test_real_t06r1_report_is_an_older_package(self):
        info = self._info(self.T06R1)
        self.assertEqual(info['state'], deploy.OTHER, info['reasons'])
        self.assertEqual(info['legacy'], [])
        self.assertEqual(info['unexpected'], [])
        self.assertFalse(deploy.can_deploy(info['state']))

    @unittest.skipUnless(T09_OLD_PACKAGE.is_file(), 'real T09 pre-upgrade report not present')
    def test_real_prev_package_report_is_other(self):
        info = self._info(self.T09_OLD_PACKAGE)
        self.assertEqual(info['state'], deploy.OTHER, info['reasons'])
        self.assertEqual(info['legacy'], [])

    @unittest.skipUnless(T09_AFTER.is_file(), 'real T09 after report not present')
    def test_real_t09_after_report_is_current_with_upgrade_backups(self):
        info = self._info(self.T09_AFTER)
        self.assertEqual(info['state'], deploy.CURRENT, info['reasons'])
        self.assertEqual(info['backups'], sorted([
            '/tmp/a6400-autoexec.so.pre-v3c-backup',
            '/tmp/a6400-film-boot-v15.tar.pre-v3c-backup']))
        self.assertEqual(info['legacy'], [])
        self.assertEqual(info['unexpected'], [])
        self.assertTrue(any('备份' in note for note in info['notes']))
        self.assertTrue(deploy.can_rollback(info['state']))
        self.assertFalse(deploy.can_deploy(info['state']))

    @unittest.skipUnless(T09_FIRST.is_file(), 'real T09 first diag report not present')
    def test_real_t09_first_diag_after_install_is_current(self):
        self.assertEqual(self._info(self.T09_FIRST)['state'], deploy.CURRENT)

    @unittest.skipUnless(T09_INSTALLED.is_file(), 'real T09 installed report not present')
    def test_real_t09_installed_report_is_current(self):
        self.assertEqual(self._info(self.T09_INSTALLED)['state'], deploy.CURRENT)

    @unittest.skipUnless(T09_R3_DIAG.is_file(), 'real T09 R3 diag report not present')
    def test_real_t09_r3_diag_report_is_current(self):
        self.assertEqual(self._info(self.T09_R3_DIAG)['state'], deploy.CURRENT)


class TestBuildArgv(unittest.TestCase):
    def test_smoke(self):
        self.assertEqual(deploy.build_argv('smoke', 'x.exe'), ['x.exe', '--smoke-test'])

    def test_diag_default_has_no_auto_driver(self):
        argv = deploy.build_argv('diag', 'x.exe', diag_out=Path('d.txt'))
        self.assertEqual(argv, ['x.exe', '--diag', '--diag-out', 'd.txt', '--no-auto-driver'])

    def test_diag_without_out(self):
        self.assertEqual(deploy.build_argv('diag', 'x.exe'), ['x.exe', '--diag', '--no-auto-driver'])

    def test_diag_with_auto_driver(self):
        argv = deploy.build_argv('diag', 'x.exe', diag_out='d.txt', auto_driver=True)
        self.assertEqual(argv, ['x.exe', '--diag', '--diag-out', 'd.txt'])

    def test_deploy(self):
        self.assertEqual(deploy.build_argv('deploy', 'x.exe'), ['x.exe', '--no-auto-driver'])
        self.assertEqual(deploy.build_argv('deploy', 'x.exe', auto_driver=True), ['x.exe'])

    def test_rollback(self):
        self.assertEqual(deploy.build_argv('rollback', 'x.exe'),
                         ['x.exe', '--rollback', '--no-auto-driver'])
        self.assertEqual(deploy.build_argv('rollback', 'x.exe', auto_driver=True),
                         ['x.exe', '--rollback'])

    def test_unknown_action(self):
        with self.assertRaises(ValueError):
            deploy.build_argv('format', 'x.exe')


class TestRunInstaller(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name) / 'sessions'
        self.seen = []

    def tearDown(self):
        self._tmp.cleanup()

    def _runner(self, rc, output, report=None, timed_out=False):
        def run(argv, cwd, env, progress, timeout):
            self.seen.append({'argv': list(argv), 'cwd': cwd, 'env': dict(env), 'timeout': timeout})
            if report is not None and '--diag-out' in argv:
                out_path = Path(argv[argv.index('--diag-out') + 1])
                out_path.write_text(report, encoding='utf-8')
            if progress is not None:
                for line in output.splitlines():
                    progress(line)
            return rc, output, timed_out
        return run

    def test_smoke_ok_without_recording(self):
        result = deploy.run_smoke(process_runner=self._runner(0, 'WIN_ONECLICK_SMOKE_OK\n'))
        self.assertTrue(result.ok)
        self.assertEqual(result.exit_code, 0)
        self.assertIsNone(result.session_dir)
        self.assertEqual(self.seen[0]['argv'][1:], ['--smoke-test'])

    def test_smoke_failure_is_not_ok(self):
        result = deploy.run_smoke(process_runner=self._runner(1, 'boom\n'))
        self.assertFalse(result.ok)
        self.assertFalse(result.markers['smoke'])

    def test_diag_records_session_and_classifies(self):
        report = render_report(stock_sections())
        output = report + '\nV3_CLITE_DIAG_OK saved=C:\\x\\diag.txt\n'
        progress_lines = []
        result = deploy.run_installer(
            'diag', session_root=self.root, progress=progress_lines.append,
            process_runner=self._runner(0, output, report=report))
        self.assertTrue(result.ok)
        self.assertEqual(result.state, deploy.STOCK)
        self.assertEqual(result.diag['label'], deploy.STATE_LABELS[deploy.STOCK])
        self.assertIsNotNone(result.session_dir)
        session = result.session_dir
        self.assertTrue((session / 'console.txt').is_file())
        self.assertTrue((session / 'diag.txt').is_file())
        record = json.loads((session / 'result.json').read_text(encoding='utf-8'))
        self.assertEqual(record['schema'], deploy.RUN_SCHEMA)
        self.assertEqual(record['action'], 'diag')
        self.assertTrue(record['ok'])
        self.assertEqual(record['diag_state'], deploy.STOCK)
        self.assertEqual(record['report']['name'], 'diag.txt')
        self.assertEqual(record['package_id'], deploy.PACKAGE_ID)
        self.assertEqual(record['argv'][0], deploy.INSTALLER_NAME)
        self.assertIn('--diag-out', record['argv'])
        self.assertEqual(record['argv'][-1], '--no-auto-driver')
        self.assertTrue(any('V3_CLITE_DIAG_OK' in line for line in progress_lines))
        self.assertEqual(self.seen[0]['cwd'], deploy.resource_root())
        self.assertEqual(self.seen[0]['env']['PYTHONUTF8'], '1')
        self.assertEqual(self.seen[0]['timeout'], deploy.DEFAULT_TIMEOUTS['diag'])

    def test_diag_with_auto_driver_omits_the_flag(self):
        report = render_report(stock_sections())
        deploy.run_installer(
            'diag', session_root=self.root, auto_driver=True,
            process_runner=self._runner(0, 'V3_CLITE_DIAG_OK saved=x\n' + report, report=report))
        self.assertNotIn('--no-auto-driver', self.seen[0]['argv'])

    def test_diag_ok_requires_the_report_file(self):
        result = deploy.run_installer(
            'diag', session_root=self.root,
            process_runner=self._runner(0, 'V3_CLITE_DIAG_OK saved=x\n'))
        self.assertFalse(result.ok)
        self.assertEqual(result.state, deploy.UNKNOWN)

    def test_diag_without_marker_is_not_ok(self):
        report = render_report(stock_sections())
        result = deploy.run_installer(
            'diag', session_root=self.root,
            process_runner=self._runner(0, report, report=report))
        self.assertFalse(result.ok)
        self.assertEqual(result.state, deploy.STOCK)

    def test_deploy_ok(self):
        output = 'uploading\nV3_CLITE_DEPLOY_OK package=' + deploy.PACKAGE_ID + ' version=V4.1-SLEM-hany\n'
        result = deploy.run_installer(
            'deploy', session_root=self.root, process_runner=self._runner(0, output))
        self.assertTrue(result.ok)
        self.assertEqual(result.exit_code, 0)
        record = json.loads((result.session_dir / 'result.json').read_text(encoding='utf-8'))
        self.assertEqual(record['action'], 'deploy')
        self.assertTrue(record['ok'])
        self.assertIsNone(record['report'])

    def test_deploy_wrong_package_is_not_ok(self):
        output = 'V3_CLITE_DEPLOY_OK package=ffffffffffffffff version=other\n'
        result = deploy.run_installer(
            'deploy', session_root=self.root, process_runner=self._runner(0, output))
        self.assertFalse(result.ok)
        self.assertTrue(result.markers['deploy_any'])
        error = deploy.failure_error(result)
        self.assertIn('package', str(error))

    def test_deploy_failure_rc2_keeps_the_error_line(self):
        output = 'step 1\n[!] 已連線相機，但部署過程發生錯誤：AK chunk=3 failed\n'
        result = deploy.run_installer(
            'deploy', session_root=self.root, process_runner=self._runner(2, output))
        self.assertFalse(result.ok)
        error = deploy.failure_error(result)
        self.assertIn('已連線相機，但部署過程發生錯誤', str(error))
        self.assertIn('退出码 2', str(error))

    def test_rollback_ok(self):
        result = deploy.run_installer(
            'rollback', session_root=self.root,
            process_runner=self._runner(0, 'V3_CLITE_ROLLBACK_OK\n'))
        self.assertTrue(result.ok)
        self.assertEqual(self.seen[0]['argv'][1:], ['--rollback', '--no-auto-driver'])

    def test_timeout_is_recorded_and_not_ok(self):
        result = deploy.run_installer(
            'deploy', session_root=self.root, timeout=5,
            process_runner=self._runner(None, 'partial output\n', timed_out=True))
        self.assertFalse(result.ok)
        self.assertTrue(result.timed_out)
        self.assertIn('[超时]', result.output)
        record = json.loads((result.session_dir / 'result.json').read_text(encoding='utf-8'))
        self.assertTrue(record['timed_out'])
        self.assertFalse(record['ok'])
        self.assertEqual(record['timeout_seconds'], 5.0)

    def test_runner_exception_still_records_a_session(self):
        def boom(argv, cwd, env, progress, timeout):
            raise OSError('cannot start')
        with self.assertRaises(OSError):
            deploy.run_installer('deploy', session_root=self.root, process_runner=boom)
        sessions = [p for p in self.root.iterdir() if p.is_dir()]
        self.assertEqual(len(sessions), 1)
        record = json.loads((sessions[0] / 'result.json').read_text(encoding='utf-8'))
        self.assertIn('cannot start', record['error'])
        self.assertFalse(record['ok'])

    def test_two_runs_get_distinct_session_directories(self):
        a = deploy.run_installer('deploy', session_root=self.root,
                                 process_runner=self._runner(0, 'V3_CLITE_DEPLOY_OK package=' + deploy.PACKAGE_ID + '\n'))
        b = deploy.run_installer('deploy', session_root=self.root,
                                 process_runner=self._runner(0, 'V3_CLITE_DEPLOY_OK package=' + deploy.PACKAGE_ID + '\n'))
        self.assertNotEqual(a.session_dir, b.session_dir)

    def test_missing_installer_raises(self):
        with self.assertRaises(deploy.InstallerError):
            deploy.run_installer('smoke', root=Path(self._tmp.name) / 'empty',
                                 process_runner=self._runner(0, ''))

    def test_diag_without_record_uses_a_temp_report_and_cleans_up(self):
        report = render_report(stock_sections())
        result = deploy.run_installer(
            'diag', record=False,
            process_runner=self._runner(0, 'V3_CLITE_DIAG_OK saved=x\n', report=report))
        self.assertTrue(result.ok)
        self.assertEqual(result.state, deploy.STOCK)
        self.assertIsNone(result.session_dir)
        self.assertIsNone(result.report_path)
        report_path = Path(self.seen[0]['argv'][self.seen[0]['argv'].index('--diag-out') + 1])
        self.assertFalse(report_path.exists())


class TestRunProcess(unittest.TestCase):
    def test_real_subprocess_output(self):
        rc, output, timed_out = deploy._run_process(
            [sys.executable, '-u', '-c', "print('hello-from-child')"], Path('.'), None, None, 30)
        self.assertEqual(rc, 0)
        self.assertFalse(timed_out)
        self.assertIn('hello-from-child', output)

    def test_real_subprocess_timeout_kills_the_child(self):
        rc, output, timed_out = deploy._run_process(
            [sys.executable, '-u', '-c',
             "import time; print('started', flush=True); time.sleep(60)"],
            Path('.'), None, None, 1.0)
        self.assertTrue(timed_out)
        self.assertIsNotNone(rc)
        self.assertIn('started', output)


if __name__ == '__main__':
    unittest.main()
