import asyncio
import base64
import json
import logging
import time
from contextlib import suppress
from urllib.parse import quote

import httpx
import jwt
from websockets.asyncio.client import connect
from websockets.exceptions import WebSocketException

logger = logging.getLogger(__name__)
END = None


class Ingest:
    def __init__(self, base_url: str, private_key: str):
        self.base_url = base_url.rstrip("/")
        self.private_key = private_key.replace("\\n", "\n")

    def token(self, host_id: str, meeting_id: str, action: str = "ingest") -> str:
        now = int(time.time())
        return jwt.encode(
            {
                "iss": "zoom-rtms-service",
                "aud": "python-backend",
                "iat": now,
                "exp": now + 300,
                "zoom_host_id": host_id,
                "resource": meeting_id,
                "action": action,
            },
            self.private_key,
            algorithm="RS256",
        )

    async def revoke(self, meeting_id: str, host_id: str) -> None:
        async with httpx.AsyncClient(timeout=10, trust_env=False) as client:
            http_url = self.base_url.removesuffix("/ws/transcribe")
            http_url = http_url.replace("wss://", "https://", 1).replace("ws://", "http://", 1)
            response = await client.post(
                f"{http_url}/api/internal/zoom-rtms/revoke/{quote(meeting_id, safe='')}",
                headers={"Authorization": f"Bearer {self.token(host_id, meeting_id, 'revoke')}"},
            )
            response.raise_for_status()

    async def forward(self, stream, resumed: bool) -> None:
        url = f"{self.base_url}/zoom/{quote(stream.meeting_id, safe='')}"
        delay = 1
        pending = None
        ending = False
        while True:
            try:
                headers = {"Authorization": f"Bearer {self.token(stream.host_id, stream.meeting_id)}"}
                async with connect(url, additional_headers=headers, proxy=None, close_timeout=2) as ws:
                    await ws.send(json.dumps({
                        "type": "session_reconnected" if resumed else "session_start",
                        "payload": {"meeting_uuid": stream.meeting_id, "streamId": stream.stream_id},
                    }))
                    resumed = True
                    retry_start = time.monotonic()
                    closed = asyncio.create_task(ws.wait_closed())
                    try:
                        while not ending:
                            if pending is None:
                                receive = asyncio.create_task(stream.audio.get())
                                try:
                                    done, _ = await asyncio.wait(
                                        {receive, closed}, return_when=asyncio.FIRST_COMPLETED
                                    )
                                    if receive in done:
                                        pending = receive.result()
                                        ending = pending is END
                                    else:
                                        break
                                finally:
                                    receive.cancel()
                                    with suppress(asyncio.CancelledError):
                                        await receive
                            if not ending:
                                speaker, audio = pending
                                await ws.send(json.dumps({
                                    "userName": speaker, "audio": base64.b64encode(audio).decode("ascii"),
                                }))
                                pending = None
                        if ending:
                            await ws.send('{"type":"session_end"}')
                            return
                    finally:
                        closed.cancel()
                        with suppress(asyncio.CancelledError):
                            await closed
                    if time.monotonic() - retry_start > 10:
                        delay = 1
            except (OSError, TimeoutError, WebSocketException) as exc:
                logger.warning("Translation ingest for stream %s disconnected: %s", stream.stream_id, exc)
            await asyncio.sleep(delay)
            delay = min(delay * 2, 30)
