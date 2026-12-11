"""Supervise the API and optional Zoom bridge inside the container."""

import os
import signal
import subprocess
import sys
import threading
import time


def main():
    stopping = threading.Event()
    for sig in (signal.SIGINT, signal.SIGTERM):
        signal.signal(sig, lambda *_: stopping.set())

    enable_zoom = os.environ.get("ZOOM_RTMS_ENABLED", "auto").lower()
    zoom_configured = bool(os.environ.get("ZM_PRIVATE_KEY"))
    zoom_requested = enable_zoom in {"1", "true"} or (enable_zoom == "auto" and zoom_configured)
    if zoom_requested:
        subprocess.run([sys.executable, "-c", "import rtms"], check=True)

    api_command = [
        sys.executable, "-m", "uvicorn", "main:app", "--host", "0.0.0.0",
        "--ws", "websockets-sansio", "--timeout-graceful-shutdown", "15",
    ]
    if os.environ.get("REDIS_URL", "").strip().lower() in {"", "null", "none"}:
        api_command.extend(["--workers", "1"])
    api = subprocess.Popen(api_command)
    zoom = None
    next_launch = 0.0
    delay = 1
    try:
        while api.poll() is None and not stopping.is_set():
            now = time.monotonic()
            if zoom is not None and zoom.poll() is not None:
                print(f"Zoom bridge exited ({zoom.returncode}); retrying in {delay}s", flush=True)
                zoom = None
                next_launch = now + delay
                delay = min(delay * 2, 30)
            if zoom_requested and zoom is None and now >= next_launch:
                zoom = subprocess.Popen([sys.executable, "-m", "integrations.zoom_rtms"])
                started = now
            if zoom is not None and now - started > 30:
                delay = 1
            stopping.wait(0.25)
        return api.returncode or 0
    finally:
        for child in (zoom, api):
            if child is not None and child.poll() is None:
                child.terminate()
        deadline = time.monotonic() + 20
        for child in (zoom, api):
            if child is not None:
                try:
                    child.wait(timeout=max(0, deadline - time.monotonic()))
                except subprocess.TimeoutExpired:
                    child.kill()
                    child.wait()


if __name__ == "__main__":
    raise SystemExit(main())
