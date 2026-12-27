import argparse
import json
import os
import signal
import sys
import threading

CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
if CURRENT_DIR not in sys.path:
    sys.path.insert(0, CURRENT_DIR)

from guest_generator import AccountGenerator


def main() -> int:
    parser = argparse.ArgumentParser(description="Non-interactive Guest Account Generator")
    parser.add_argument("--count", type=int, default=4)
    parser.add_argument("--region", type=str, default="BD")
    parser.add_argument("--prefix", type=str, default="CDX")
    parser.add_argument("--active", type=str, default="true")
    args = parser.parse_args()

    count = max(1, min(20, int(args.count)))
    region = str(args.region or "BD").strip().upper()
    prefix = str(args.prefix or "CDX").strip().rstrip("_") or "CDX"
    active_mode = str(args.active).strip().lower() in ("1", "true", "yes", "on")

    stop_event = threading.Event()

    def _handle_stop(*_args) -> None:
        stop_event.set()

    try:
        signal.signal(signal.SIGTERM, _handle_stop)
        signal.signal(signal.SIGINT, _handle_stop)
    except Exception:
        pass

    def _cb(msg: str) -> None:
        print(f"[GEN] {msg}", flush=True)

    def _on_created(acc: dict) -> None:
        print(
            "__GEN_ACC__"
            + json.dumps(
                {
                    "uid": acc.get("uid"),
                    "name": acc.get("name"),
                    "region": acc.get("region"),
                    "status": acc.get("status"),
                }
            ),
            flush=True,
        )

    results = AccountGenerator.generate_batch(
        count=count,
        region=region,
        prefix=prefix,
        active_mode=active_mode,
        callback=_cb,
        keep_trying=True,
        stop_event=stop_event,
        on_created=_on_created,
    )
    print(
        "__GEN_DONE__"
        + json.dumps(
            {
                "created": len(results),
                "target": count,
                "stopped": stop_event.is_set(),
                "accounts": [
                    {
                        "uid": r.get("uid"),
                        "name": r.get("name"),
                        "region": r.get("region"),
                        "status": r.get("status"),
                    }
                    for r in results
                ],
            }
        ),
        flush=True,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
