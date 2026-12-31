from __future__ import annotations

import logging
import os
from logging.handlers import RotatingFileHandler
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


def _configure_logging() -> logging.Logger:
    """Write bounded diagnostic logs outside the install directory."""
    local_app_data = Path(
        os.environ.get("LOCALAPPDATA") or Path.home() / "AppData" / "Local"
    )
    log_dir = local_app_data / "VeragBusiness" / "logs"
    logger = logging.getLogger("verag")
    logger.setLevel(logging.INFO)

    if not logger.handlers:
        try:
            log_dir.mkdir(parents=True, exist_ok=True)
            handler = RotatingFileHandler(
                log_dir / "verag.log",
                maxBytes=2 * 1024 * 1024,
                backupCount=3,
                encoding="utf-8",
            )
            handler.setFormatter(logging.Formatter(
                "%(asctime)s %(levelname)s %(name)s: %(message)s"
            ))
            logger.addHandler(handler)
        except OSError:
            logging.basicConfig(level=logging.INFO)
            logger.warning("Could not create the application log file at %s", log_dir)

    def handle_uncaught_exception(exc_type, exc_value, exc_traceback) -> None:
        logger.critical(
            "Unhandled application exception",
            exc_info=(exc_type, exc_value, exc_traceback),
        )
        sys.__excepthook__(exc_type, exc_value, exc_traceback)

    sys.excepthook = handle_uncaught_exception
    return logger


def main() -> None:
    logger = _configure_logging()
    api: DesktopApi | None = None
    logger.info("Starting Verag Business")
    try:
        api = DesktopApi()
        entry_point = ENTRY_POINT if api.is_setup_complete() else ONBOARDING_ENTRY
        if not entry_point.is_file():
            raise FileNotFoundError(f"UI entry point not found: {entry_point}")

        logger.info("Opening UI entry point: %s", entry_point.name)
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
        window.events.loaded += lambda: logger.info("Desktop WebView content loaded")
        try:
            window.events.closed += lambda: logger.info("Desktop window closed")
        except AttributeError:
            logger.debug("Desktop window closed event is not available in this pywebview backend")
        webview.start()
        logger.info("Desktop WebView event loop ended normally")
    except Exception:
        logger.exception("Fatal desktop startup or runtime error")
        raise
    finally:
        if api is not None:
            try:
                result = api.stop_mobile_scan_session()
                if not result.get("ok"):
                    logger.error("Could not stop the mobile scanner cleanly: %s", result.get("error"))
            except Exception:
                logger.exception("Unexpected error while stopping the mobile scanner")


if __name__ == "__main__":
    main()
