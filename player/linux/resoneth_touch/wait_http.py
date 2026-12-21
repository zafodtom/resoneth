"""Bounded kiosk startup readiness check."""
import time
from urllib.request import ProxyHandler, build_opener


def wait_ready(timeout=20, interval=0.5):
    deadline = time.monotonic() + timeout
    opener = build_opener(ProxyHandler({}))
    while time.monotonic() < deadline:
        try:
            with opener.open("http://127.0.0.1:8765/healthz", timeout=1) as response:
                if response.status == 200 and response.read(64) == b'{"status":"ok"}':
                    return True
        except OSError:
            pass
        time.sleep(interval)
    return False


if __name__ == "__main__":
    raise SystemExit(0 if wait_ready() else 1)
