from __future__ import annotations

from pathlib import Path
import sys

import webview

from app.infrastructure.desktop_api import DesktopApi


# PyInstaller stores bundled resources under sys._MEIPASS (the _internal
# directory in an onedir build). When running from source, use the project root.
PROJECT_ROOT = Path(
    getattr(sys, "_MEIPASS", Path(__file__).resolve().parents[1])
)
ENTRY_POINT = PROJECT_ROOT / "index.html"
ONBOARDING_ENTRY = PROJECT_ROOT / "screens" / "onboarding-setup" / "FirstLaunchSetup.html"


def main() -> None:
    api = DesktopApi()
    entry_point = ENTRY_POINT if api.is_setup_complete() else ONBOARDING_ENTRY
    if not entry_point.is_file():
        raise FileNotFoundError(f"UI entry point not found: {entry_point}")

    window = webview.create_window(
        title="وراگ بیزینس",
        url=entry_point.as_uri(),
        width=1440,
        height=920,
        min_size=(1024, 700),
        text_select=True,
        js_api=api,
    )
    api.set_window(window)
    try:
        webview.start()
    finally:
        api.stop_mobile_scan_session()


if __name__ == "__main__":
    main()
