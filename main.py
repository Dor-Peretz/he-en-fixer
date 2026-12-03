"""HE↔EN Fixer — local wrong-keyboard-layout corrector."""

from __future__ import annotations

import sys


def main() -> int:
    if "--setup" in sys.argv or "--install" in sys.argv:
        from he_en_fixer.installer_gui import run_installer

        return run_installer()
    if "--settings" in sys.argv:
        from he_en_fixer.settings_gui import run_settings

        return run_settings()
    if "--uninstall" in sys.argv:
        from he_en_fixer.install import uninstall

        uninstall()
        return 0
    if sys.platform not in {"win32", "darwin"}:
        print("he-en-fixer supports Windows and macOS.")
        return 1
    from he_en_fixer.config import load_settings
    from he_en_fixer.tray import TrayApp

    settings = load_settings()
    _request_macos_permissions()
    TrayApp(settings).run()
    return 0


def _request_macos_permissions() -> None:
    """Ask macOS for the access the fixer needs, showing the system prompt if missing.

    Listening lets the app see what was typed. Posting events (Accessibility) is
    what lets it erase and retype the word; without it macOS silently drops the
    keystrokes and only the layout switch is visible.
    """
    if sys.platform != "darwin":
        return
    try:
        import ApplicationServices as AS
        import Quartz

        if not Quartz.CGPreflightListenEventAccess():
            Quartz.CGRequestListenEventAccess()
        if not AS.AXIsProcessTrusted():
            AS.AXIsProcessTrustedWithOptions({AS.kAXTrustedCheckOptionPrompt: True})
    except Exception:
        return


if __name__ == "__main__":
    raise SystemExit(main())
