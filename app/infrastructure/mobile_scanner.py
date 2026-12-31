from __future__ import annotations

import base64
import io
import ipaddress
import json
import os
import secrets
import socket
import ssl
import threading
import time
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

import qrcode
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import ExtendedKeyUsageOID, NameOID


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
        self.results: list[str] = []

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
                self.send_header("Referrer-Policy", "no-referrer")
                self.send_header("Permissions-Policy", "camera=(self), microphone=(), geolocation=()")
                self.send_header("Cross-Origin-Resource-Policy", "same-origin")
                self.send_header("Content-Security-Policy", "default-src 'self'; img-src 'self' data: blob:; script-src 'self'; style-src 'self' 'unsafe-inline'; connect-src 'self'; base-uri 'none'; frame-ancestors 'none'; form-action 'none'")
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
                root = Path(__file__).resolve().parents[2]
                if path == "/mobile-scanner.bundle.js":
                    bundle = root / "assets" / "js" / "mobile-scanner.bundle.js"
                    if not bundle.is_file():
                        self._send(503, "text/plain; charset=utf-8", "اسکنر موبایل هنوز ساخته نشده است.".encode())
                        return
                    self._send(200, "text/javascript; charset=utf-8", bundle.read_bytes())
                    return
                if path == "/assets/css/app.css":
                    stylesheet = root / "assets" / "css" / "app.css"
                    if not stylesheet.is_file():
                        self._send(503, "text/plain; charset=utf-8", "فایل رابط کاربری آماده نیست.".encode())
                        return
                    self._send(200, "text/css; charset=utf-8", stylesheet.read_bytes())
                    return
                self._send(404, "text/plain; charset=utf-8", b"Not found")

            def do_POST(self) -> None:
                path = urlparse(self.path).path
                if not path.startswith("/api/scan/"):
                    self._send(404, "application/json", b'{"ok":false}')
                    return
                supplied = path.removeprefix("/api/scan/")
                # Browser requests must be same-origin; reject cross-site submissions.
                origin = self.headers.get("Origin")
                host = self.headers.get("Host", "")
                if not host or (origin and origin != f"https://{host}"):
                    self._send(403, "application/json; charset=utf-8", b'{"ok":false,"error":"origin_rejected"}')
                    return
                with owner.lock:
                    valid = (
                        owner.token is not None
                        and time.time() < owner.expires_at
                        and secrets.compare_digest(supplied, owner.token)
                    )
                if not valid:
                    self._send(410, "application/json; charset=utf-8", b'{"ok":false,"error":"session_expired"}')
                    return
                try:
                    if self.headers.get("Content-Type", "").split(";", 1)[0].strip().lower() != "application/json":
                        raise ValueError("application/json required")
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
                    if owner.token != supplied or time.time() >= owner.expires_at:
                        self._send(410, "application/json; charset=utf-8", b'{"ok":false,"error":"session_expired"}')
                        return
                    if len(owner.results) < 100:
                        owner.results.append(code)
                    else:
                        self._send(429, "application/json; charset=utf-8", b'{"ok":false,"error":"scan_queue_full"}')
                        return
                self._send(200, "application/json; charset=utf-8", b'{"ok":true}')

        return Handler

    @staticmethod
    def _page(token: str) -> str:
        page_path = Path(__file__).resolve().parents[2] / "screens" / "mobile-scanner" / "MobileBarcodeScanner.html"
        if not page_path.is_file():
            raise MobileScannerError("صفحه اسکن موبایل در دسترس نیست.")
        html = page_path.read_text(encoding="utf-8")
        html = html.replace(
            '<main class="flex-1 flex flex-col items-center justify-center gap-gutter-lg my-gutter-lg">',
            f'<main data-token="{token}" class="flex-1 flex flex-col items-center justify-center gap-gutter-lg my-gutter-lg">',
            1,
        )
        html = html.replace('href="../../assets/css/app.css"', 'href="/assets/css/app.css"')
        html = html.replace('src="../../assets/js/mobile-scanner.bundle.js"', 'src="/mobile-scanner.bundle.js"')
        return html

    @staticmethod
    def _certificate_files(address: str) -> tuple[Path, Path]:
        if os.name == "nt":
            root = Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData/Local")
            folder = root / "VeragBusiness" / "mobile-scanner-certificate"
        else:
            folder = Path.home() / ".local" / "share" / "verag-business" / "mobile-scanner-certificate"
        safe_address = address.replace(":", "_").replace("%", "_")
        return folder / f"{safe_address}.pem", folder / f"{safe_address}-key.pem"

    @classmethod
    def _ensure_certificate(cls, address: str) -> tuple[Path, Path]:
        cert_path, key_path = cls._certificate_files(address)
        try:
            certificate = x509.load_pem_x509_certificate(cert_path.read_bytes())
            san = certificate.extensions.get_extension_for_class(x509.SubjectAlternativeName).value
            if key_path.is_file() and ipaddress.ip_address(address) in san.get_values_for_type(x509.IPAddress):
                return cert_path, key_path
        except (OSError, ValueError, x509.ExtensionNotFound):
            pass
        cert_path.parent.mkdir(parents=True, exist_ok=True)
        private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        now = datetime.now(timezone.utc)
        subject = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "Verag Business Local Scanner")])
        certificate = (
            x509.CertificateBuilder()
            .subject_name(subject).issuer_name(subject)
            .public_key(private_key.public_key())
            .serial_number(x509.random_serial_number())
            .not_valid_before(now - timedelta(minutes=5))
            .not_valid_after(now + timedelta(days=365))
            .add_extension(x509.SubjectAlternativeName([x509.IPAddress(ipaddress.ip_address(address))]), critical=False)
            .add_extension(x509.BasicConstraints(ca=False, path_length=None), critical=True)
            .add_extension(x509.ExtendedKeyUsage([ExtendedKeyUsageOID.SERVER_AUTH]), critical=False)
            .sign(private_key, hashes.SHA256())
        )
        key_path.write_bytes(private_key.private_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PrivateFormat.PKCS8,
            encryption_algorithm=serialization.NoEncryption(),
        ))
        cert_path.write_bytes(certificate.public_bytes(serialization.Encoding.PEM))
        try:
            key_path.chmod(0o600)
        except OSError:
            pass
        return cert_path, key_path

    def start_session(self, ttl_seconds: int = 180) -> dict[str, str | int]:
        if not 30 <= ttl_seconds <= 600:
            raise MobileScannerError("مدت نشست باید بین ۳۰ تا ۶۰۰ ثانیه باشد.")
        address = self.advertised_host or self._local_ip()
        # Bind only to the active LAN interface, never every network interface.
        bind_host = address if self.host == "0.0.0.0" else self.host
        if self.server is None:
            cert_path, key_path = self._ensure_certificate(address)
            context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
            context.minimum_version = ssl.TLSVersion.TLSv1_2
            context.load_cert_chain(certfile=str(cert_path), keyfile=str(key_path))
            self.server = ThreadingHTTPServer((bind_host, 0), self._make_handler())
            self.server.socket = context.wrap_socket(self.server.socket, server_side=True)
            self.server.daemon_threads = True
            self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
            self.thread.start()
        token = secrets.token_urlsafe(32)
        with self.lock:
            self.token = token
            self.expires_at = time.time() + ttl_seconds
            self.results.clear()
        url = f"https://{address}:{self.server.server_port}/scan/{token}"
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
            if self.results:
                return {"status": "received", "barcode": self.results.pop(0)}
            return {"status": "pending"}

    def stop(self) -> None:
        if self.server is not None:
            self.server.shutdown()
            self.server.server_close()
            self.server = None
            self.thread = None
        with self.lock:
            self.token = None
            self.results.clear
