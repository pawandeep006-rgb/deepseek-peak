"""Minimal HTTP API and status page for DeepSeek 4.1 1214 peak/off-peak status."""

from __future__ import annotations

import html
import json
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

from . import __version__
from .core import format_timestamp, is_peak, next_off_peak, next_peak, parse_timestamp

PLAIN_TEXT = "text/plain; charset=utf-8"
HTML_TYPE = "text/html; charset=utf-8"
JSON_TYPE = "application/json; charset=utf-8"

PLAIN_PATHS = frozenset({"/peak"})
JSON_PATH = "/api/peak"
IST = timezone(timedelta(hours=5, minutes=30), name="India Standard Time")

STATUS_PAGE_TEMPLATE = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
__REFRESH__
<title>DeepSeek 4.1 1214 — __STATUS_TITLE__</title>
<style>
  :root { color-scheme: dark; }
  * { box-sizing: border-box; }
  body {
    margin: 0;
    min-height: 100vh;
    display: grid;
    place-items: center;
    padding: 24px;
    background: #0f172a;
    color: #e2e8f0;
    font: 16px/1.5 system-ui, -apple-system, "Segoe UI", sans-serif;
  }
  main {
    width: min(560px, 100%);
    padding: 32px;
    border: 1px solid #334155;
    border-radius: 16px;
    background: #1e293b;
    box-shadow: 0 20px 45px rgba(0, 0, 0, 0.35);
  }
  h1 { margin: 0 0 6px; font-size: 1.35rem; }
  .subtitle { margin: 0 0 24px; color: #94a3b8; font-size: 0.95rem; }
  .badge {
    display: inline-block;
    margin: 0 0 24px;
    padding: 10px 18px;
    border-radius: 999px;
    font-size: 1.25rem;
    font-weight: 700;
    letter-spacing: 0.04em;
  }
  .badge.peak { background: #7f1d1d; color: #fecaca; border: 1px solid #ef4444; }
  .badge.offpeak { background: #14532d; color: #bbf7d0; border: 1px solid #22c55e; }
  .cards {
    display: grid;
    gap: 14px;
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
  @media (max-width: 480px) {
    .cards { grid-template-columns: 1fr; }
  }
  .card {
    padding: 18px;
    border-radius: 12px;
    background: #0f172a;
    border: 1px solid #334155;
  }
  .label { margin: 0 0 4px; color: #94a3b8; font-size: 0.85rem; text-transform: uppercase; letter-spacing: 0.06em; }
  .time { margin: 0; font-size: 1.1rem; font-weight: 600; }
  .detail { margin: 6px 0 0; color: #cbd5e1; }
  .countdown { color: #f8fafc; font-variant-numeric: tabular-nums; }
  .meta { margin: 20px 0 0; color: #94a3b8; font-size: 0.85rem; }
  nav { margin-top: 22px; display: flex; flex-wrap: wrap; gap: 14px; font-size: 0.9rem; }
  a { color: #7dd3fc; }
  code { background: #0f172a; padding: 2px 6px; border-radius: 4px; }
</style>
</head>
<body class="__STATUS_CLASS__">
<main>
  <h1>DeepSeek 4.1 1214</h1>
  <p class="subtitle">Peak / off-peak billing window</p>
  <p class="badge __STATUS_CLASS__" id="status-badge">__STATUS__</p>
  <div class="cards">
    <section class="card">
      <p class="label">Next off-peak starts</p>
      <p class="time"><time datetime="__NEXT_OFF_PEAK_ISO__">__NEXT_OFF_PEAK_UTC__</time></p>
      <p class="detail">__NEXT_OFF_PEAK_IST__ · <span class="countdown" id="countdown-offpeak">—</span></p>
    </section>
    <section class="card">
      <p class="label">Next peak starts</p>
      <p class="time"><time datetime="__NEXT_PEAK_ISO__">__NEXT_PEAK_UTC__</time></p>
      <p class="detail">__NEXT_PEAK_IST__ · <span class="countdown" id="countdown-peak">—</span></p>
    </section>
  </div>
  <p class="meta">Checked at __CHECKED_UTC__ (__NOTICE__).</p>
  <nav>
    <a href="/api/peak">JSON API</a>
    <a href="/peak">Plain boolean</a>
  </nav>
</main>
<script>
(() => {
  const targets = [
    { el: document.getElementById("countdown-offpeak"), target: Date.parse("__NEXT_OFF_PEAK_ISO__") },
    { el: document.getElementById("countdown-peak"), target: Date.parse("__NEXT_PEAK_ISO__") },
  ];
  const active = targets.filter((item) => item.el && Number.isFinite(item.target));
  if (!active.length) return;
  const tick = () => {
    for (const item of active) {
      const remaining = item.target - Date.now();
      if (remaining <= 0) {
        item.el.textContent = "now";
        continue;
      }
      const total = Math.floor(remaining / 1000);
      const days = Math.floor(total / 86400);
      const hours = Math.floor((total % 86400) / 3600);
      const minutes = Math.floor((total % 3600) / 60);
      const seconds = total % 60;
      const parts = [];
      if (days) parts.push(days + "d");
      if (hours || days) parts.push(hours + "h");
      if (minutes || hours || days) parts.push(minutes + "m");
      parts.push(seconds + "s");
      item.el.textContent = "in " + parts.join(" ");
    }
  };
  tick();
  setInterval(tick, 1000);
})();
</script>
</body>
</html>
"""


def _instant_from_query(query: str) -> datetime | None:
    params = parse_qs(query, keep_blank_values=True)
    if "at" not in params:
        return None
    return parse_timestamp(params["at"][0])


def _render_status_page(
    peak: bool,
    at: datetime,
    upcoming_off_peak: datetime,
    upcoming_peak: datetime,
    *,
    snapshot: bool,
) -> bytes:
    status = "PEAK" if peak else "OFF-PEAK"
    status_class = "peak" if peak else "offpeak"
    refresh = "" if snapshot else '<meta http-equiv="refresh" content="30">'
    notice = "snapshot from the query parameter" if snapshot else "refreshes every 30 seconds"
    replacements = {
        "__STATUS_TITLE__": status,
        "__STATUS_CLASS__": status_class,
        "__STATUS__": status,
        "__NEXT_OFF_PEAK_ISO__": format_timestamp(upcoming_off_peak),
        "__NEXT_OFF_PEAK_UTC__": upcoming_off_peak.astimezone(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
        "__NEXT_OFF_PEAK_IST__": upcoming_off_peak.astimezone(IST).strftime("%Y-%m-%d %H:%M IST"),
        "__NEXT_PEAK_ISO__": format_timestamp(upcoming_peak),
        "__NEXT_PEAK_UTC__": upcoming_peak.astimezone(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
        "__NEXT_PEAK_IST__": upcoming_peak.astimezone(IST).strftime("%Y-%m-%d %H:%M IST"),
        "__CHECKED_UTC__": at.astimezone(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
        "__NOTICE__": notice,
    }
    page = STATUS_PAGE_TEMPLATE.replace("__REFRESH__", refresh)
    for marker, value in replacements.items():
        page = page.replace(marker, html.escape(value, quote=True))
    return page.encode("utf-8")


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

        if url.path != "/" and url.path not in PLAIN_PATHS and url.path != JSON_PATH:
            self._send(404, PLAIN_TEXT, b"not found\n", send_body=send_body)
            return

        try:
            requested = _instant_from_query(url.query)
        except ValueError:
            self._send(
                400,
                PLAIN_TEXT,
                b"invalid 'at' query parameter\n",
                send_body=send_body,
            )
            return

        instant = requested or datetime.now(timezone.utc)
        peak = is_peak(instant)
        upcoming_off_peak = next_off_peak(instant)
        upcoming_peak = next_peak(instant)

        if url.path == "/":
            body = _render_status_page(
                peak,
                instant,
                upcoming_off_peak,
                upcoming_peak,
                snapshot=requested is not None,
            )
            self._send(200, HTML_TYPE, body, send_body=send_body)
        elif url.path == JSON_PATH:
            payload = {
                "peak": peak,
                "next_off_peak": format_timestamp(upcoming_off_peak),
                "next_peak": format_timestamp(upcoming_peak),
            }
            body = (json.dumps(payload, separators=(",", ":")) + "\n").encode("utf-8")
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
