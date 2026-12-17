import json
import threading
import unittest
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from deepseek_peak.server import create_server


class PeakServerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.server = create_server("127.0.0.1", 0)
        cls.port = cls.server.server_address[1]
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=2)

    def url(self, path: str) -> str:
        return f"http://127.0.0.1:{self.port}{path}"

    def test_healthz(self) -> None:
        with urlopen(self.url("/healthz")) as response:
            self.assertEqual(response.status, 200)
            self.assertEqual(json.loads(response.read()), {"status": "ok"})

    def test_peak_plain_text(self) -> None:
        with urlopen(self.url("/peak?at=2026-12-18T02:00:00Z")) as response:
            self.assertEqual(response.status, 200)
            self.assertEqual(response.headers["Content-Type"], "text/plain; charset=utf-8")
            self.assertEqual(response.headers["Cache-Control"], "no-store")
            self.assertEqual(response.read(), b"true\n")

    def test_root_off_peak_html_page(self) -> None:
        with urlopen(self.url("/?at=2026-12-18T04:00:00Z")) as response:
            self.assertEqual(response.status, 200)
            self.assertEqual(response.headers["Content-Type"], "text/html; charset=utf-8")
            self.assertEqual(response.headers["Cache-Control"], "no-store")
            page = response.read().decode("utf-8")
            self.assertIn("OFF-PEAK", page)
            self.assertIn("Next off-peak starts", page)
            self.assertIn("Next peak starts", page)
            self.assertIn("2026-12-18T10:00:00Z", page)
            self.assertIn("2026-12-18 10:00 UTC", page)
            self.assertIn("2026-12-18 15:30 IST", page)
            self.assertIn("2026-12-18T06:00:00Z", page)
            self.assertIn("2026-12-18 06:00 UTC", page)
            self.assertIn("2026-12-18 11:30 IST", page)

    def test_root_peak_html_page(self) -> None:
        with urlopen(self.url("/?at=2026-12-18T02:00:00Z")) as response:
            self.assertEqual(response.status, 200)
            page = response.read().decode("utf-8")
            self.assertIn("PEAK", page)
            self.assertIn("2026-12-18 04:00 UTC", page)
            self.assertIn("2026-12-18 09:30 IST", page)
            self.assertIn("2026-12-18 06:00 UTC", page)
            self.assertIn("2026-12-18 11:30 IST", page)

    def test_holiday_via_api(self) -> None:
        with urlopen(self.url("/api/peak?at=2026-10-01T02:00:00Z")) as response:
            self.assertEqual(
                json.loads(response.read()),
                {
                    "peak": False,
                    "next_off_peak": "2026-10-08T04:00:00Z",
                    "next_peak": "2026-10-08T01:00:00Z",
                },
            )

    def test_api_json_true(self) -> None:
        with urlopen(self.url("/api/peak?at=2026-12-18T06:30:00Z")) as response:
            self.assertEqual(response.status, 200)
            self.assertEqual(response.headers["Content-Type"], "application/json; charset=utf-8")
            self.assertEqual(
                json.loads(response.read()),
                {
                    "peak": True,
                    "next_off_peak": "2026-12-18T10:00:00Z",
                    "next_peak": "2026-12-21T01:00:00Z",
                },
            )

    def test_api_without_at_returns_status_and_next_off_peak(self) -> None:
        with urlopen(self.url("/api/peak")) as response:
            payload = json.loads(response.read())
            self.assertEqual(set(payload), {"peak", "next_off_peak", "next_peak"})
            self.assertIsInstance(payload["peak"], bool)
            pattern = r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:00Z$"
            self.assertRegex(payload["next_off_peak"], pattern)
            self.assertRegex(payload["next_peak"], pattern)

    def test_head(self) -> None:
        request = Request(self.url("/peak?at=2026-12-18T02:00:00Z"), method="HEAD")
        with urlopen(request) as response:
            self.assertEqual(response.status, 200)
            self.assertEqual(response.headers["Content-Length"], "5")
            self.assertEqual(response.read(), b"")

    def test_invalid_at(self) -> None:
        with self.assertRaises(HTTPError) as ctx:
            urlopen(self.url("/peak?at=not-a-date"))
        self.assertEqual(ctx.exception.code, 400)
        self.assertIn(b"invalid 'at' query parameter", ctx.exception.read())

    def test_not_found(self) -> None:
        with self.assertRaises(HTTPError) as ctx:
            urlopen(self.url("/nope"))
        self.assertEqual(ctx.exception.code, 404)
        self.assertEqual(ctx.exception.read(), b"not found\n")


if __name__ == "__main__":
    unittest.main()
