"""The force-rollback lane: two bytes, one write, and the gate around it."""
import io
import struct
import tempfile
import unittest
from pathlib import Path

from r4atool import firmware_reset, usbdev

DAT4 = firmware_reset.DAT4
V111 = firmware_reset.V111
V110 = firmware_reset.V110
IDENTITY = dict(model='ILCE-7RM4A', firmware='1.11', serial_sha256='a' * 64)


class FakeFileCamera:
    """Only the two FileControl calls this module makes."""

    def __init__(self, value: bytes = V111, scripted_reads=None):
        self.files = {DAT4: bytes(value)}
        self.writes = []
        self.reads = []
        self.scripted_reads = list(scripted_reads or [])

    def readFile(self, path, sink):
        self.reads.append(path)
        if self.scripted_reads:
            sink.write(self.scripted_reads.pop(0))
            return
        if path not in self.files:
            raise IOError(f'no such file: {path}')
        sink.write(self.files[path])

    def writeFile(self, path, data):
        self.writes.append((path, bytes(data)))
        self.files[path] = bytes(data)


class FakeTransport:
    def __init__(self):
        self.sent = []

    def sendSenserPacket(self, function, data, oData=None):
        if oData is not None:
            oData.write(b'\x11\x01')
        self.sent.append((function, data))
        return 0, b''


def file_packet(command: int, name: str, body: bytes = b'') -> bytes:
    raw = name.encode('latin1')
    return struct.pack('<hh', command, len(raw)) + raw + body


class TestEncoding(unittest.TestCase):
    def test_the_supported_versions_are_named(self):
        self.assertEqual(firmware_reset.describe(V111), '1.11')
        self.assertEqual(firmware_reset.describe(V110), '1.10')
        self.assertEqual(firmware_reset.describe(firmware_reset.V112), '1.12')
        self.assertEqual(firmware_reset.describe(firmware_reset.V113), '1.13')

    def test_an_unknown_value_is_shown_as_its_hex(self):
        self.assertEqual(firmware_reset.describe(b'\x99\x09'), '0999')

    def test_a_wrong_length_is_not_guessed(self):
        self.assertIn('长度异常', firmware_reset.describe(b'\x00'))

    def test_the_two_byte_constants_are_little_endian_bcd(self):
        self.assertEqual(V111, b'\x11\x01')
        self.assertEqual(firmware_reset.V112, b'\x12\x01')
        self.assertEqual(firmware_reset.V113, b'\x13\x01')
        self.assertEqual(V110, b'\x10\x01')

    def test_button_gating_helpers(self):
        for version in (V111, firmware_reset.V112, firmware_reset.V113):
            self.assertTrue(firmware_reset.can_open_gate(version), version)
            self.assertFalse(firmware_reset.can_close_gate(version), version)
        self.assertFalse(firmware_reset.can_open_gate(V110))
        self.assertTrue(firmware_reset.can_close_gate(V110))
        self.assertFalse(firmware_reset.can_open_gate(b'\x00\x07'))
        self.assertFalse(firmware_reset.can_close_gate(b'\x00\x07'))
        self.assertFalse(firmware_reset.can_open_gate(None))
        self.assertFalse(firmware_reset.can_close_gate(None))


class TestRelaxedIdentity(unittest.TestCase):
    def test_a_body_reporting_110_still_connects(self):
        firmware_reset.check_identity(dict(IDENTITY, firmware='1.10'))

    def test_a_body_reporting_112_or_113_connects(self):
        for firmware in ('1.12', '1.13'):
            firmware_reset.check_identity(dict(IDENTITY, firmware=firmware))

    def test_another_model_is_still_refused(self):
        with self.assertRaises(ValueError):
            firmware_reset.check_identity(dict(IDENTITY, model='ILCE-7RM4'))

    def test_a_missing_fingerprint_is_still_refused(self):
        with self.assertRaises(ValueError):
            firmware_reset.check_identity(dict(IDENTITY, serial_sha256=''))

    def test_the_strict_gate_is_untouched(self):
        with self.assertRaises(ValueError):
            usbdev.check_identity(dict(IDENTITY, firmware='1.10'))


class TestGuard(unittest.TestCase):
    def setUp(self):
        self.transport = FakeTransport()
        self.guard = firmware_reset.Dat4Guard(self.transport, allow_write=True)

    def test_read_of_dat4_is_allowed(self):
        self.guard.sendSenserPacket(firmware_reset.PFUNC_FILE_CONTROL, file_packet(2, DAT4))
        self.assertEqual(len(self.transport.sent), 1)

    def test_read_of_companion_is_allowed(self):
        self.guard.sendSenserPacket(firmware_reset.PFUNC_FILE_CONTROL,
                                    file_packet(2, '/setting/updater/COMP'))

    def test_read_outside_the_allowlist_is_refused(self):
        with self.assertRaises(ValueError):
            self.guard.sendSenserPacket(firmware_reset.PFUNC_FILE_CONTROL,
                                        file_packet(2, '/dev/nflasha15'))

    def test_parameter_traffic_is_refused(self):
        with self.assertRaises(ValueError):
            self.guard.sendSenserPacket(0x40, struct.pack('<HH', 0x603, 1) + b'\x00' * 4)

    def test_write_without_arming_is_refused(self):
        with self.assertRaises(ValueError):
            self.guard.sendSenserPacket(firmware_reset.PFUNC_FILE_CONTROL,
                                        file_packet(1, DAT4, V110))

    def test_write_of_a_different_value_is_refused(self):
        self.guard.arm(V110)
        with self.assertRaises(ValueError):
            self.guard.sendSenserPacket(firmware_reset.PFUNC_FILE_CONTROL,
                                        file_packet(1, DAT4, b'\x00\x07'))

    def test_write_of_the_wrong_length_is_refused(self):
        self.guard.arm(V110)
        with self.assertRaises(ValueError):
            self.guard.sendSenserPacket(firmware_reset.PFUNC_FILE_CONTROL,
                                        file_packet(1, DAT4, b'\x10'))

    def test_write_to_another_path_is_refused(self):
        self.guard.arm(V110)
        with self.assertRaises(ValueError):
            self.guard.sendSenserPacket(firmware_reset.PFUNC_FILE_CONTROL,
                                        file_packet(1, '/setting/Backup.bin', V110))

    def test_exactly_one_write_per_session(self):
        self.guard.arm(V110)
        self.guard.sendSenserPacket(firmware_reset.PFUNC_FILE_CONTROL, file_packet(1, DAT4, V110))
        with self.assertRaises(ValueError):
            self.guard.sendSenserPacket(firmware_reset.PFUNC_FILE_CONTROL, file_packet(1, DAT4, V110))

    def test_the_sink_travels_through(self):
        sink = io.BytesIO()
        self.guard.sendSenserPacket(firmware_reset.PFUNC_FILE_CONTROL,
                                    file_packet(2, DAT4), sink)
        self.assertEqual(sink.getvalue(), V111)


class TestTransactions(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)

    def tearDown(self):
        self._tmp.cleanup()

    def _guard(self, camera, allow_write=True):
        return firmware_reset.Dat4Guard(camera, allow_write=allow_write)

    def test_status_reads_and_writes_nothing(self):
        camera = FakeFileCamera(V111)
        session = firmware_reset.status(camera, IDENTITY, self.root)
        self.assertEqual(camera.writes, [])
        self.assertEqual(session.state, 'READ_ONLY_COMPLETE')
        self.assertEqual(session.payload['version'], '1.11')

    def test_open_gate_writes_110(self):
        camera = FakeFileCamera(V111)
        session = firmware_reset.open_gate(camera, self._guard(camera), IDENTITY, self.root)
        self.assertEqual(camera.writes, [(DAT4, V110)])
        self.assertEqual(session.state, 'WRITE_VERIFIED')
        self.assertEqual(session.journal['readback'], V110.hex())

    def test_open_gate_writes_110_from_112_and_113(self):
        for version, label in ((firmware_reset.V112, '1.12'),
                               (firmware_reset.V113, '1.13')):
            camera = FakeFileCamera(version)
            session = firmware_reset.open_gate(camera, self._guard(camera), IDENTITY, self.root)
            self.assertEqual(camera.writes, [(DAT4, V110)], label)
            self.assertEqual(session.state, 'WRITE_VERIFIED', label)
            self.assertEqual(session.payload['version'], label)
            self.assertEqual(session.payload['target_version'], '1.10')

    def test_open_gate_records_the_original_bytes_before_writing(self):
        camera = FakeFileCamera(V111)
        session = firmware_reset.open_gate(camera, self._guard(camera), IDENTITY, self.root)
        saved = (session.directory / 'Backup-original.bin').read_bytes()
        self.assertEqual(saved, V111)
        self.assertEqual(session.payload['dat4'], V111.hex())

    def test_open_gate_is_a_no_op_when_already_open(self):
        camera = FakeFileCamera(V110)
        session = firmware_reset.open_gate(camera, self._guard(camera), IDENTITY, self.root)
        self.assertEqual(camera.writes, [])
        self.assertEqual(session.state, 'ALREADY_AT_TARGET_NO_WRITE')

    def test_open_gate_refuses_an_unexpected_value(self):
        camera = FakeFileCamera(b'\x00\x07')
        with self.assertRaises(ValueError):
            firmware_reset.open_gate(camera, self._guard(camera), IDENTITY, self.root)
        self.assertEqual(camera.writes, [])

    def test_close_gate_writes_111(self):
        camera = FakeFileCamera(V110)
        session = firmware_reset.close_gate(camera, self._guard(camera), IDENTITY, self.root)
        self.assertEqual(camera.writes, [(DAT4, V111)])
        self.assertEqual(session.state, 'WRITE_VERIFIED')

    def test_close_gate_refuses_112_and_113(self):
        for version in (firmware_reset.V112, firmware_reset.V113):
            camera = FakeFileCamera(version)
            with self.assertRaises(ValueError):
                firmware_reset.close_gate(camera, self._guard(camera), IDENTITY, self.root)
            self.assertEqual(camera.writes, [])

    def test_a_readback_that_disagrees_fails_the_transaction(self):
        camera = FakeFileCamera(V111, scripted_reads=[V111, V111, b'\x00\x07'])
        with self.assertRaises(ValueError) as ctx:
            firmware_reset.open_gate(camera, self._guard(camera), IDENTITY, self.root)
        self.assertIn('回读', str(ctx.exception))
        self.assertEqual(camera.writes, [(DAT4, V110)])

    def test_a_value_that_moved_after_the_snapshot_stops_the_write(self):
        camera = FakeFileCamera(V111, scripted_reads=[V111, b'\x00\x04'])
        with self.assertRaises(ValueError):
            firmware_reset.open_gate(camera, self._guard(camera), IDENTITY, self.root)
        self.assertEqual(camera.writes, [])

    def test_the_write_guard_must_be_the_dat4_one(self):
        camera = FakeFileCamera(V111)
        with self.assertRaises(ValueError):
            firmware_reset.open_gate(camera, object(), IDENTITY, self.root)
        self.assertEqual(camera.writes, [])


class TestReceiptAt110(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)

    def tearDown(self):
        self._tmp.cleanup()

    def test_a_110_receipt_is_skipped_by_the_strict_path(self):
        usbdev.save_receipt(dict(IDENTITY, firmware='1.10'), {'bus': 1, 'ports': [2]},
                            root=self.root)
        with self.assertRaises(ValueError):
            usbdev.load_current_receipt(root=self.root)

    def test_the_same_receipt_is_usable_by_the_rollback_tab(self):
        usbdev.save_receipt(dict(IDENTITY, firmware='1.10'), {'bus': 1, 'ports': [2]},
                            root=self.root)
        path = usbdev.load_current_receipt(root=self.root,
                                           identity_check=firmware_reset.check_identity)
        self.assertIsNotNone(path)

    def test_112_and_113_receipts_are_usable_by_the_rollback_tab(self):
        for firmware in ('1.12', '1.13'):
            with tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                usbdev.save_receipt(dict(IDENTITY, firmware=firmware), {'bus': 1, 'ports': [2]},
                                    root=root)
                with self.assertRaises(ValueError):
                    usbdev.load_current_receipt(root=root)
                path = usbdev.load_current_receipt(
                    root=root, identity_check=firmware_reset.check_identity)
                self.assertIsNotNone(path, firmware)


if __name__ == '__main__':
    unittest.main()
