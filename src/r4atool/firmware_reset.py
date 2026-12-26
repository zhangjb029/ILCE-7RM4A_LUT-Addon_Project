"""Force rollback: open the updater's version gate, then let Sony close it.

`/setting/updater/dat4` is a two-byte little-endian BCD record on nflasha2. It
is the value the body itself reports as "firmware version" — not a copy, the
source. The official updater refuses a package unless the body's version is
lower than the package's, so writing 1.10 there makes the stock 1.11 package
installable again — on a body reporting 1.11, 1.12 or 1.13 (on 1.12/1.13 that
downgrades it to 1.11). That reinstall replaces nflasha15/3/5/7 with factory code,
which is the only way to undo a partition-level change (the T09 overlay, its
Addon and any saved look table) without shipping an image.

Evidence levels for ILCE-7RM4A, kept separate on purpose:

* Static + offline dump: the FW 1.11 eMMC dump shows nflasha2
  `/updater/dat4 = 0x0111` (bytes `11 01`). The ILCE-7RM4A 1.13 `/usr/bin/up.sh`
  is byte-identical to the ILCE-9 6.00 one, `ud_datcnv.elf` is the same source,
  `libupdaterufp.so` references the same path, and nflasha2 is the same 20 MiB
  geometry. So the gate mechanism is the same code on both bodies.
* Verified on ILCE-9 hardware (2026-10-25 and 2026-11-17): after dat4 was
  written to 5.00 the official 6.00 package re-flashed; the update ran to
  completion and the updater itself wrote dat4 back to 6.00.
* NOT yet verified on ILCE-7RM4A hardware: (1) whether the service-mode
  FileControl channel can read and write dat4 on this body, and (2) whether the
  A7R4A updater writes dat4 back to the package version after a successful
  flash. The UI says so next to the buttons. The write path here is the same
  allowlisted two-byte transaction as on the A9, with the original value
  journaled to disk before the write.
"""
from __future__ import annotations

import io
import struct
from pathlib import Path

from . import journal

DAT4 = '/setting/updater/dat4'
# Read-only neighbours that let a user tell a stale dat4 from a failed one.
READ_EXTRA = frozenset({'/setting/updater/COMP'})
PFUNC_FILE_CONTROL = 0xFF01
FILE_WRITE = 1
FILE_READ = 2

V111 = b'\x11\x01'
V112 = b'\x12\x01'
V113 = b'\x13\x01'
V110 = b'\x10\x01'
LABELS = {V111: '1.11', V112: '1.12', V113: '1.13', V110: '1.10'}
SUPPORTED_MODEL = 'ILCE-7RM4A'
# Bodies reporting 1.11, 1.12 or 1.13 can have their gate opened to 1.10.
# From 1.12/1.13 that same write also lowers the version enough for the stock
# 1.11 package to downgrade the body to 1.11.
OPENABLE = frozenset({V111, V112, V113})
# Closing the gate writes 1.11 back; only meaningful after open_gate (1.10),
# or as a no-op when the body already reports 1.11.
CLOSABLE = frozenset({V110, V111})


def describe(blob: bytes) -> str:
    """`11 01` -> '1.11'. Anything else is shown as the hex it actually is."""
    if len(blob) != 2:
        return f'长度异常（{len(blob)} 字节）'
    value, = struct.unpack('<H', bytes(blob))
    return LABELS.get(bytes(blob), f'{value:04x}')


def can_open_gate(blob: bytes | None) -> bool:
    """True when the 'write 1.10' button applies to this dat4 value."""
    return blob is not None and bytes(blob) in OPENABLE


def can_close_gate(blob: bytes | None) -> bool:
    """True when the 'put 1.11 back' button applies to this dat4 value."""
    return blob is not None and bytes(blob) == V110


def check_identity(identity: dict) -> None:
    """Model and serial only.

    This tab works on bodies reporting 1.11, 1.12 or 1.13 and exists partly to
    get a body reporting 1.10 back to 1.11, so it cannot require 1.11 to
    connect — that would lock the tool out of the very state it creates. The
    model and the serial fingerprint still have to match.
    """
    if identity.get('model') != SUPPORTED_MODEL:
        raise ValueError('Only ILCE-7RM4A is supported')
    serial = identity.get('serial_sha256', '')
    if len(serial) != 64 or any(c not in '0123456789abcdef' for c in serial):
        raise ValueError('Missing camera identity fingerprint')


class Dat4Guard:
    """FileControl only: reads from an allowlist, at most one 2-byte write.

    The write is armed with the exact two bytes the transaction decided on, so
    a sizing or argument bug cannot send a different version than the journal
    recorded.
    """

    def __init__(self, transport, allow_write=False):
        self.transport = transport
        self.allow_write = allow_write
        self.target: bytes | None = None
        self.writes = 0

    def arm(self, target: bytes) -> None:
        if not self.allow_write:
            raise ValueError('写入未解锁')
        if self.target is not None or self.writes:
            raise ValueError('本会话的写入额度已经用过')
        if len(target) != 2:
            raise ValueError('目标值必须恰好 2 字节')
        self.target = bytes(target)

    def sendSenserPacket(self, function, data, oData=None):
        if function == 0x10 and data == struct.pack('<HHB', 0, 0x1f, 0):
            return self.transport.sendSenserPacket(function, data)
        # oData is the sink PMCA hands over for FileControl reads. Dropping it
        # returns a zero-byte file and the caller would read "not 2 bytes".
        if function != PFUNC_FILE_CONTROL:
            raise ValueError('只允许文件控制通道')
        if len(data) < 4:
            raise ValueError('文件控制包长度异常')
        cmd, name_size = struct.unpack_from('<hh', data, 0)
        name = data[4:4 + name_size].rstrip(b'\0').decode('latin1')
        body = data[4 + name_size:]

        if cmd == FILE_READ:
            if name != DAT4 and name not in READ_EXTRA:
                raise ValueError(f'路径不在读取白名单内：{name!r}')
        elif cmd == FILE_WRITE:
            if not self.allow_write:
                raise ValueError('写入未解锁')
            if name != DAT4:
                raise ValueError(f'只允许写 {DAT4}，收到 {name!r}')
            if len(body) != 2:
                raise ValueError(f'写入必须恰好 2 字节，收到 {len(body)}')
            if self.target is None:
                raise ValueError('写入没有武装')
            if body != self.target:
                raise ValueError('写入内容与本次会话声明的目标不一致')
            self.writes += 1
            if self.writes > 1:
                raise ValueError('同一会话拒绝第二次写入')
        else:
            raise ValueError(f'文件控制命令 {cmd} 被拒绝')
        return self.transport.sendSenserPacket(function, data, oData)


def _read(camera, path: str = DAT4) -> bytes:
    buffer = io.BytesIO()
    camera.readFile(path, buffer)
    return buffer.getvalue()


def _require_two_bytes(blob: bytes, where: str) -> bytes:
    if len(blob) != 2:
        raise ValueError(f'{where} 读出 {len(blob)} 字节，不是预期的 2 字节，没有写入')
    return bytes(blob)


def status(camera, identity: dict, root: Path, progress=None) -> journal.Session:
    """Read dat4 and keep the two bytes. Writes nothing."""
    check_identity(identity)
    say = progress or (lambda _message: None)
    say('正在读取相机自报的版本号…')
    blob = _require_two_bytes(_read(camera), DAT4)
    session = journal.create(root, 'firmware_status', dict(
        dat4=blob.hex(), version=describe(blob), camera=dict(identity)), blob)
    session.journal['state'] = 'READ_ONLY_COMPLETE'
    return journal.save(session)


def _perform(camera, guard, identity, root, current: bytes, target: bytes,
             action: str, progress=None) -> journal.Session:
    if not isinstance(guard, Dat4Guard):
        raise ValueError('必须使用 dat4 专用报文白名单')
    say = progress or (lambda _message: None)
    session = journal.create(root, action, dict(
        dat4=current.hex(), version=describe(current),
        target=target.hex(), target_version=describe(target),
        camera=dict(identity)), current)
    session.journal.update(write_attempted=False)
    journal.save(session)
    say(f'日志：{session.directory / "journal.json"}')
    try:
        # The two bytes reached disk before this read, so a value that moved in
        # between is somebody else's change and not ours to overwrite.
        if _read(camera) != current:
            raise ValueError('再次读到的 dat4 与刚才不一致，可能有人在同时改动，已停止')
        if current == target:
            session.journal['state'] = 'ALREADY_AT_TARGET_NO_WRITE'
            return journal.save(session)

        guard.arm(target)
        session.journal.update(state='WRITE_PENDING', write_attempted=True)
        journal.save(session)
        say(f'写入 dat4：{current.hex()} → {target.hex()}（{describe(target)}）')
        camera.writeFile(DAT4, target)

        back = _read(camera)
        ok = back == target
        session.journal.update(
            state='WRITE_VERIFIED' if ok else 'READBACK_MISMATCH',
            readback=back.hex(), readback_version=describe(back))
        journal.save(session)
        if not ok:
            raise ValueError(
                f'写入后回读是 {back.hex()}（{describe(back)}），不是 {target.hex()}，'
                '已停止；请保留会话目录')
        return session
    except BaseException as error:
        session.journal.update(state='FAILED_REVIEW_REQUIRED', error=str(error),
                               error_type=type(error).__name__)
        try:
            journal.save(session)
        except Exception as log_error:
            raise error from log_error
        raise


def open_gate(camera, guard: Dat4Guard, identity: dict, root: Path,
              progress=None) -> journal.Session:
    """Write 1.10 so the stock 1.11 package will install over this body.

    Accepts a body reporting 1.11, 1.12 or 1.13; on 1.12/1.13 the same write
    lets the stock 1.11 package downgrade it to 1.11.
    """
    check_identity(identity)
    current = _require_two_bytes(_read(camera), DAT4)
    if current not in OPENABLE and current != V110:
        raise ValueError(
            f'当前 dat4 是 {current.hex()}（版本 {describe(current)}），'
            '既不是 1.11/1.12/1.13 也不是已打开的 1.10，这个工具不处理这种状态，没有写入')
    return _perform(camera, guard, identity, root, current, V110,
                    'firmware_open_gate', progress)


def close_gate(camera, guard: Dat4Guard, identity: dict, root: Path,
               progress=None) -> journal.Session:
    """Put 1.11 back without running the updater.

    Only for a body that was opened and then not updated, or whose update keeps
    failing. A successful update is expected to write 1.11 itself (verified on
    ILCE-9; not yet observed on ILCE-7RM4A).
    """
    check_identity(identity)
    current = _require_two_bytes(_read(camera), DAT4)
    if current not in CLOSABLE:
        raise ValueError(
            f'当前 dat4 是 {current.hex()}（版本 {describe(current)}），'
            '关闭更新门只处理已打开的 1.10（或本来就在 1.11），没有写入')
    return _perform(camera, guard, identity, root, current, V111,
                    'firmware_close_gate', progress)
