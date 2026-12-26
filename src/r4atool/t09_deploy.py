"""Wrap the frozen T09 installer (a6400_win_deploy.exe).

The installer is shipped byte-for-byte as delivered and is the only thing that
talks to the camera for the deploy tab. This module does four jobs around it:

* verify the bundled files against the frozen pins before anything runs;
* run the installer (offline smoke test, read-only diagnostic, deploy, rollback)
  with a timeout, streaming its output to the caller and keeping a session
  directory with the console log, the diagnostic report and a result record;
* parse the diagnostic report the installer writes and classify what the body
  currently holds, so the GUI only enables deploy on a clean stock body;
* turn a failed run into an InstallerError whose text carries the installer's
  own error line, so errors.user_message() can pick the right advice.

The classification is deliberately conservative: anything the report does not
show, or shows inconsistently, is UNKNOWN rather than "stock". The diagnostic
does not check the disable markers (/tmp/disable_hook, /mnt/disable_hook,
/mnt/disable.txt), so a body with one of those set cannot be told apart from a
clean one by this report; the UI states that limitation next to the buttons.
"""
from __future__ import annotations

import hashlib
import json
import os
import queue
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import threading
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

from . import journal
from .journal import digest

# ---- frozen package identity ------------------------------------------------
PACKAGE_ID = 'e6a3fd83037ad321'
EDITION = 'A7R4A-FW1.11-V81Overlay-test09-Compat-20261225'
PACKAGE_VERSION = 'A7R4A-FW1.11-V81Overlay-test09-Compat-20261225'
TARGET = 'ILCE-7RM4A FW 1.11'
INSTALLER_REVISION = 'InstallerR2'

INSTALLER_NAME = 'a6400_win_deploy.exe'
ASSETS_META = 'assets.json'
MANIFEST_REL = 'local-boot-package/manifest.json'
BOOT_TAR_REL = 'local-boot-package/persistent/a6400-film-boot-v15.tar'

# name -> (bytes, sha256). These are the frozen T09 delivery files
# (A7R4A-FW1.11-V81Overlay-test09-Compat-20261225, InstallerR2).
FILE_PINS = {
    'a6400_win_deploy.exe': (
        20849332,
        '9266b497e6a21ece6c5fb47722a6a4ac994661c748e1a5e8d1f319e3d05ecb78'),
    'hook-stub.bin': (
        624,
        '3af1ec12def57df7b01dd5ce2a6b926af955bbb5e897d33f8b5eb62683f323f3'),
    'libusb0.dll': (
        122872,
        'ae3b2f271ffcbc856e01c0f9678f869bd89d692895258b783379fb1f8a5c7af0'),
    'wdi-simple.exe': (
        4600320,
        '4b18e395fe0ce50f9ae72ccb03407a7a609f94d7f2045af70bb4e88cc7954c92'),
    'local-boot-package/bootstrap-local.sh': (
        3470,
        '08ba5f0e9d62a9f8ab2041bb2e4e54e9622f833cdd4839b20f738f74430adf66'),
    'local-boot-package/manifest.json': (
        2099,
        '99b17de009f12684fcdabef00102ddea4c2602818604857ccc8cac024f3542da'),
    'local-boot-package/persistent/a6400-film-boot-v15.tar': (
        1341440,
        '5d3eba13549a0bff2caa5261b82c4cc7ae5c437261ffd551415815c7a9ff9ef1'),
}

BOOTSTRAP_SHA256 = FILE_PINS['local-boot-package/bootstrap-local.sh'][1]
BOOT_TAR_SHA256 = FILE_PINS['local-boot-package/persistent/a6400-film-boot-v15.tar'][1]
BOOT_TAR_BYTES = FILE_PINS['local-boot-package/persistent/a6400-film-boot-v15.tar'][0]

# dest inside the boot tar -> (size, sha256), from local-boot-package/manifest.json.
ARTIFACT_PINS = {
    'addon_a7r4a_stage2.so': (
        700304,
        'd60ef177f4a8ba6947e0d0a82c1e1a2d3d63e0f2c639e3cef2e18dd4fb737623'),
    'prepare.sh': (
        3386,
        '9285be850c291b048d6bd32d1dacd766de1bc6e647d896ba379c322dd44e4c16'),
    'r4a-check-persist.req': (
        516,
        '46e9e7fb139a4995a5d65ca08a8ffb77bb2407109288ac4578ba3406d34e6640'),
    'r4a-install-persist.req': (
        516,
        'f2bd6b08d4b0bec43e6713e296515abb4b8609df90bf324cecfc2d6a02959d79'),
    'r4a-remove-persist.req': (
        516,
        '0e9abd586e8096b883f170c6176e0c4a7ce07460b538c7efbadd705da1f0e014'),
    'r4a-v81-overlay-guard.elf': (
        68360,
        '7d8db7100e3d16a7ad644885409f47d4b50c89cc849118e922b6ea7fe23b05bd'),
    'r4a-v81-overlay.so': (
        550328,
        'a63e50880104c24b90577ff6b070b57d03c7c39fde8f036534d5ceb04569db9b'),
    'runtime-start.sh': (
        6576,
        'ab24d3ce50dfaa1e459e14d7ad855a8defe3039d0ffcfefe1cf806c898ae4cad'),
}
COMPONENT_SHA256 = ARTIFACT_PINS['r4a-v81-overlay.so'][1]
GUARD_SHA256 = ARTIFACT_PINS['r4a-v81-overlay-guard.elf'][1]
ADDON_SHA256 = ARTIFACT_PINS['addon_a7r4a_stage2.so'][1]

# ---- paths on the camera (mirror pmca_deploy_v3_clite.py) -------------------
PRELOAD_PATH = '/etc/ld.so.preload'
HOOK_CAMERA_PATH = '/etc/a6400-autoexec.so'
BOOTSTRAP_PATH = '/tmp/autoexec.sh'
BOOT_TAR_PATH = '/tmp/a6400-film-boot-v15.tar'
TARGET_PATHS = (HOOK_CAMERA_PATH, BOOTSTRAP_PATH, BOOT_TAR_PATH)

# `/tmp` and `/etc` are both mount points of /dev/nflasha10 (the vfat root),
# so `/tmp/a6400-autoexec.so` and `/etc/a6400-autoexec.so` are two names for
# the same file. Only when the /etc hook is absent does a file at this path
# mean a pre-V3.6 hook installed at /tmp.
LEGACY_HOOK_PATH = '/tmp/a6400-autoexec.so'
RUNTIME_LOG_PATHS = ('/tmp/a6400-hook-err.log', '/tmp/a6400-ui-hang.log')
LEGACY_PATHS = frozenset({
    LEGACY_HOOK_PATH,
    '/tmp/a6400-charo-bind.elf',
    '/tmp/a6400-charo-shutter.pcm',
    '/tmp/a6400-charo-connect.pcm',
    '/tmp/a6400-charo-push.pcm',
})

# ---- output markers ---------------------------------------------------------
SMOKE_MARK = 'WIN_ONECLICK_SMOKE_OK'
DIAG_MARK = 'V3_CLITE_DIAG_OK saved='
DEPLOY_PREFIX = 'V3_CLITE_DEPLOY_OK'
DEPLOY_MARK = f'{DEPLOY_PREFIX} package={PACKAGE_ID}'
ROLLBACK_MARK = 'V3_CLITE_ROLLBACK_OK'

ACTION_LABELS = {
    'smoke': '离线冒烟测试',
    'diag': '只读诊断',
    'deploy': '部署 T09',
    'rollback': '卸载/回退',
}
MARKER_LABELS = {
    'smoke': SMOKE_MARK,
    'diag': 'V3_CLITE_DIAG_OK',
    'deploy': f'{DEPLOY_PREFIX} package={PACKAGE_ID}',
    'deploy_any': DEPLOY_PREFIX,
    'rollback': ROLLBACK_MARK,
}
DEFAULT_TIMEOUTS = {
    'smoke': 120.0,
    'diag': 600.0,
    'deploy': 1800.0,
    'rollback': 600.0,
}

# ---- body states ------------------------------------------------------------
STOCK = 'STOCK'
CURRENT = 'CURRENT'
OTHER = 'OTHER'
PARTIAL = 'PARTIAL'
CONFLICT = 'CONFLICT'
UNKNOWN = 'UNKNOWN'

STATE_LABELS = {
    STOCK: '原厂干净，可部署',
    CURRENT: '已安装当前 T09 包',
    OTHER: '已安装其它内容/旧版本',
    PARTIAL: '安装不完整或状态不一致',
    CONFLICT: '存在冲突或旧插件文件',
    UNKNOWN: '状态不明',
}

RUN_SCHEMA = 'r4atool-deploy-run-v1'


def can_deploy(state) -> bool:
    """Only a body the diagnostic showed clean may be written."""
    return state == STOCK


def can_rollback(state) -> bool:
    """Rollback is a fixed-list cleanup; it is harmless on an unknown state."""
    return state in (CURRENT, OTHER, PARTIAL, CONFLICT, UNKNOWN)


# ---- resources --------------------------------------------------------------
def resource_root() -> Path:
    """Directory holding the frozen T09 files."""
    if getattr(sys, 'frozen', False):
        base = Path(getattr(sys, '_MEIPASS', Path(sys.executable).parent))
        return base / 'data' / 't09'
    return Path(__file__).resolve().parent.parent / 'data' / 't09'


def _fail(message: str) -> None:
    raise ValueError(f'内置 T09 资源校验失败：{message}')


def verify_assets(root=None) -> dict:
    """Check every bundled file, the manifest and the boot tar against the pins.

    Returns a summary dict on success; raises ValueError (whose text starts with
    '内置 T09 资源校验失败') on the first mismatch.
    """
    root = Path(root) if root is not None else resource_root()
    root_resolved = root.resolve()

    meta_path = root / ASSETS_META
    try:
        meta = json.loads(meta_path.read_text(encoding='utf-8'))
    except (OSError, ValueError) as error:
        _fail(f'无法读取 {ASSETS_META}（{error}）')
    if not isinstance(meta, dict):
        _fail(f'{ASSETS_META} 格式错误')
    for key, expected in (
        ('package_id', PACKAGE_ID),
        ('version', PACKAGE_VERSION),
        ('edition', EDITION),
        ('target', TARGET),
        ('installer_revision', INSTALLER_REVISION),
    ):
        if meta.get(key) != expected:
            _fail(f'{ASSETS_META} 的 {key} 为 {meta.get(key)!r}，预期 {expected!r}')
    files_meta = meta.get('files')
    if not isinstance(files_meta, dict) or set(files_meta) != set(FILE_PINS):
        _fail(f'{ASSETS_META} 的文件清单与冻结清单不一致')

    total = 0
    for name, (size, sha) in FILE_PINS.items():
        entry = files_meta.get(name)
        if not isinstance(entry, dict) or entry.get('bytes') != size or entry.get('sha256') != sha:
            _fail(f'{name} 在 {ASSETS_META} 中的登记值与冻结清单不一致')
        path = root / name
        try:
            resolved = path.resolve()
        except OSError as error:
            _fail(f'{name} 路径无法解析（{error}）')
        if resolved != root_resolved and root_resolved not in resolved.parents:
            _fail(f'{name} 路径越界')
        if not resolved.is_file():
            _fail(f'缺少 {name}')
        data = resolved.read_bytes()
        if len(data) != size:
            _fail(f'{name} 大小为 {len(data)} 字节，预期 {size}')
        if digest(data) != sha:
            _fail(f'{name} 的 SHA256 与冻结清单不一致')
        total += len(data)

    manifest_path = root / MANIFEST_REL
    try:
        manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
    except (OSError, ValueError) as error:
        _fail(f'无法读取 {MANIFEST_REL}（{error}）')
    if not isinstance(manifest, dict):
        _fail(f'{MANIFEST_REL} 格式错误')
    for key, expected in (
        ('package_id', PACKAGE_ID),
        ('edition', EDITION),
        ('target_firmware', TARGET),
        ('bootstrap_sha256', BOOTSTRAP_SHA256),
        ('boot_tar_sha256', BOOT_TAR_SHA256),
        ('boot_tar_bytes', BOOT_TAR_BYTES),
    ):
        if manifest.get(key) != expected:
            _fail(f'{MANIFEST_REL} 的 {key} 为 {manifest.get(key)!r}，预期 {expected!r}')
    if manifest.get('extra_persistent_files') != []:
        _fail(f'{MANIFEST_REL} 的 extra_persistent_files 不是空列表')

    artifacts = manifest.get('artifacts')
    if not isinstance(artifacts, list):
        _fail(f'{MANIFEST_REL} 缺少 artifacts 列表')
    by_dest = {}
    for artifact in artifacts:
        if not isinstance(artifact, dict) or not isinstance(artifact.get('dest'), str):
            _fail(f'{MANIFEST_REL} 的 artifacts 条目格式错误')
        by_dest[artifact['dest']] = artifact
    if set(by_dest) != set(ARTIFACT_PINS):
        _fail(f'{MANIFEST_REL} 的 artifacts 清单与冻结清单不一致')
    for dest, (size, sha) in ARTIFACT_PINS.items():
        artifact = by_dest[dest]
        if artifact.get('size') != size or artifact.get('sha256') != sha:
            _fail(f'{MANIFEST_REL} 中 {dest} 的大小或 SHA256 与冻结清单不一致')

    tar_path = root / BOOT_TAR_REL
    try:
        with tarfile.open(tar_path, 'r:*') as archive:
            members = {member.name: member for member in archive.getmembers() if member.isfile()}
            if set(members) != set(ARTIFACT_PINS):
                _fail(f'{BOOT_TAR_REL} 的成员清单与 manifest artifacts 不一致')
            for dest, (size, sha) in ARTIFACT_PINS.items():
                member = members[dest]
                extracted = archive.extractfile(member)
                data = extracted.read() if extracted is not None else b''
                if len(data) != size or digest(data) != sha:
                    _fail(f'{BOOT_TAR_REL} 中 {dest} 的大小或 SHA256 与 manifest 不一致')
    except (OSError, tarfile.TarError) as error:
        _fail(f'无法读取 {BOOT_TAR_REL}（{error}）')

    return {
        'root': str(root),
        'package_id': PACKAGE_ID,
        'version': PACKAGE_VERSION,
        'edition': EDITION,
        'target': TARGET,
        'installer_sha256': FILE_PINS[INSTALLER_NAME][1],
        'installer_bytes': FILE_PINS[INSTALLER_NAME][0],
        'component_sha256': COMPONENT_SHA256,
        'guard_sha256': GUARD_SHA256,
        'addon_sha256': ADDON_SHA256,
        'bootstrap_sha256': BOOTSTRAP_SHA256,
        'boot_tar_sha256': BOOT_TAR_SHA256,
        'files': len(FILE_PINS),
        'bytes': total,
        'artifacts': len(ARTIFACT_PINS),
    }


# ---- installer invocation ---------------------------------------------------
class InstallerError(RuntimeError):
    """A failed installer run; .result carries the recorded InstallerResult."""

    def __init__(self, message: str, result: 'InstallerResult | None' = None):
        super().__init__(message)
        self.result = result


@dataclass
class InstallerResult:
    action: str
    exit_code: int | None
    output: str
    markers: dict
    ok: bool
    timed_out: bool = False
    session_dir: Path | None = None
    report_path: Path | None = None
    diag: dict | None = None
    summary: str = ''

    @property
    def state(self) -> str | None:
        return self.diag.get('state') if isinstance(self.diag, dict) else None


def build_argv(action: str, exe, diag_out=None, auto_driver: bool = False) -> list:
    exe = str(exe)
    if action == 'smoke':
        return [exe, '--smoke-test']
    if action == 'diag':
        argv = [exe, '--diag']
        if diag_out is not None:
            argv += ['--diag-out', str(diag_out)]
        if not auto_driver:
            argv.append('--no-auto-driver')
        return argv
    if action == 'deploy':
        argv = [exe]
        if not auto_driver:
            argv.append('--no-auto-driver')
        return argv
    if action == 'rollback':
        argv = [exe, '--rollback']
        if not auto_driver:
            argv.append('--no-auto-driver')
        return argv
    raise ValueError(f'未知动作：{action!r}')


def _markers(output: str) -> dict:
    return {
        'smoke': SMOKE_MARK in output,
        'diag': DIAG_MARK in output,
        'deploy': DEPLOY_MARK in output,
        'deploy_any': DEPLOY_PREFIX in output,
        'rollback': ROLLBACK_MARK in output,
    }


_ANSI_RE = re.compile(r'\x1b\[[0-9;?]*[A-Za-z]')


def _decode_console(raw: bytes) -> str:
    try:
        return raw.decode('utf-8')
    except UnicodeDecodeError:
        for encoding in ('mbcs', 'gbk'):
            try:
                return raw.decode(encoding)
            except (UnicodeDecodeError, LookupError):
                continue
        return raw.decode('utf-8', errors='replace')


def _kill_tree(proc) -> None:
    if os.name == 'nt':
        try:
            subprocess.run(
                ['taskkill', '/F', '/T', '/PID', str(proc.pid)],
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0), timeout=15)
        except Exception:
            pass
    try:
        proc.kill()
    except Exception:
        pass


def _run_process(argv, cwd, env, progress, timeout):
    """Run the installer, stream lines to progress(), kill the tree on timeout."""
    kwargs = {}
    if os.name == 'nt':
        kwargs['creationflags'] = getattr(subprocess, 'CREATE_NO_WINDOW', 0)
    proc = subprocess.Popen(
        [str(arg) for arg in argv], cwd=str(cwd), env=env,
        stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        bufsize=0, **kwargs)
    lines: list[str] = []
    events: queue.Queue = queue.Queue()

    def reader():
        try:
            stream = proc.stdout
            while stream is not None:
                raw = stream.readline()
                if not raw:
                    break
                events.put(_decode_console(raw))
        except Exception:
            pass
        finally:
            events.put(None)

    thread = threading.Thread(target=reader, daemon=True)
    thread.start()

    def emit(line: str) -> None:
        lines.append(line)
        if progress is not None:
            try:
                progress(line)
            except Exception:
                pass

    deadline = time.monotonic() + timeout if timeout else None
    timed_out = False
    eof = False
    while not eof:
        wait = 0.2
        if deadline is not None:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                if proc.poll() is None:
                    timed_out = True
                    break
                deadline = None
            else:
                wait = min(wait, remaining)
        try:
            item = events.get(timeout=wait)
        except queue.Empty:
            continue
        if item is None:
            eof = True
            break
        emit(item.rstrip('\r\n'))

    if timed_out:
        _kill_tree(proc)
        drain_deadline = time.monotonic() + 1.0
        while time.monotonic() < drain_deadline:
            try:
                item = events.get(timeout=0.1)
            except queue.Empty:
                if not thread.is_alive():
                    break
                continue
            if item is None:
                break
            emit(item.rstrip('\r\n'))
    try:
        rc = proc.wait(timeout=10)
    except subprocess.TimeoutExpired:
        _kill_tree(proc)
        rc = proc.wait()
    thread.join(timeout=2)
    try:
        if proc.stdout is not None:
            proc.stdout.close()
    except Exception:
        pass
    return rc, '\n'.join(lines), timed_out


def _tail(text: str, limit: int = 2000) -> str:
    cleaned = _ANSI_RE.sub('', text or '').strip()
    if len(cleaned) <= limit:
        return cleaned
    return '…\n' + cleaned[-limit:]


def failure_error(result: InstallerResult) -> InstallerError:
    """InstallerError whose text includes the installer's own error lines."""
    label = ACTION_LABELS.get(result.action, result.action)
    code = '未知' if result.exit_code is None else str(result.exit_code)
    if result.action == 'smoke':
        # errors.FAILURE_HINTS matches this exact phrase.
        lines = [f'安装器离线冒烟测试失败（退出码 {code}）。']
    else:
        lines = [f'{label}失败（退出码 {code}）。']
    if result.timed_out:
        lines.append('等待超时，安装器进程树已被终止。')
    if not result.markers.get(result.action):
        if result.action == 'deploy' and result.markers.get('deploy_any'):
            lines.append(f'输出里出现了 {DEPLOY_PREFIX}，但 package 不是 {PACKAGE_ID}。')
        else:
            lines.append(f'未看到成功标记 {MARKER_LABELS.get(result.action, result.action)}。')
    if result.diag:
        lines.append(summary_text(result.diag))
    tail = _tail(result.output)
    if tail:
        lines.append('安装器输出末尾：\n' + tail)
    return InstallerError('\n'.join(lines), result)


def _read_diag(report_path: Path | None, output: str) -> tuple:
    """Return (classification, parsed_ok) from the report file or the console."""
    if report_path is not None and report_path.is_file():
        text = report_path.read_text(encoding='utf-8', errors='replace')
        sections = parse_diag_report(text)
        if sections:
            return classify_diag(sections), True
        return _unknown_info('诊断报告中没有找到 === LABEL (rc=N) === 段落'), False
    sections = parse_diag_report(output)
    if sections:
        return classify_diag(sections), True
    return _unknown_info('诊断报告缺失：安装器没有写出 --diag-out 文件'), False


def _write_record(session_dir: Path, *, action, rc, timed_out, output, argv, auto_driver,
                  started, ended, timeout, markers, ok, report_path, classification,
                  error=None) -> dict:
    console_bytes = (output or '').encode('utf-8')
    console_path = session_dir / 'console.txt'
    with console_path.open('xb') as stream:
        stream.write(console_bytes)
    report = None
    if report_path is not None and report_path.is_file():
        data = report_path.read_bytes()
        report = {'name': report_path.name, 'bytes': len(data), 'sha256': digest(data)}
    record = {
        'schema': RUN_SCHEMA,
        'action': action,
        'ok': bool(ok),
        'exit_code': rc,
        'timed_out': bool(timed_out),
        'timeout_seconds': timeout,
        'auto_driver': bool(auto_driver),
        'argv': [Path(str(argv[0])).name] + [str(arg) for arg in argv[1:]],
        'started': started.isoformat(timespec='seconds'),
        'ended': ended.isoformat(timespec='seconds'),
        'duration_seconds': round((ended - started).total_seconds(), 3),
        'console': console_path.name,
        'console_sha256': digest(console_bytes),
        'markers': markers,
        'report': report,
        'diag_state': classification.get('state') if classification else None,
        'diag_label': classification.get('label') if classification else None,
        'diag_reasons': list(classification.get('reasons') or []) if classification else [],
        'package_id': PACKAGE_ID,
        'installer_sha256': FILE_PINS[INSTALLER_NAME][1],
    }
    if error:
        record['error'] = error
    with (session_dir / 'result.json').open('x', encoding='utf-8') as stream:
        json.dump(record, stream, ensure_ascii=False, indent=2)
        stream.write('\n')
    return record


def run_installer(action: str, *, root=None, session_root=None, progress=None, timeout=None,
                  auto_driver: bool = False, process_runner=None,
                  record: bool = True) -> InstallerResult:
    """Run one installer action and keep a session directory when record=True."""
    if action not in ACTION_LABELS:
        raise ValueError(f'未知动作：{action!r}')
    root = Path(root) if root is not None else resource_root()
    exe = root / INSTALLER_NAME
    if not exe.is_file():
        raise InstallerError(f'内置安装器不存在：{exe}')
    say = progress or (lambda _message: None)
    seconds = DEFAULT_TIMEOUTS[action] if timeout is None else float(timeout)

    session_dir = None
    if record:
        base = Path(session_root) if session_root is not None else journal.deploy_root()
        base.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S')
        for attempt in range(1000):
            name = f'{stamp}-{action}' + (f'-{attempt}' if attempt else '')
            candidate = base / name
            try:
                candidate.mkdir(exist_ok=False)
            except FileExistsError:
                continue
            session_dir = candidate
            break
        if session_dir is None:
            raise RuntimeError('无法创建部署会话目录')

    temp_ctx = None
    if action == 'diag':
        if session_dir is not None:
            report_path = session_dir / 'diag.txt'
        else:
            temp_ctx = tempfile.TemporaryDirectory(prefix='r4atool-diag-')
            report_path = Path(temp_ctx.name) / 'diag.txt'
    else:
        report_path = None

    argv = build_argv(action, exe, diag_out=report_path, auto_driver=auto_driver)
    env = os.environ.copy()
    env.update(PYTHONIOENCODING='utf-8', PYTHONUTF8='1', PYTHONUNBUFFERED='1')
    say(f'开始{ACTION_LABELS[action]}：{INSTALLER_NAME} {" ".join(str(arg) for arg in argv[1:])}')
    started = datetime.now(timezone.utc)
    runner = process_runner or _run_process
    try:
        try:
            rc, output, timed_out = runner(argv, root, env, progress, seconds)
        except BaseException as error:
            ended = datetime.now(timezone.utc)
            if session_dir is not None:
                _write_record(
                    session_dir, action=action, rc=None, timed_out=False, output='', argv=argv,
                    auto_driver=auto_driver, started=started, ended=ended, timeout=seconds,
                    markers=_markers(''), ok=False, report_path=None, classification=None,
                    error=f'{type(error).__name__}: {error}')
            raise

        ended = datetime.now(timezone.utc)
        output = output or ''
        rc = int(rc) if rc is not None else None
        timed_out = bool(timed_out)
        if timed_out:
            output = output.rstrip() + (
                f'\n[超时] {ACTION_LABELS[action]}超过 {seconds:g} 秒未完成，已终止进程树。')
        markers = _markers(output)
        classification = None
        parsed = False
        if action == 'diag':
            classification, parsed = _read_diag(report_path, output)

        if action == 'smoke':
            ok = rc == 0 and not timed_out and markers['smoke']
        elif action == 'diag':
            ok = rc == 0 and not timed_out and markers['diag'] and parsed
        elif action == 'deploy':
            ok = rc == 0 and not timed_out and markers['deploy']
        else:
            ok = rc == 0 and not timed_out and markers['rollback']

        result_report = report_path if session_dir is not None else None
        if session_dir is not None:
            _write_record(
                session_dir, action=action, rc=rc, timed_out=timed_out, output=output,
                argv=argv, auto_driver=auto_driver, started=started, ended=ended,
                timeout=seconds, markers=markers, ok=ok, report_path=report_path,
                classification=classification)
        summary = summary_text(classification) if classification is not None else ''
        return InstallerResult(
            action=action, exit_code=rc, output=output, markers=markers, ok=ok,
            timed_out=timed_out, session_dir=session_dir, report_path=result_report,
            diag=classification, summary=summary)
    finally:
        if temp_ctx is not None:
            temp_ctx.cleanup()


def run_smoke(root=None, process_runner=None) -> InstallerResult:
    """Offline smoke test of the bundled installer; nothing touches USB."""
    return run_installer(
        'smoke', root=root, progress=None, timeout=DEFAULT_TIMEOUTS['smoke'],
        process_runner=process_runner, record=False)


# ---- diagnostic report parsing ----------------------------------------------
_SECTION_RE = re.compile(r'^=== ([A-Z0-9_]+) \(rc=([^)]*)\) ===[ \t]*$', re.M)
_KERNEL_RE = re.compile(r'\[\s*\d+\.\d+\]')
_LS_LINE_RE = re.compile(
    r'^(?P<perms>[-dlcbps][rwxsStT-]{9})[.+@]?\s+\d+\s+\S+\s+\S+\s+(?P<size>\d+)'
    r'\s+\S+\s+\S+\s+\S+\s+(?P<name>.+?)\s*$')
_LS_ERR_RE = re.compile(r'^ls:\s+(.+?):\s+(.+)$')
_SHA_LINE_RE = re.compile(r'^([0-9a-fA-F]{64})\s+\*?(/.+?)\s*$')
_SHA_ERR_QUOTED_RE = re.compile(r"^sha256sum:\s+can't open '([^']+)':\s*(.+)$")
_SHA_ERR_PLAIN_RE = re.compile(r'^sha256sum:\s+(/.+?):\s*(.+)$')
_NO_SUCH_RE = re.compile(r'no such file or directory', re.I)


def parse_diag_report(text: str) -> dict:
    """Split the installer's report into {LABEL: {'rc': int|None, 'body': str}}."""
    normalized = (text or '').replace('\r\n', '\n').replace('\r', '\n')
    matches = list(_SECTION_RE.finditer(normalized))
    sections = {}
    for index, match in enumerate(matches):
        label = match.group(1)
        rc_text = match.group(2).strip()
        try:
            rc = int(rc_text)
        except ValueError:
            rc = None
        end = matches[index + 1].start() if index + 1 < len(matches) else len(normalized)
        body = normalized[match.end():end].strip('\n')
        sections[label] = {'rc': rc, 'body': body}
    return sections


def _clean_lines(body: str) -> list[str]:
    """Drop echoed commands, prompts, kernel dmesg noise and RC trailers."""
    out = []
    for raw in _ANSI_RE.sub('', body or '').replace('\r', '\n').split('\n'):
        line = raw.strip()
        if not line:
            continue
        if '__PMCA_RC' in line or ';R=$?' in line or 'R=$?;echo' in line:
            continue
        if _KERNEL_RE.search(line):
            continue
        if line.startswith('/usr/share/app #') or line.startswith('/bin/busybox'):
            continue
        out.append(line)
    return out


def _unknown_info(reason: str, sections=None) -> dict:
    return {
        'state': UNKNOWN,
        'label': STATE_LABELS[UNKNOWN],
        'reasons': [reason],
        'preload_entries': [],
        'present': {path: False for path in TARGET_PATHS},
        'hashes': {},
        'listed': {},
        'extras_tmp': {},
        'legacy': [],
        'backups': [],
        'unexpected': [],
        'runtime_logs': [],
        'notes': [],
        'sections': sorted(sections) if isinstance(sections, dict) else [],
    }


def _is_backup(name: str) -> bool:
    return name.endswith('.pre-v3c-backup')


def classify_diag(sections: dict) -> dict:
    """Decide what the body currently holds from the parsed diagnostic report."""
    if not isinstance(sections, dict):
        return _unknown_info('诊断报告格式错误')

    def section(name):
        sec = sections.get(name)
        if not isinstance(sec, dict) or not isinstance(sec.get('body'), str):
            return None
        return sec

    preload_sec = section('PRELOAD')
    files_sec = section('FILES')
    sha_sec = section('SHA256')
    missing_sections = [
        name for name, sec in (('PRELOAD', preload_sec), ('FILES', files_sec), ('SHA256', sha_sec))
        if sec is None
    ]
    if missing_sections:
        return _unknown_info('诊断报告缺少必需段落：' + '、'.join(missing_sections), sections)
    if preload_sec.get('rc') != 0:
        return _unknown_info(f'PRELOAD 段返回码异常（rc={preload_sec.get("rc")}）', sections)
    if files_sec.get('rc') not in (0, 1):
        return _unknown_info(f'FILES 段返回码异常（rc={files_sec.get("rc")}）', sections)
    if sha_sec.get('rc') not in (0, 1):
        return _unknown_info(f'SHA256 段返回码异常（rc={sha_sec.get("rc")}）', sections)

    problems: list[str] = []

    # ---- PRELOAD ----
    entries: list[str] = []
    for line in _clean_lines(preload_sec['body']):
        if line.startswith('cat:'):
            low = line.lower()
            if _NO_SUCH_RE.search(low):
                continue
            problems.append(f'PRELOAD 读取出错：{line}')
            continue
        if line.startswith('/'):
            for token in line.split():
                if token.startswith('/'):
                    entries.append(token)
                else:
                    problems.append(f'PRELOAD 行无法解析：{line}')
            continue
        # Anything else is dmesg continuation noise.

    # ---- FILES ----
    listed: dict[str, dict] = {}
    listed_missing: set[str] = set()
    glob_empty = False
    extras_tmp: dict[str, int] = {}
    files_errors: list[str] = []
    for line in _clean_lines(files_sec['body']):
        err = _LS_ERR_RE.match(line)
        if err:
            path, message = err.group(1).strip(), err.group(2).strip()
            if path in TARGET_PATHS:
                if _NO_SUCH_RE.search(message):
                    listed_missing.add(path)
                else:
                    files_errors.append(f'FILES 列出 {path} 出错：{line}')
            elif path == '/tmp/a6400-*':
                if _NO_SUCH_RE.search(message):
                    glob_empty = True
                else:
                    files_errors.append(f'FILES 展开 /tmp/a6400-* 出错：{line}')
            else:
                files_errors.append(f'FILES 出现未预期路径的错误：{line}')
            continue
        match = _LS_LINE_RE.match(line)
        if match:
            name = match.group('name')
            if ' -> ' in name:
                name = name.split(' -> ', 1)[0].strip()
            name = name.strip()
            size = int(match.group('size'))
            if name in TARGET_PATHS:
                listed[name] = {'size': size, 'perms': match.group('perms')}
            elif name.startswith('/tmp/a6400-'):
                extras_tmp[name] = size
            continue
        # Echo fragments and dmesg continuations are ignored.

    # ---- SHA256 ----
    hashes: dict[str, str] = {}
    hash_missing: set[str] = set()
    hash_errors: list[str] = []
    for line in _clean_lines(sha_sec['body']):
        match = _SHA_LINE_RE.match(line)
        if match:
            hashes[match.group(2).strip()] = match.group(1).lower()
            continue
        err = _SHA_ERR_QUOTED_RE.match(line) or _SHA_ERR_PLAIN_RE.match(line)
        if err:
            path, message = err.group(1).strip(), err.group(2).strip()
            if path in TARGET_PATHS:
                if _NO_SUCH_RE.search(message):
                    hash_missing.add(path)
                else:
                    hash_errors.append(f'SHA256 计算 {path} 出错：{line}')
            else:
                hash_errors.append(f'SHA256 出现未预期路径的错误：{line}')
            continue
        # Echo fragments and dmesg continuations are ignored.

    problems.extend(files_errors)
    problems.extend(hash_errors)

    # ---- cross-check presence between FILES and SHA256 ----
    present: dict[str, bool] = {}
    presence_unknown: list[str] = []
    for path in TARGET_PATHS:
        in_files = path in listed
        missing_in_files = path in listed_missing
        if path == BOOT_TAR_PATH and not in_files and not missing_in_files:
            # The installer's FILES section lists `/tmp/a6400-*`, not the tar
            # path: an expanded glob that contains the tar proves it exists.
            if path in extras_tmp:
                in_files = True
            elif glob_empty or extras_tmp:
                missing_in_files = True
        has_hash = path in hashes
        missing_hash = path in hash_missing
        if in_files and has_hash:
            present[path] = True
        elif missing_in_files and missing_hash:
            present[path] = False
        elif in_files and missing_hash:
            problems.append(f'{path}：FILES 显示存在，但 SHA256 报不存在')
            presence_unknown.append(path)
        elif missing_in_files and has_hash:
            problems.append(f'{path}：FILES 报不存在，但 SHA256 给出了哈希')
            presence_unknown.append(path)
        elif in_files and not has_hash and not missing_hash:
            present[path] = True
        elif missing_in_files and not has_hash and not missing_hash:
            presence_unknown.append(path)
            problems.append(f'{path}：FILES 报不存在，但 SHA256 没有给出任何结果')
        else:
            presence_unknown.append(path)
            problems.append(f'{path}：FILES 段没有给出存在性')

    any_tmp_listed = bool(extras_tmp) or any(
        name in TARGET_PATHS and name.startswith('/tmp/a6400-') for name in listed)
    if not glob_empty and not any_tmp_listed:
        problems.append('FILES 段缺少 /tmp/a6400-* 的清单（输出可能不完整）')

    preload_hook = HOOK_CAMERA_PATH in entries
    preload_other = [entry for entry in entries if entry != HOOK_CAMERA_PATH]
    extras_names = sorted(extras_tmp)
    hook_exists = bool(present.get(HOOK_CAMERA_PATH)) or HOOK_CAMERA_PATH in listed
    # `/etc` and `/tmp` are two mount points of /dev/nflasha10: when the hook
    # exists at /etc/a6400-autoexec.so, the `/tmp/a6400-*` glob necessarily
    # lists the very same file as /tmp/a6400-autoexec.so. That is an alias,
    # not a legacy hook. With no /etc hook, a file there is still legacy.
    alias_names = ({LEGACY_HOOK_PATH}
                   if hook_exists and LEGACY_HOOK_PATH in extras_tmp else set())
    # T09's installer copies every existing target to <name>.pre-v3c-backup
    # before replacing it (and --rollback removes those copies again), so an
    # upgrade from test07/test08 legitimately leaves backups on the body.
    # They only count as a conflict when no complete install is present.
    backup_names = sorted(
        name for name in extras_names
        if _is_backup(name) and name not in alias_names)
    legacy = sorted(
        name for name in extras_names
        if name in LEGACY_PATHS and name not in alias_names)
    runtime_logs = sorted(name for name in extras_names if name in RUNTIME_LOG_PATHS)
    unexpected = sorted(
        name for name in extras_names
        if name not in legacy and name not in backup_names
        and name not in runtime_logs and name not in alias_names)
    alias_notes = []
    if alias_names:
        alias_notes.append(
            f'{LEGACY_HOOK_PATH} 是 {HOOK_CAMERA_PATH} 经 /tmp 挂载别名看到的同一文件，不算旧插件文件')

    base = {
        'state': UNKNOWN,
        'label': STATE_LABELS[UNKNOWN],
        'reasons': [],
        'preload_entries': entries,
        'present': present,
        'hashes': hashes,
        'listed': listed,
        'extras_tmp': extras_tmp,
        'legacy': legacy,
        'backups': backup_names,
        'unexpected': unexpected,
        'runtime_logs': runtime_logs,
        'notes': [],
        'sections': sorted(sections),
    }

    def finish(state: str, reasons: list[str], notes=None) -> dict:
        base['state'] = state
        base['label'] = STATE_LABELS[state]
        base['reasons'] = list(reasons)
        base['notes'] = alias_notes + list(notes or [])
        return base

    if problems:
        return finish(UNKNOWN, problems)
    if presence_unknown:
        return finish(UNKNOWN, [f'无法确定 {p} 是否存在' for p in presence_unknown])

    if preload_other:
        return finish(CONFLICT, [
            f'{PRELOAD_PATH} 含其它条目：{", ".join(preload_other)}'
            '（安装器会整行覆盖该文件，先人工确认）'])
    conflict_files = legacy + unexpected
    if conflict_files:
        return finish(CONFLICT, [f'发现旧插件文件或未预期文件：{", ".join(conflict_files)}'])

    present_list = [path for path in TARGET_PATHS if present.get(path)]
    missing_list = [path for path in TARGET_PATHS if not present.get(path)]

    backup_notes = []
    if backup_names:
        if len(present_list) == len(TARGET_PATHS):
            backup_notes.append(
                '存在安装器升级时自动保留的备份（卸载时会一并清理）：' + ', '.join(backup_names))
        else:
            return finish(CONFLICT, [f'发现旧插件备份文件：{", ".join(backup_names)}'])

    if len(present_list) == len(TARGET_PATHS):
        if not preload_hook:
            return finish(PARTIAL, [
                '三个目标文件都存在，但 /etc/ld.so.preload 没有指向 /etc/a6400-autoexec.so'],
                backup_notes)
        if not hashes.get(BOOTSTRAP_PATH) or not hashes.get(BOOT_TAR_PATH):
            return finish(UNKNOWN, ['目标文件存在，但 SHA256 段没有给出 autoexec.sh 或 boot tar 的哈希'])
        mismatch = []
        if hashes[BOOTSTRAP_PATH] != BOOTSTRAP_SHA256:
            mismatch.append(f'{BOOTSTRAP_PATH} 的哈希与当前 T09 包不一致')
        if hashes[BOOT_TAR_PATH] != BOOT_TAR_SHA256:
            mismatch.append(f'{BOOT_TAR_PATH} 的哈希与当前 T09 包不一致')
        if mismatch:
            return finish(OTHER, mismatch, backup_notes)
        notes = list(backup_notes)
        if runtime_logs:
            notes.append(f'存在运行日志（已安装状态下允许）：{", ".join(runtime_logs)}')
        return finish(CURRENT, [
            '/etc/ld.so.preload 指向 /etc/a6400-autoexec.so',
            '三个目标文件齐全，autoexec.sh 与 boot tar 的哈希与当前 T09 包一致'], notes)

    if not present_list:
        if preload_hook:
            return finish(PARTIAL, [
                '/etc/ld.so.preload 仍指向 /etc/a6400-autoexec.so，但三个目标文件都不存在'])
        if runtime_logs:
            return finish(CONFLICT, [f'未安装但残留运行日志：{", ".join(runtime_logs)}'])
        return finish(STOCK, [
            '/etc/ld.so.preload 为空或不存在',
            '三个目标文件均不存在',
            '未发现旧插件文件或未预期文件'])

    return finish(PARTIAL, [
        f'只有部分目标文件存在：存在 {", ".join(present_list)}；缺失 {", ".join(missing_list)}'])


def summary_text(classification: dict) -> str:
    """Multi-line Chinese summary; tolerant of a minimal {state,label,reasons} dict."""
    if not isinstance(classification, dict):
        return f'机身状态：{STATE_LABELS[UNKNOWN]}'
    state = classification.get('state', UNKNOWN)
    label = classification.get('label') or STATE_LABELS.get(state, str(state))
    lines = [f'机身状态：{label}']
    for reason in classification.get('reasons') or []:
        lines.append(f'· {reason}')
    for note in classification.get('notes') or []:
        lines.append(f'· {note}')
    return '\n'.join(lines)
