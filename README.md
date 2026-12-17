# deepseek-peak

A tiny status service, status page, and CLI that answers:

> Is `deepseek/deepseek-v4.1-flash-1214` (DeepSeek 4.1 1214) in a peak or off-peak billing window right now?

- `true` = peak
- `false` = off-peak (including weekends and Chinese public holidays)
- Also reports `next_off_peak` and `next_peak`: when the next off-peak and peak periods start

It exposes an HTTP API for Home Assistant and OpenCode CLI use cases, a small HTML status page, ships a zero-dependency Python CLI, and runs in Docker on this Raspberry Pi (`linux/arm64`).

## Schedule

Based on the supplied OpenRouter / DeepSeek official endpoint reference:

| Window | UTC (Mon-Fri) | IST (Mon-Fri) |
| --- | --- | --- |
| Peak | `01:00-04:00` and `06:00-10:00` | `06:30-09:30` and `11:30-15:30` |
| Off-peak | All other hours | All other hours |

Weekends (Saturday/Sunday) and Chinese public holidays are off-peak all day. The holiday table covers 2025-2026 China Standard Time dates from `psibi/deepseek-peak` (source: `LKI/chinese-calendar`); dates outside that range are treated as ordinary weekdays.

Caveat: this schedule applies when OpenRouter routes to DeepSeek's official endpoint. Third-party hosts and `:batch` requests use flat rates. This project only reports the schedule and does not inspect OpenRouter routing.

## HTTP API and status page

The Docker service listens on host port `5104` and container port `8099`.

| Endpoint | Response | Body |
| --- | --- | --- |
| `GET /` | `text/html` | Status page showing `PEAK` / `OFF-PEAK`, next off-peak start, and next peak start (UTC and IST) |
| `GET /peak` | `text/plain` | `true\n` or `false\n` |
| `GET /api/peak` | `application/json` | `{"peak":false,"next_off_peak":"2026-12-18T04:00:00Z","next_peak":"2026-12-18T01:00:00Z"}\n` |
| `GET /healthz` | `application/json` | `{"status":"ok"}\n` |

All peak endpoints accept an optional `?at=<ISO-8601>` query parameter to check a specific instant. Naive timestamps are interpreted as UTC; an invalid timestamp returns HTTP `400`.

`next_off_peak` is the next instant after the checked time when off-peak hours begin, as ISO-8601 UTC:

- During a peak window, it is the end of that peak window.
- While already off-peak, it is the start of the following off-peak period (after the next peak window).
- Weekends and Chinese public holidays are skipped automatically.

`next_peak` is the next instant after the checked time when peak hours begin, also in ISO-8601 UTC:

- While off-peak, it is the start of the next peak window.
- During a peak window, it is the start of the following peak window.
- Weekends and Chinese public holidays are skipped automatically.

The status page refreshes itself every 30 seconds; with `?at=` it shows a static snapshot instead.

```sh
curl -fsS http://raspi:5104/peak
# true

curl -fsS http://raspi:5104/api/peak
# {"peak":false,"next_off_peak":"2026-12-18T04:00:00Z","next_peak":"2026-12-18T01:00:00Z"}

curl -fsS 'http://raspi:5104/api/peak?at=2026-12-18T02:00:00Z'
# {"peak":true,"next_off_peak":"2026-12-18T04:00:00Z","next_peak":"2026-12-18T06:00:00Z"}

curl -fsS 'http://raspi:5104/api/peak?at=2026-12-18T04:00:00Z'
# {"peak":false,"next_off_peak":"2026-12-18T10:00:00Z","next_peak":"2026-12-18T06:00:00Z"}

curl -fsS 'http://raspi:5104/peak?at=2026-12-18T04:00:00Z'
# false
```

Open `http://raspi:5104/` in a browser for the status page.

Responses send `Cache-Control: no-store`. The service has no authentication and is intended for the local network; expose it through a reverse proxy or tunnel if remote access is needed.

## Home Assistant

Add this RESTful binary sensor to `configuration.yaml` (or a package), then reload/restart Home Assistant:

```yaml
binary_sensor:
  - platform: rest
    resource: http://192.168.1.44:5104/api/peak
    name: "DeepSeek 4.1 1214 peak"
    unique_id: deepseek_4_1_1214_peak
    value_template: "{{ value_json.peak }}"
    scan_interval: 60
```

The entity is `on` when peak and `off` when off-peak. The same JSON response also includes `next_off_peak` and `next_peak` if you want to expose them as attributes. This project does not modify the Home Assistant configuration automatically.

## OpenCode CLI

The CLI returns only the boolean by default:

```sh
deepseek-peak
# false

deepseek-peak --at 2026-12-18T02:00:00Z
# true

deepseek-peak --json
# {"peak":false,"next_off_peak":"2026-12-18T04:00:00Z","next_peak":"2026-12-18T01:00:00Z"}
```

The wrapper lives at `bin/deepseek-peak` and is linked into `~/.local/bin/deepseek-peak` on this host. OpenCode agents can run `deepseek-peak` from the shell tool, or call the API directly with:

```sh
curl -fsS http://raspi:5104/api/peak
```

## Docker Compose deployment

Repository: <https://github.com/pawandeep006-rgb/deepseek-peak>

Clone and deploy on any Docker host:

```sh
git clone https://github.com/pawandeep006-rgb/deepseek-peak.git
cd deepseek-peak
docker compose up -d --build
docker compose ps
docker compose logs --tail=50
```

The `docker-compose.yml` file builds the local image, maps host port `5104` to container port `8099`, and runs the service with a healthcheck and `restart: unless-stopped`. The container is non-root, uses a read-only root filesystem, drops all capabilities, and limits memory, CPU, and PIDs.

To change the host port:

```sh
DEEPSEEK_PEAK_HOST_PORT=5200 docker compose up -d --build
```

Stop or remove the service:

```sh
docker compose down
```

On this Raspberry Pi, the project lives at `/export/hdd/My projects/deepseek-peak` and is already running via the same compose file.

## Development

The project uses only the Python standard library.

```sh
cd "/export/hdd/My projects/deepseek-peak"
PYTHONPATH=src python3 -m unittest discover -s tests -v
```

Optional local editable install:

```sh
python3 -m venv .venv
. .venv/bin/activate
pip install -e .
deepseek-peak
```

To cover future years, add the new China Standard Time holiday dates to `HOLIDAYS_2025_2026` in `src/deepseek_peak/core.py`.

## License

MIT
