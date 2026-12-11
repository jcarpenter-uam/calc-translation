"""Process-local receiver leases and revocation markers."""

import time


class MemoryReceiverState:
    """Operations do not yield while updating leases, so ownership changes are atomic."""

    def __init__(self):
        self._leases: dict[str, tuple[str, float]] = {}
        self._markers: set[str] = set()

    async def get(self, key: str) -> str | None:
        lease = self._leases.get(key)
        if lease is not None:
            if lease[1] > time.monotonic():
                return lease[0]
            del self._leases[key]
        return None

    async def set(self, key: str, value: str, *, ex: int | None = None, nx: bool = False) -> bool:
        if ex is None:
            self._markers.add(key)
            return True
        if nx:
            now = time.monotonic()
            for expired in [item for item, (_, until) in self._leases.items() if until <= now]:
                del self._leases[expired]
            if key in self._leases:
                return False
        self._leases[key] = (value, time.monotonic() + ex)
        return True

    async def exists(self, key: str) -> bool:
        return key in self._markers or await self.get(key) is not None

    async def renew(self, key: str, owner: str, ttl_seconds: int) -> bool:
        if await self.get(key) != owner:
            return False
        await self.set(key, owner, ex=ttl_seconds)
        return True

    async def release(self, key: str, owner: str) -> bool:
        if await self.get(key) != owner:
            return False
        del self._leases[key]
        return True

    async def aclose(self):
        self._leases.clear()
        self._markers.clear()
