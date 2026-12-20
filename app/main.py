from __future__ import annotations

from pathlib import Path

import webview


PROJECT_ROOT = Path(__file__).resolve().parents[1]
ENTRY_POINT = PROJECT_ROOT / "index.html"


def main() -> None:
    if not ENTRY_POINT.is_file():
        raise FileNotFoundError(f"UI entry point not found: {ENTRY_POINT}")

    webview.create_window(
        title="وراگ بیزینس",
        url=ENTRY_POINT.as_uri(),
        width=1440,
        height=920,
        min_size=(1024, 700),
        text_select=True,
    )
    webview.start()


if __name__ == "__main__":
    main()
