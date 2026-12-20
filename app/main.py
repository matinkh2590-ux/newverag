from __future__ import annotations

from pathlib import Path

import webview

from app.infrastructure.desktop_api import DesktopApi


PROJECT_ROOT = Path(__file__).resolve().parents[1]
ENTRY_POINT = PROJECT_ROOT / "index.html"


def main() -> None:
    if not ENTRY_POINT.is_file():
        raise FileNotFoundError(f"UI entry point not found: {ENTRY_POINT}")

    api = DesktopApi()
    window = webview.create_window(
        title="وراگ بیزینس",
        url=ENTRY_POINT.as_uri(),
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
