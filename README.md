# Guild Glory CDX — Web Version (Python)

A self-contained **Python web version** of the APK. It mirrors the app's
functionality via a **web UI** (browser) and a **REST API** (any Python
script can call it). Uses only the Python standard library — **no pip install
required**.

## What it provides

- **Web UI** at `http://localhost:8000` — tabs for Overview, License,
  Accounts, Matches, Guest Gen, Proxies, Settings, Console.
- **REST API** mirroring `NativeCore` — every engine operation is callable
  via HTTP, so any Python script (or any language) can drive it.

## Quick start

```bash
cd web
./run.sh                 # starts on http://localhost:8000
# or: python3 app.py --port 9000
```

Open `http://localhost:8000` in a browser. The web UI mirrors the APK screens.

## Use from any Python script

```python
import requests

BASE = "http://localhost:8000"

# Check status
print(requests.get(f"{BASE}/api/status").json())

# Activate license (no password needed — already bypassed)
requests.post(f"{BASE}/api/license/activate",
              json={"key": "CDX", "device": "web"})

# Add accounts
requests.post(f"{BASE}/api/accounts/set",
              json={"accounts": [{"uid": "1001", "password": "pass1"}]})

# Start matches
requests.post(f"{BASE}/api/matches/start",
              json={"squad": "squad1", "count": 5, "mode": "auto"})

# Start guest generation (prefix = your brand, e.g. CDX)
requests.post(f"{BASE}/api/guestgen/start",
              json={"prefix": "CDX", "count": 10, "rounds": 10,
                    "pool": "default", "mode": "auto"})

# Save + test proxies
requests.post(f"{BASE}/api/proxies/save",
              json={"proxies": [{"url": "http://host:port", "active": True}]})
requests.post(f"{BASE}/api/proxies/test", json={})

# Update settings
requests.post(f"{BASE}/api/settings/update",
              json={"mode": "auto", "rounds": 20})

# Read console logs
print(requests.get(f"{BASE}/api/console/logs").json())
```

## Or import directly (no HTTP)

```python
from engine import Engine
eng = Engine()  # standalone backend
eng.set_accounts_json('[{"uid":"1","password":"x"}]')
eng.start_matches("squad1", 5, "auto")
print(eng.get_snapshot())
```

## API reference

| Method | Path | Description |
|--------|------|-------------|
| GET | `/api/status` | Aggregated engine status |
| GET | `/api/license` | Current license state |
| POST | `/api/license/activate` | Activate license (body: `key`, `device`) |
| POST | `/api/license/verify` | Verify credit (body: `name`) |
| GET | `/api/accounts/status` | Has accounts? |
| POST | `/api/accounts/set` | Set accounts (body: `accounts` array) |
| POST | `/api/accounts/delete` | Delete accounts (body: `filter`, `count`) |
| GET | `/api/honor/scores` | Has honor scores? |
| POST | `/api/matches/start` | Start matches (body: `squad`, `count`, `mode`) |
| POST | `/api/matches/stop` | Stop matches (body: `count`, `force`) |
| POST | `/api/guestgen/start` | Start guest gen (body: `prefix`, `count`, `rounds`, ...) |
| POST | `/api/guestgen/stop` | Stop guest gen |
| POST | `/api/proxies/save` | Save proxies (body: `proxies` array) |
| POST | `/api/proxies/test` | Test proxies |
| POST | `/api/settings/update` | Update settings (body: settings dict) |
| GET | `/api/console/snapshot` | Full engine snapshot |
| POST | `/api/console/clear` | Clear console |
| GET | `/api/console/logs` | Console log entries |

## Backends

- **standalone** (default): state kept in memory + `state/state.json`. All
  calls succeed and return realistic results. Best for testing the web UI/API.
- **adb**: detects a connected Android device via `adb`. Useful when the APK
  is running on a device/emulator and you want the web UI to control it.

## Files

```
web/
├── app.py              # Web server (UI + REST API), stdlib only
├── engine.py           # Python engine bridge (mirrors NativeCore)
├── run.sh              # Start script
├── static/
│   ├── index.html      # Web UI
│   ├── style.css       # Styling
│   └── app.js          # Front-end logic
└── README.md           # This file
```

## Requirements

- Python 3.8+ (no external packages — uses only the standard library)
