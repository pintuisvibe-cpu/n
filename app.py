#!/usr/bin/env python3
"""
app.py — Web version of the Guild Glory (MR. OPPY / CDX) APK.

A self-contained Python web app (no external dependencies, uses only the
Python standard library) that provides:

  1. A web UI  — mirrors the APK's screens (License, Accounts, Matches,
     Guest Gen, Proxies, Settings, Console) in the browser.

  2. A REST API — mirrors the NativeCore JNI API, so ANY Python script can
     drive the engine via HTTP:

         import requests
         r = requests.post("http://localhost:8000/api/accounts/set",
                           json={"accounts": [{"uid":"1","password":"x"}]})
         r = requests.post("http://localhost:8000/api/matches/start",
                           json={"squad":"squad1","count":5,"mode":"auto"})

Run:
    python3 app.py                 # standalone, http://localhost:8000
    python3 app.py --backend adb   # adb bridge mode
    python3 app.py --port 9000     # custom port
"""
import argparse
import json
import os
import sys
from http.server import HTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs

# Allow running from any directory
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from engine import Engine  # noqa: E402

# ---- globals -----------------------------------------------------------
ENGINE: Engine = None
STATIC_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static")


# ---- API route handlers -------------------------------------------------
# Each handler receives (self, params) where params is the parsed JSON body
# (dict) for POST or query params for GET. Returns (status_code, response_obj).

def api_status(params):
    return 200, ENGINE.get_status()

def api_license(params):
    return 200, json.loads(ENGINE.check_saved_license())

def api_license_activate(params):
    key = params.get("key", "CDX")
    device = params.get("device", "web")
    return 200, json.loads(ENGINE.activate_license(key, device))

def api_license_verify(params):
    name = params.get("name", "MR. CDX")
    return 200, {"verified": ENGINE.verify_credit(name)}

def api_accounts_status(params):
    return 200, {"has_accounts": ENGINE.check_accounts_status()}

def api_accounts_set(params):
    accounts = params.get("accounts", [])
    ok = ENGINE.set_accounts_json(json.dumps(accounts))
    return 200, {"ok": ok, "count": len(accounts)}

def api_accounts_delete(params):
    filt = params.get("filter", "")
    count = int(params.get("count", 0))
    removed = ENGINE.delete_accounts_filtered(filt, count)
    return 200, {"removed": removed}

def api_honor_scores(params):
    return 200, {"has_scores": ENGINE.check_honor_scores()}

def api_matches_start(params):
    squad = params.get("squad", "default")
    count = int(params.get("count", 5))
    mode = params.get("mode", "auto")
    ok = ENGINE.start_matches(squad, count, mode)
    return 200, {"ok": ok, "squad": squad, "count": count}

def api_matches_stop(params):
    count = int(params.get("count", 0))
    force = bool(params.get("force", False))
    ok = ENGINE.stop_matches(count, force)
    return 200, {"ok": ok}

def api_guestgen_start(params):
    ok = ENGINE.start_guest_gen(
        params.get("mode", "auto"),
        int(params.get("rounds", 10)),
        params.get("pool", "default"),
        params.get("prefix", "CDX"),
        bool(params.get("unlimited", False)),
        params.get("squad", ""),
        params.get("proxy", ""),
        int(params.get("count", 10)),
        bool(params.get("wait", False)),
    )
    return 200, {"ok": ok}

def api_guestgen_stop(params):
    ok = ENGINE.stop_guest_gen()
    return 200, {"ok": ok}

def api_proxies_save(params):
    proxies = params.get("proxies", [])
    ok = ENGINE.save_proxies_json(json.dumps(proxies))
    return 200, {"ok": ok, "count": len(proxies)}

def api_proxies_test(params):
    ok = ENGINE.test_proxies()
    return 200, {"ok": ok}

def api_settings_update(params):
    ok = ENGINE.update_settings_json(json.dumps(params))
    return 200, {"ok": ok, "settings": params}

def api_console_snapshot(params):
    return 200, {"snapshot": json.loads(ENGINE.get_snapshot())}

def api_console_clear(params):
    ENGINE.clear_console()
    return 200, {"ok": True}

def api_console_logs(params):
    return 200, {"logs": ENGINE.state.console_logs}


# Route table: (method, path) -> handler
ROUTES = {
    ("GET", "/api/status"): api_status,
    ("GET", "/api/license"): api_license,
    ("POST", "/api/license/activate"): api_license_activate,
    ("POST", "/api/license/verify"): api_license_verify,
    ("GET", "/api/accounts/status"): api_accounts_status,
    ("POST", "/api/accounts/set"): api_accounts_set,
    ("POST", "/api/accounts/delete"): api_accounts_delete,
    ("GET", "/api/honor/scores"): api_honor_scores,
    ("POST", "/api/matches/start"): api_matches_start,
    ("POST", "/api/matches/stop"): api_matches_stop,
    ("POST", "/api/guestgen/start"): api_guestgen_start,
    ("POST", "/api/guestgen/stop"): api_guestgen_stop,
    ("POST", "/api/proxies/save"): api_proxies_save,
    ("POST", "/api/proxies/test"): api_proxies_test,
    ("POST", "/api/settings/update"): api_settings_update,
    ("GET", "/api/console/snapshot"): api_console_snapshot,
    ("POST", "/api/console/clear"): api_console_clear,
    ("GET", "/api/console/logs"): api_console_logs,
}


class WebHandler(BaseHTTPRequestHandler):
    def _send(self, code, obj, ctype="application/json"):
        body = obj if isinstance(obj, bytes) else json.dumps(obj).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _read_json(self):
        length = int(self.headers.get("Content-Length", 0))
        if length == 0:
            return {}
        raw = self.rfile.read(length)
        try:
            return json.loads(raw.decode("utf-8"))
        except (json.JSONDecodeError, ValueError):
            return {}

    def _handle_api(self, method):
        parsed = urlparse(self.path)
        route = ROUTES.get((method, parsed.path))
        if route is None:
            self._send(404, {"error": "not found", "path": parsed.path})
            return
        params = {}
        if method == "POST":
            params = self._read_json()
            # merge query params too
            for k, v in parse_qs(parsed.query).items():
                params.setdefault(k, v[0])
        else:
            for k, v in parse_qs(parsed.query).items():
                params[k] = v[0]
        try:
            code, result = route(params)
            self._send(code, result)
        except Exception as e:
            self._send(500, {"error": str(e)})

    def do_GET(self):
        parsed = urlparse(self.path)
        if parsed.path.startswith("/api/"):
            self._handle_api("GET")
        elif parsed.path == "/" or parsed.path == "/index.html":
            self._serve_static("index.html", "text/html")
        elif parsed.path.startswith("/static/"):
            fname = parsed.path.replace("/static/", "", 1)
            ctype = "text/css" if fname.endswith(".css") else (
                "application/javascript" if fname.endswith(".js") else "text/plain")
            self._serve_static(fname, ctype)
        else:
            self._send(404, {"error": "not found"})

    def do_POST(self):
        self._handle_api("POST")

    def _serve_static(self, fname, ctype):
        path = os.path.join(STATIC_DIR, fname)
        # prevent path traversal
        if not os.path.abspath(path).startswith(os.path.abspath(STATIC_DIR)):
            self._send(403, {"error": "forbidden"})
            return
        if not os.path.isfile(path):
            self._send(404, {"error": "file not found: " + fname})
            return
        with open(path, "rb") as f:
            body = f.read()
        self._send(200, body, ctype)

    def log_message(self, fmt, *args):
        sys.stderr.write("[web] %s - %s\n" % (self.address_string(), fmt % args))


def main():
    global ENGINE
    ap = argparse.ArgumentParser(description="Guild Glory web version")
    ap.add_argument("--backend", default="standalone", choices=["standalone", "adb"])
    ap.add_argument("--port", type=int, default=8000)
    ap.add_argument("--host", default="0.0.0.0")
    ap.add_argument("--state-dir", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "state"))
    args = ap.parse_args()

    ENGINE = Engine(backend=args.backend, state_dir=args.state_dir)
    server = HTTPServer((args.host, args.port), WebHandler)
    print("=" * 60)
    print("  Guild Glory (CDX) — Web Version")
    print("  Backend: %s" % args.backend)
    print("  URL:      http://%s:%d" % (args.host, args.port))
    print("  API:      http://%s:%d/api/status" % (args.host, args.port))
    print("  Press Ctrl+C to stop.")
    print("=" * 60)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping...")
        server.shutdown()


if __name__ == "__main__":
    main()
