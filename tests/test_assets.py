"""The frozen T09 files must match the pins before anything runs."""
import hashlib
import json
import shutil
import tarfile
import tempfile
import unittest
from pathlib import Path

from r4atool import t09_deploy as deploy

ROOT = deploy.resource_root()


class TestBundledAssets(unittest.TestCase):
    def test_resource_root_points_at_the_bundled_package(self):
        self.assertTrue((ROOT / deploy.INSTALLER_NAME).is_file())
        self.assertTrue((ROOT / deploy.ASSETS_META).is_file())

    def test_verify_assets_passes_on_the_bundled_package(self):
        summary = deploy.verify_assets()
        self.assertEqual(summary['package_id'], deploy.PACKAGE_ID)
        self.assertEqual(summary['files'], len(deploy.FILE_PINS))
        self.assertEqual(summary['artifacts'], len(deploy.ARTIFACT_PINS))
        self.assertEqual(summary['installer_sha256'], deploy.FILE_PINS[deploy.INSTALLER_NAME][1])
        self.assertEqual(summary['component_sha256'], deploy.COMPONENT_SHA256)
        self.assertEqual(summary['guard_sha256'], deploy.GUARD_SHA256)
        self.assertEqual(summary['addon_sha256'], deploy.ADDON_SHA256)
        self.assertEqual(summary['bootstrap_sha256'], deploy.BOOTSTRAP_SHA256)
        self.assertEqual(summary['boot_tar_sha256'], deploy.BOOT_TAR_SHA256)

    def test_assets_json_agrees_with_the_frozen_pins(self):
        meta = json.loads((ROOT / deploy.ASSETS_META).read_text(encoding='utf-8'))
        self.assertEqual(meta['package_id'], deploy.PACKAGE_ID)
        self.assertEqual(meta['edition'], deploy.EDITION)
        self.assertEqual(meta['version'], deploy.PACKAGE_VERSION)
        self.assertEqual(meta['target'], deploy.TARGET)
        self.assertEqual(meta['installer_revision'], deploy.INSTALLER_REVISION)
        self.assertEqual(set(meta['files']), set(deploy.FILE_PINS))
        for name, (size, sha) in deploy.FILE_PINS.items():
            path = ROOT / name
            data = path.read_bytes()
            self.assertEqual(len(data), size, name)
            self.assertEqual(hashlib.sha256(data).hexdigest(), sha, name)
            self.assertEqual(meta['files'][name]['bytes'], size)
            self.assertEqual(meta['files'][name]['sha256'], sha)

    def test_manifest_agrees_with_the_frozen_pins(self):
        manifest = json.loads((ROOT / deploy.MANIFEST_REL).read_text(encoding='utf-8'))
        self.assertEqual(manifest['package_id'], deploy.PACKAGE_ID)
        self.assertEqual(manifest['edition'], deploy.EDITION)
        self.assertEqual(manifest['target_firmware'], deploy.TARGET)
        self.assertEqual(manifest['bootstrap_sha256'], deploy.BOOTSTRAP_SHA256)
        self.assertEqual(manifest['boot_tar_sha256'], deploy.BOOT_TAR_SHA256)
        self.assertEqual(manifest['boot_tar_bytes'], deploy.BOOT_TAR_BYTES)
        self.assertEqual(manifest['extra_persistent_files'], [])
        artifacts = {a['dest']: a for a in manifest['artifacts']}
        self.assertEqual(set(artifacts), set(deploy.ARTIFACT_PINS))
        for dest, (size, sha) in deploy.ARTIFACT_PINS.items():
            self.assertEqual(artifacts[dest]['size'], size)
            self.assertEqual(artifacts[dest]['sha256'], sha)

    def test_boot_tar_members_agree_with_the_manifest(self):
        with tarfile.open(ROOT / deploy.BOOT_TAR_REL, 'r:*') as archive:
            members = {m.name: m for m in archive.getmembers() if m.isfile()}
            self.assertEqual(set(members), set(deploy.ARTIFACT_PINS))
            for dest, (size, sha) in deploy.ARTIFACT_PINS.items():
                data = archive.extractfile(members[dest]).read()
                self.assertEqual(len(data), size)
                self.assertEqual(hashlib.sha256(data).hexdigest(), sha)


class TestTamperedAssets(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name) / 't09'
        shutil.copytree(ROOT, self.root)

    def tearDown(self):
        self._tmp.cleanup()

    def test_a_changed_file_fails_verification(self):
        target = self.root / 'hook-stub.bin'
        target.write_bytes(target.read_bytes() + b'\x00')
        with self.assertRaises(ValueError) as ctx:
            deploy.verify_assets(self.root)
        self.assertIn('内置 T09 资源校验失败', str(ctx.exception))

    def test_a_missing_file_fails_verification(self):
        (self.root / 'libusb0.dll').unlink()
        with self.assertRaises(ValueError) as ctx:
            deploy.verify_assets(self.root)
        self.assertIn('libusb0.dll', str(ctx.exception))

    def test_a_changed_assets_json_fails_verification(self):
        path = self.root / deploy.ASSETS_META
        meta = json.loads(path.read_text(encoding='utf-8'))
        meta['package_id'] = '0000000000000000'
        path.write_text(json.dumps(meta), encoding='utf-8')
        with self.assertRaises(ValueError) as ctx:
            deploy.verify_assets(self.root)
        self.assertIn('package_id', str(ctx.exception))

    def test_a_changed_tar_member_fails_verification(self):
        # Rebuild the tar with one member changed but leave manifest.json alone.
        tar_path = self.root / deploy.BOOT_TAR_REL
        with tarfile.open(tar_path, 'r:*') as archive:
            members = [(m, archive.extractfile(m).read()) for m in archive.getmembers() if m.isfile()]
        with tarfile.open(tar_path, 'w') as archive:
            for member, data in members:
                if member.name == 'runtime-start.sh':
                    data = data + b'\n# changed\n'
                member.size = len(data)
                import io
                archive.addfile(member, io.BytesIO(data))
        with self.assertRaises(ValueError) as ctx:
            deploy.verify_assets(self.root)
        self.assertIn('a6400-film-boot-v15.tar', str(ctx.exception))
        self.assertIn('SHA256', str(ctx.exception))

    def test_a_missing_assets_json_fails_verification(self):
        (self.root / deploy.ASSETS_META).unlink()
        with self.assertRaises(ValueError) as ctx:
            deploy.verify_assets(self.root)
        self.assertIn('内置 T09 资源校验失败', str(ctx.exception))


if __name__ == '__main__':
    unittest.main()
