import os
from pathlib import Path

import uvicorn
from dotenv import load_dotenv
from core.rtms_metrics import DEFAULT_RTMS_METRICS_FILE

from .ingest import Ingest
from .webhook import create_app


def main():
    load_dotenv()
    load_dotenv("env")
    secret = os.getenv("ZM_RTMS_WEBHOOK_SECRET") or os.getenv("ZM_WEBHOOK_SECRET")
    key = os.getenv("ZM_PRIVATE_KEY")
    if not all((secret, key, os.getenv("ZM_RTMS_CLIENT"), os.getenv("ZM_RTMS_SECRET"))):
        raise SystemExit("RTMS requires webhook secret, private key, client ID, and client secret")

    import rtms

    ingest = Ingest(os.environ.get("BASE_SERVER_URL", "ws://127.0.0.1:8000/ws/transcribe"), key)
    uvicorn.run(
        create_app(
            rtms,
            secret,
            ingest,
            metrics_file=Path(os.getenv("ZM_RTMS_METRICS_FILE", DEFAULT_RTMS_METRICS_FILE)),
        ),
        host=os.environ.get("ZM_RTMS_HOST", "0.0.0.0"),
        port=int(os.environ.get("ZM_RTMS_PORT", os.environ.get("PORT", "8080"))),
    )


if __name__ == "__main__":
    main()
