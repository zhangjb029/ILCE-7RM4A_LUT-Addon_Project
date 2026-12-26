"""Frozen-app entry point.

src/r4atool/__main__.py uses a relative import, which is correct for
``python -m r4atool`` but fatal as a PyInstaller script (there is no parent
package there). PyInstaller finds r4atool through pathex, so a plain absolute
import is what the bundle needs.

Set R4ATOOL_SELFCHECK=1 to verify the bundled T09 files, the installer smoke
test, the USB stack and the two-tab window without touching a camera. That is
the only way to catch a packaging mistake (missing exe, missing DLL, missing
tar) before a user hits it.
"""
import os
import sys
from pathlib import Path


def selfcheck() -> int:
    from r4atool import __version__, firmware_reset, journal, t09_deploy, usbdev

    print('version:', __version__)
    print('target: ILCE-7RM4A firmware 1.11 / T09 package', t09_deploy.PACKAGE_ID)
    print('sessions root:', journal.sessions_root())

    try:
        summary = t09_deploy.verify_assets()
    except Exception as error:
        print(f'ASSETS_FAIL: {type(error).__name__}: {error}')
        return 2
    print('assets:', summary['files'], 'files,', summary['bytes'], 'bytes')
    print('installer sha256:', summary['installer_sha256'])
    print('addon sha256:', summary.get('addon_sha256', ''))
    print('package version:', summary['version'])

    try:
        smoke = t09_deploy.run_smoke()
    except Exception as error:
        print(f'SMOKE_FAIL: {type(error).__name__}: {error}')
        return 2
    if not smoke.ok:
        print(f'SMOKE_UNEXPECTED: exit={smoke.exit_code} markers={smoke.markers}')
        return 2
    print('smoke: WIN_ONECLICK_SMOKE_OK')

    try:
        _usb, _util, backend, *_rest = usbdev._load_dependencies()
    except Exception as error:
        print(f'USB_FAIL: {type(error).__name__}: {error}')
        return 4
    print('libusb backend:', backend)

    if (firmware_reset.describe(firmware_reset.V111) != '1.11'
            or firmware_reset.describe(firmware_reset.V112) != '1.12'
            or firmware_reset.describe(firmware_reset.V113) != '1.13'
            or firmware_reset.describe(firmware_reset.V110) != '1.10'
            or not firmware_reset.can_open_gate(firmware_reset.V112)
            or not firmware_reset.can_open_gate(firmware_reset.V113)):
        print('RESET_UNEXPECTED: dat4 encoding')
        return 4
    print('force rollback: dat4 1.11/1.12/1.13 -> 1.10, close -> 1.11')

    # Classifier sanity: an empty report must never look deployable.
    if t09_deploy.classify_diag({})['state'] != t09_deploy.UNKNOWN:
        print('CLASSIFY_UNEXPECTED: empty report')
        return 4
    if t09_deploy.can_deploy(t09_deploy.UNKNOWN):
        print('CLASSIFY_UNEXPECTED: unknown is deployable')
        return 4

    # GUI construction needs a desktop. A CI runner may not have one, so a
    # failure here is fatal only when R4ATOOL_SELFCHECK_GUI=1 (which is what you
    # should set when verifying a build by hand).
    strict_gui = os.environ.get('R4ATOOL_SELFCHECK_GUI') == '1'
    try:
        import tkinter as tk
        from r4atool.gui import App
        root = tk.Tk()
        root.withdraw()
        app = App(root, auto_verify=False)
        root.update()
        tabs = [app.notebook.tab(i, 'text') for i in range(len(app.notebook.tabs()))]
        root.destroy()
    except Exception as error:
        print(f'GUI_FAIL: {type(error).__name__}: {error}')
        return 3 if strict_gui else 0
    print('gui tabs:', tabs)
    if tabs != ['部署 T09', '强制回退']:
        print('GUI_UNEXPECTED: tabs')
        return 3

    print('SELFCHECK_OK')
    return 0


if __name__ == '__main__':
    if os.environ.get('R4ATOOL_SELFCHECK') == '1':
        # A windowed build has no stdout at all — sys.stdout is None and the
        # first print() would raise. Redirect to a file next to the exe so the
        # released windowed binary can still be self-checked.
        if sys.stdout is None:
            sys.stdout = open(Path(sys.executable).parent / 'selfcheck.txt', 'w',
                              encoding='utf-8', buffering=1)
        sys.exit(selfcheck())
    from r4atool.gui import main
    sys.exit(main())
