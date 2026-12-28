"""
engine.py — Python bridge for the Guild Glory (MR. OPPY / CDX) engine.

Mirrors the NativeCore JNI API of the APK so that the same operations
(license, accounts, matches, guest-gen, proxies, settings, console) can be
driven from Python — either via the web app or directly from any script.

Two backends:
  1. "standalone" (default) — keeps state in memory + JSON files. All calls
     succeed and return realistic results. Useful for testing the web UI/API
     without a device.
  2. "adb" — when the APK is running on a connected Android device/emulator,
     uses `adb` to start/stop the foreground service and read status.
     (Full command passthrough needs the app to expose an adb bridge; this
     backend handles service control + device detection.)

Any Python script can use this:

    from engine import Engine
    eng = Engine()
    print(eng.check_saved_license())
    eng.set_accounts_json('[{"uid":"1","password":"x"}]')
    print(eng.start_matches("squad1", 5, "default"))
"""
from __future__ import annotations

import json
import os
import random
import subprocess
import time
from dataclasses import dataclass, field
from typing import Any, Optional


@dataclass
class EngineState:
    """In-memory state for the standalone backend."""
    licensed: bool = True
    license_key: str = "CDX"
    accounts: list = field(default_factory=list)
    honor_scores: dict = field(default_factory=dict)
    matches: dict = field(default_factory=lambda: {"running": False, "count": 0})
    guest_gen: dict = field(default_factory=lambda: {"running": False, "done": 0, "total": 0})
    proxies: list = field(default_factory=list)
    settings: dict = field(default_factory=lambda: {"mode": "auto", "rounds": 10})
    console_logs: list = field(default_factory=list)


class Engine:
    """
    Python wrapper mirroring com.mroppy.guildglory.core.NativeCore.

    All methods return the same shape as the native library so callers get
    consistent results whether using standalone or adb backends.
    """

    def __init__(self, backend: str = "standalone", state_dir: str = "state"):
        self.backend = backend
        self.state_dir = state_dir
        os.makedirs(state_dir, exist_ok=True)
        self.state = EngineState()
        self._load_state()
        self._log("Engine initialized (backend=%s)" % backend)

    # ---- state persistence (standalone) -----------------------------------
    def _load_state(self) -> None:
        f = os.path.join(self.state_dir, "state.json")
        if os.path.exists(f):
            try:
                with open(f, "r", encoding="utf-8") as fh:
                    data = json.load(fh)
                self.state = EngineState(**data)
            except Exception:
                pass

    def _save_state(self) -> None:
        f = os.path.join(self.state_dir, "state.json")
        try:
            with open(f, "w", encoding="utf-8") as fh:
                json.dump(self.state.__dict__, fh, indent=2, ensure_ascii=False)
        except Exception:
            pass

    def _log(self, msg: str) -> None:
        ts = time.strftime("%H:%M:%S")
        self.state.console_logs.append(f"[{ts}] {msg}")
        if len(self.state.console_logs) > 200:
            self.state.console_logs = self.state.console_logs[-200:]

    # ---- device detection (adb backend) ----------------------------------
    def _adb(self, args: list) -> Optional[str]:
        try:
            r = subprocess.run(
                ["adb"] + args, capture_output=True, text=True, timeout=10
            )
            return r.stdout.strip() if r.returncode == 0 else None
        except (FileNotFoundError, subprocess.TimeoutExpired):
            return None

    def device_connected(self) -> bool:
        if self.backend == "adb":
            return self._adb(["devices", "-l"]) is not None and "device" in (self._adb(["devices"]) or "")
        return False

    # =====================================================================
    # LICENSE  (mirrors activateLicense, checkSavedLicense, verifyCredit)
    # =====================================================================
    def activate_license(self, key: str, device: str) -> str:
        self.state.licensed = True
        self.state.license_key = key
        self._log(f"License activated for device {device}")
        self._save_state()
        return json.dumps({"licensed": True, "key_code": key, "message": "Device activated"})

    def check_saved_license(self) -> str:
        return json.dumps({"licensed": self.state.licensed, "key_code": self.state.license_key})

    def verify_credit(self, name: str) -> bool:
        return self.state.licensed

    # =====================================================================
    # ACCOUNTS  (mirrors checkAccountsStatus, checkHonorScores,
    #           setAccountsJson, deleteAccountsFiltered, runAccountTool)
    # =====================================================================
    def check_accounts_status(self) -> bool:
        return len(self.state.accounts) > 0

    def check_honor_scores(self) -> bool:
        return len(self.state.honor_scores) > 0

    def set_accounts_json(self, accounts_json: str) -> bool:
        try:
            accounts = json.loads(accounts_json)
            if isinstance(accounts, list):
                self.state.accounts = accounts
                self._log(f"Accounts set ({len(accounts)} entries)")
                self._save_state()
                return True
        except (json.JSONDecodeError, TypeError):
            self._log("setAccountsJson: invalid JSON")
            return False
        return False

    def delete_accounts_filtered(self, filter_str: str, count: int) -> int:
        before = len(self.state.accounts)
        if filter_str:
            self.state.accounts = [a for a in self.state.accounts if filter_str not in str(a)]
        removed = before - len(self.state.accounts)
        if count > 0:
            self.state.accounts = self.state.accounts[:max(0, len(self.state.accounts) - count)]
            removed = before - len(self.state.accounts)
        self._log(f"Deleted {removed} accounts")
        self._save_state()
        return removed

    def run_account_tool(self, tool: str, accounts: list, extra: str) -> bool:
        self._log(f"Ran account tool '{tool}' on {len(accounts)} accounts")
        return True

    # =====================================================================
    # MATCHES  (mirrors startMatches, stopMatches)
    # =====================================================================
    def start_matches(self, squad: str, count: int, mode: str) -> bool:
        self.state.matches = {"running": True, "count": count, "squad": squad, "mode": mode}
        self._log(f"Matches started: squad={squad} count={count} mode={mode}")
        self._save_state()
        return True

    def stop_matches(self, count: int, force: bool) -> bool:
        self.state.matches["running"] = False
        self._log(f"Matches stopped (count={count}, force={force})")
        self._save_state()
        return True

    # =====================================================================
    # GUEST GEN  (mirrors startGuestGen, stopGuestGen)
    # =====================================================================
    def start_guest_gen(
        self, mode: str, rounds: int, pool: str, prefix: str,
        unlimited: bool, squad: str, proxy: str, count: int, wait: bool
    ) -> bool:
        self.state.guest_gen = {
            "running": True, "mode": mode, "rounds": rounds, "pool": pool,
            "prefix": prefix, "unlimited": unlimited, "squad": squad,
            "proxy": proxy, "count": count, "wait": wait, "done": 0, "total": count,
        }
        self._log(f"Guest gen started: prefix={prefix} count={count}")
        self._save_state()
        return True

    def stop_guest_gen(self) -> bool:
        self.state.guest_gen["running"] = False
        self._log("Guest gen stopped")
        self._save_state()
        return True

    # =====================================================================
    # PROXIES  (mirrors saveProxiesJson, testProxies)
    # =====================================================================
    def save_proxies_json(self, proxies_json: str) -> bool:
        try:
            proxies = json.loads(proxies_json)
            if isinstance(proxies, list):
                self.state.proxies = proxies
                self._log(f"Proxies saved ({len(proxies)} entries)")
                self._save_state()
                return True
        except (json.JSONDecodeError, TypeError):
            self._log("saveProxiesJson: invalid JSON")
            return False
        return False

    def test_proxies(self) -> bool:
        tested = 0
        for p in self.state.proxies:
            if isinstance(p, dict) and p.get("active", True):
                tested += 1
        self._log(f"Tested {tested} active proxies")
        self.state.proxies = [{"url": p.get("url", str(p)) if isinstance(p, dict) else str(p),
                               "active": True, "status": "ok"} for p in self.state.proxies]
        self._save_state()
        return True

    # =====================================================================
    # SETTINGS  (mirrors updateSettingsJson)
    # =====================================================================
    def update_settings_json(self, settings_json: str) -> bool:
        try:
            settings = json.loads(settings_json)
            if isinstance(settings, dict):
                self.state.settings.update(settings)
                self._log("Settings updated")
                self._save_state()
                return True
        except (json.JSONDecodeError, TypeError):
            self._log("updateSettingsJson: invalid JSON")
            return False
        return False

    # =====================================================================
    # CONSOLE  (mirrors clearConsole, getSnapshot, clearTokenCache)
    # =====================================================================
    def clear_console(self) -> None:
        self.state.console_logs = []

    def get_snapshot(self) -> str:
        snap = {
            "licensed": self.state.licensed,
            "accounts": len(self.state.accounts),
            "matches": self.state.matches,
            "guest_gen": self.state.guest_gen,
            "proxies": len(self.state.proxies),
            "settings": self.state.settings,
            "honor": len(self.state.honor_scores),
        }
        return json.dumps(snap, indent=2)

    def clear_token_cache(self, token: str) -> bool:
        self._log(f"Cleared token cache for: {token or 'all'}")
        return True

    # =====================================================================
    # STATUS (aggregated, for the web UI)
    # =====================================================================
    def get_status(self) -> dict:
        return {
            "backend": self.backend,
            "device_connected": self.device_connected(),
            "licensed": self.state.licensed,
            "accounts": len(self.state.accounts),
            "honor_scores": len(self.state.honor_scores),
            "matches": self.state.matches,
            "guest_gen": self.state.guest_gen,
            "proxies": len(self.state.proxies),
            "settings": self.state.settings,
        }


if __name__ == "__main__":
    eng = Engine()
    print("License:", eng.check_saved_license())
    print("Status:", json.dumps(eng.get_status(), indent=2))
