import unittest

from r4atool import errors
from r4atool import t06r1_deploy as deploy


def _result(action, rc, output, ok=False, timed_out=False):
    return deploy.InstallerResult(
        action=action, exit_code=rc, output=output, markers=deploy._markers(output),
        ok=ok, timed_out=timed_out)


class TestFailureHints(unittest.TestCase):
    def test_asset_verification_failure_hits_its_hint(self):
        text = errors.user_message(ValueError('内置 T06R1 资源校验失败：hook-stub.bin 大小不符'))
        self.assertIn('重新下载', text)

    def test_smoke_failure_hits_its_hint(self):
        error = deploy.failure_error(_result('smoke', 1, 'something broke'))
        text = errors.user_message(error)
        self.assertIn('安装器离线冒烟测试失败', str(error))
        self.assertIn('离线冒烟测试', text)
        self.assertIn('重新下载', text)

    def test_connected_deploy_failure_hits_the_do_not_retry_hint(self):
        output = ('uploading...\n'
                  '\n[!] 已連線相機，但部署過程發生錯誤：AK patch rejected: checksum\n')
        error = deploy.failure_error(_result('deploy', 2, output))
        text = errors.user_message(error)
        self.assertIn('不要重复安装', text)
        self.assertIn('InstallerError', text)

    def test_not_connected_failure_hits_the_connection_hint(self):
        output = ('\n[!] 尚未完成連線：相機未進入 Mass Storage / Service 模式，'
                  '或 Windows 驅動不是 libusb-win32。\n原始錯誤：RuntimeError: no camera\n')
        error = deploy.failure_error(_result('diag', 1, output))
        text = errors.user_message(error)
        self.assertIn('没有连上相机', text)
        self.assertIn('大容量存储', text)

    def test_ak_identity_mismatch_hits_its_hint(self):
        output = 'RuntimeError: original libAK8975 identity mismatch: expected 45428 bytes\n'
        error = deploy.failure_error(_result('deploy', 2, output))
        text = errors.user_message(error)
        self.assertIn('libAK8975', text)
        self.assertIn('没有被写入', text)

    def test_timeout_text_hits_the_timeout_hint(self):
        output = 'Operation timed out while waiting for camera\n'
        error = deploy.failure_error(_result('diag', 1, output))
        text = errors.user_message(error)
        self.assertIn('等待相机连接超时', text)

    def test_unknown_failure_keeps_the_technical_detail(self):
        error = deploy.failure_error(_result('deploy', 3, 'totally new failure'))
        text = errors.user_message(error)
        self.assertIn('遇到未预期的问题', text)
        self.assertIn('InstallerError:', text)
        self.assertIn('totally new failure', text)

    def test_failure_message_mentions_exit_code_and_timeout(self):
        error = deploy.failure_error(_result('deploy', 2, 'oops', timed_out=True))
        message = str(error)
        self.assertIn('退出码 2', message)
        self.assertIn('超时', message)
        self.assertIsNotNone(error.result)


if __name__ == '__main__':
    unittest.main()
