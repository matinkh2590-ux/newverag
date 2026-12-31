import json
from urllib.request import Request, urlopen
import ssl

from app.infrastructure.mobile_scanner import MobileScannerServer
from app.infrastructure.desktop_api import DesktopApi


_TEST_TLS_CONTEXT = ssl._create_unverified_context()


def test_mobile_scanner_session_serves_page_and_accepts_multiple_barcodes():
    scanner = MobileScannerServer(host="127.0.0.1", advertised_host="127.0.0.1")
    try:
        session = scanner.start_session(ttl_seconds=60)
        assert session["url"].startswith("https://127.0.0.1:")
        assert session["qr_data_uri"].startswith("data:image/png;base64,")
        with urlopen(session["url"], timeout=3, context=_TEST_TLS_CONTEXT) as response:
            page = response.read().decode("utf-8")
            assert response.status == 200
            assert f'data-token="{session["token"]}"' in page
            assert 'id="scan-video"' in page
            assert 'id="status"' in page

        request = Request(
            session["url"].replace("/scan/", "/api/scan/"),
            data=json.dumps({"barcode": "626010420019"}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urlopen(request, timeout=3, context=_TEST_TLS_CONTEXT) as response:
            assert response.status == 200
        assert scanner.poll(session["token"]) == {
            "status": "received", "barcode": "626010420019"
        }
        assert scanner.poll(session["token"])["status"] == "pending"

        second_request = Request(
            session["url"].replace("/scan/", "/api/scan/"),
            data=json.dumps({"barcode": "626010420020"}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urlopen(second_request, timeout=3, context=_TEST_TLS_CONTEXT) as response:
            assert response.status == 200
        assert scanner.poll(session["token"]) == {
            "status": "received", "barcode": "626010420020"
        }

        scanner.stop()
        assert scanner.poll(session["token"])["status"] == "invalid"
    finally:
        scanner.stop()



def test_desktop_api_starts_and_consumes_mobile_scan_session(tmp_path):
    api = DesktopApi(tmp_path / "mobile-api.sqlite3")
    api.mobile_scanner.advertised_host = "127.0.0.1"
    session = api.start_mobile_scan_session()
    assert session["ok"] is True
    request = Request(
        session["url"].replace("/scan/", "/api/scan/"),
        data=json.dumps({"barcode": "6261234567890"}).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urlopen(request, timeout=3, context=_TEST_TLS_CONTEXT) as response:
        assert response.status == 200
    result = api.poll_mobile_scan_session(session["token"])
    assert result == {"ok": True, "status": "received", "barcode": "6261234567890"}
