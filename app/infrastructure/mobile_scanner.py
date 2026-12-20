from __future__ import annotations

import base64
import io
import json
import secrets
import socket
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

import qrcode


class MobileScannerError(RuntimeError):
    pass


class MobileScannerServer:
    """One-use, short-lived barcode upload endpoint on the local Wi-Fi network."""

    def __init__(self, host: str = "0.0.0.0", advertised_host: str | None = None) -> None:
        self.host = host
        self.advertised_host = advertised_host
        self.server: ThreadingHTTPServer | None = None
        self.thread: threading.Thread | None = None
        self.lock = threading.Lock()
        self.token: str | None = None
        self.expires_at = 0.0
        self.result: str | None = None
        self.used = False

    @staticmethod
    def _local_ip() -> str:
        probe = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            probe.connect(("192.0.2.1", 80))
            address = probe.getsockname()[0]
            if address and not address.startswith("127."):
                return address
        except OSError:
            pass
        finally:
            probe.close()
        raise MobileScannerError("آدرس شبکه محلی پیدا نشد؛ اتصال Wi-Fi را بررسی کنید.")

    def _make_handler(self):
        owner = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, format: str, *args) -> None:
                return

            def _send(self, status: int, content_type: str, body: bytes) -> None:
                self.send_response(status)
                self.send_header("Content-Type", content_type)
                self.send_header("Cache-Control", "no-store")
                self.send_header("X-Content-Type-Options", "nosniff")
                self.send_header("Content-Length", str(len(body)))
                self.send_header("Content-Security-Policy", "default-src 'self'; img-src 'self' data: blob:; script-src 'self'; style-src 'self' 'unsafe-inline'; connect-src 'self'; base-uri 'none'; frame-ancestors 'none'")
                self.end_headers()
                self.wfile.write(body)

            def do_GET(self) -> None:
                path = urlparse(self.path).path
                with owner.lock:
                    valid = owner.token is not None and time.time() < owner.expires_at
                    token = owner.token
                if path.startswith("/scan/"):
                    supplied = path.removeprefix("/scan/")
                    if not valid or not secrets.compare_digest(supplied, token or ""):
                        self._send(410, "text/plain; charset=utf-8", "نشست اسکن منقضی شده است.".encode())
                        return
                    page = owner._page(supplied).encode("utf-8")
                    self._send(200, "text/html; charset=utf-8", page)
                    return
                if path == "/mobile-scanner.bundle.js":
                    bundle = Path(__file__).resolve().parents[2] / "assets" / "js" / "mobile-scanner.bundle.js"
                    if not bundle.is_file():
                        self._send(503, "text/plain; charset=utf-8", "اسکنر موبایل هنوز ساخته نشده است.".encode())
                        return
                    self._send(200, "text/javascript; charset=utf-8", bundle.read_bytes())
                    return
                self._send(404, "text/plain; charset=utf-8", b"Not found")

            def do_POST(self) -> None:
                path = urlparse(self.path).path
                if not path.startswith("/api/scan/"):
                    self._send(404, "application/json", b'{"ok":false}')
                    return
                supplied = path.removeprefix("/api/scan/")
                with owner.lock:
                    valid = (
                        owner.token is not None
                        and not owner.used
                        and time.time() < owner.expires_at
                        and secrets.compare_digest(supplied, owner.token)
                    )
                if not valid:
                    self._send(410, "application/json; charset=utf-8", b'{"ok":false,"error":"session_expired"}')
                    return
                try:
                    length = int(self.headers.get("Content-Length", "0"))
                    if length <= 0 or length > 4096:
                        raise ValueError("invalid payload size")
                    payload = json.loads(self.rfile.read(length).decode("utf-8"))
                    code = payload.get("barcode")
                    if not isinstance(code, str) or not code.strip() or len(code.strip()) > 128:
                        raise ValueError("invalid barcode")
                    code = code.strip()
                    if any(ord(ch) < 32 for ch in code):
                        raise ValueError("invalid barcode characters")
                except (ValueError, UnicodeDecodeError, json.JSONDecodeError):
                    self._send(400, "application/json; charset=utf-8", b'{"ok":false,"error":"invalid_payload"}')
                    return
                with owner.lock:
                    if owner.used or owner.token != supplied or time.time() >= owner.expires_at:
                        self._send(410, "application/json; charset=utf-8", b'{"ok":false,"error":"session_expired"}')
                        return
                    owner.result = code
                    owner.used = True
                self._send(200, "application/json; charset=utf-8", b'{"ok":true}')

        return Handler

    @staticmethod
    def _page(token: str) -> str:
        return f"""<!doctype html>
<html lang="fa" dir="rtl">
<head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="color-scheme" content="dark light"><title>اسکن بارکد وراگ</title>
<style>
*{{box-sizing:border-box}}body{{margin:0;padding:24px;font-family:Tahoma,Arial,sans-serif;background:#101827;color:#f8fafc;min-height:100vh;display:flex;justify-content:center;align-items:center}}
main{{width:min(100%,440px);display:flex;flex-direction:column;gap:18px;background:#1e293b;border:1px solid #475569;border-radius:20px;padding:24px;box-shadow:0 20px 60px #0005}}
h1{{font-size:22px;margin:0}}p{{line-height:1.9;color:#cbd5e1;margin:0}}button{{border:0;border-radius:12px;padding:16px;background:#0e7490;color:white;font-size:16px;font-weight:bold}}input{{font-size:16px}}#status{{padding:12px;border-radius:10px;background:#334155;min-height:48px}}#code{{font-family:monospace;direction:ltr;text-align:center;font-size:20px;word-break:break-all}}
</style></head>
<body><main data-token="{token}">
<h1>اسکن بارکد وراگ</h1>
<p>برای فعال‌کردن دوربین، دکمه زیر را بزنید و از برچسب کالا عکس بگیرید. کد شناسایی‌شده فقط به نرم‌افزار دسکتاپ همین نشست ارسال می‌شود.</p>
<input id="scan-file" type="file" accept="image/*" capture="environment">
<div id="status" role="status">نشست موقت آماده است؛ اعتبار محدود دارد.</div>
<div id="code"></div>
<script src="/mobile-scanner.bundle.js"></script>
</main></body></html>"""

    def start_session(self, ttl_seconds: int = 180) -> dict[str, str | int]:
        if not 30 <= ttl_seconds <= 600:
            raise MobileScannerError("مدت نشست باید بین ۳۰ تا ۶۰۰ ثانیه باشد.")
        if self.server is None:
            self.server = ThreadingHTTPServer((self.host, 0), self._make_handler())
            self.server.daemon_threads = True
            self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
            self.thread.start()
        address = self.advertised_host or self._local_ip()
        token = secrets.token_urlsafe(32)
        with self.lock:
            self.token = token
            self.expires_at = time.time() + ttl_seconds
            self.result = None
            self.used = False
        url = f"http://{address}:{self.server.server_port}/scan/{token}"
        qr = qrcode.make(url)
        stream = io.BytesIO()
        qr.save(stream, format="PNG")
        qr_data_uri = "data:image/png;base64," + base64.b64encode(stream.getvalue()).decode("ascii")
        return {"token": token, "url": url, "qr_data_uri": qr_data_uri, "expires_in_seconds": ttl_seconds}

    def poll(self, token: str) -> dict[str, str | bool]:
        with self.lock:
            if self.token is None or not isinstance(token, str) or not secrets.compare_digest(token, self.token):
                return {"status": "invalid"}
            if time.time() >= self.expires_at:
                self.token = None
                self.result = None
                return {"status": "expired"}
            if self.result is not None:
                code = self.result
                self.token = None
                self.result = None
                return {"status": "received", "barcode": code}
            return {"status": "pending"}

    def stop(self) -> None:
        if self.server is not None:
            self.server.shutdown()
            self.server.server_close()
            self.server = None
            self.thread = None
        with self.lock:
            self.token = None
            self.result = None
            self.used = True
