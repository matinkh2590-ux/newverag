import json
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from app.infrastructure.mobile_scanner import MobileScannerServer


def test_mobile_scanner_session_serves_page_and_accepts_one_barcode():
    scanner = MobileScannerServer(host="127.0.0.1", advertised_host="127.0.0.1")
    try:
        session = scanner.start_session(ttl_seconds=60)
        assert session["url"].startswith("http://127.0.0.1:")
        assert session["qr_data_uri"].startswith("data:image/png;base64,")
        with urlopen(session["url"], timeout=3) as response:
            page = response.read().decode("utf-8")
            assert response.status == 200
            assert f'data-token="{session["token"]}"' in page
            assert 'id="scan-file"' in page

        request = Request(
            session["url"].replace("/scan/", "/api/scan/"),
            data=json.dumps({"barcode": "626010420019"}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urlopen(request, timeout=3) as response:
            assert response.status == 200
        assert scanner.poll(session["token"]) == {
            "status": "received", "barcode": "626010420019"
        }
        assert scanner.poll(session["token"])["status"] == "invalid"
        try:
            with urlopen(request, timeout=3):
                raise AssertionError("one-use token must reject a second submission")
        except HTTPError as exc:
            assert exc.code == 410
    finally:
        scanner.stop()
