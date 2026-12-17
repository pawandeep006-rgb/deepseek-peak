"""Minimal HTTP API for DeepSeek 4.1 1214 peak/off-peak status."""

from __future__ import annotations

from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

from . import __version__
from .core import is_peak, parse_timestamp

PLAIN_TEXT = "text/plain; charset=utf-8"
JSON_TYPE = "application/json; charset=utf-8"

PLAIN_PATHS = frozenset({"/", "/peak"})
JSON_PATH = "/api/peak"


def _instant_from_query(query: str) -> datetime | None:
    params = parse_qs(query, keep_blank_values=True)
    if "at" not in params:
        return None
    return parse_timestamp(params["at"][0])


class PeakHTTPServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True
    request_queue_size = 32


class PeakRequestHandler(BaseHTTPRequestHandler):
    server_version = f"deepseek-peak/{__version__}"
    protocol_version = "HTTP/1.1"

    def _send(
        self,
        status: int,
        content_type: str,
        body: bytes,
        *,
        send_body: bool = True,
    ) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        if send_body:
            self.wfile.write(body)

    def _handle(self, *, send_body: bool) -> None:
        url = urlsplit(self.path)

        if url.path == "/healthz":
            self._send(200, JSON_TYPE, b'{"status":"ok"}\n', send_body=send_body)
            return

        if url.path not in PLAIN_PATHS and url.path != JSON_PATH:
            self._send(404, PLAIN_TEXT, b"not found\n", send_body=send_body)
            return

        try:
            instant = _instant_from_query(url.query)
        except ValueError:
            self._send(
                400,
                PLAIN_TEXT,
                b"invalid 'at' query parameter\n",
                send_body=send_body,
            )
            return

        peak = is_peak(instant)

        if url.path == JSON_PATH:
            body = b'{"peak":true}\n' if peak else b'{"peak":false}\n'
            self._send(200, JSON_TYPE, body, send_body=send_body)
        else:
            body = b"true\n" if peak else b"false\n"
            self._send(200, PLAIN_TEXT, body, send_body=send_body)

    def do_GET(self) -> None:  # noqa: N802
        self._handle(send_body=True)

    def do_HEAD(self) -> None:  # noqa: N802
        self._handle(send_body=False)

    def log_message(self, format: str, *args: object) -> None:
        # Access logging is intentionally disabled: HA polls this service often.
        return


def create_server(host: str = "127.0.0.1", port: int = 8099) -> PeakHTTPServer:
    return PeakHTTPServer((host, port), PeakRequestHandler)
