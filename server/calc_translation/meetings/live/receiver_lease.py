"""Receiver ownership across reconnects, backed by Redis or local memory."""

import asyncio
import logging
import uuid
from typing import Optional

from calc_translation.config import settings
from redis import asyncio as aioredis

from calc_translation.storage.live.memory_receiver import MemoryReceiverState

logger = logging.getLogger(__name__)

RECEIVER_REDIS = (
    aioredis.from_url(settings.REDIS_URL, encoding="utf-8", decode_responses=True)
    if settings.REDIS_URL else MemoryReceiverState()
)


class ReceiverLease:
    def __init__(
        self,
        session_id: str,
        owner_instance: str,
        ttl_seconds: int = settings.RECEIVER_LEASE_TTL_SECONDS,
        heartbeat_interval: int = settings.RECEIVER_LEASE_HEARTBEAT_SECONDS,
    ):
        self.session_id = session_id
        self.owner_instance = owner_instance
        self.ttl_seconds = ttl_seconds
        self.heartbeat_interval = heartbeat_interval
        self._token = str(uuid.uuid4())
        self.owner_value = f"{self.owner_instance}:{self._token}"
        self.key = f"{settings.REDIS_KEY_PREFIX}:receiver:lease:{self.session_id}"
        self._heartbeat_task: Optional[asyncio.Task] = None

    async def _compare_and_expire(self) -> bool:
        if isinstance(RECEIVER_REDIS, MemoryReceiverState):
            return await RECEIVER_REDIS.renew(self.key, self.owner_value, self.ttl_seconds)
        lua = """
        if redis.call('get', KEYS[1]) == ARGV[1] then
            return redis.call('expire', KEYS[1], tonumber(ARGV[2]))
        else
            return 0
        end
        """
        result = await RECEIVER_REDIS.eval(
            lua, 1, self.key, self.owner_value, str(self.ttl_seconds)
        )
        return bool(result)

    async def _compare_and_delete(self) -> bool:
        if isinstance(RECEIVER_REDIS, MemoryReceiverState):
            return await RECEIVER_REDIS.release(self.key, self.owner_value)
        lua = """
        if redis.call('get', KEYS[1]) == ARGV[1] then
            return redis.call('del', KEYS[1])
        else
            return 0
        end
        """
        result = await RECEIVER_REDIS.eval(lua, 1, self.key, self.owner_value)
        return bool(result)

    async def acquire(self, wait_timeout_seconds: int = 6) -> bool:
        deadline = asyncio.get_running_loop().time() + wait_timeout_seconds
        while asyncio.get_running_loop().time() < deadline:
            current = await RECEIVER_REDIS.get(self.key)
            if current == self.owner_value and await self._compare_and_expire():
                return True

            acquired = await RECEIVER_REDIS.set(
                self.key, self.owner_value, ex=self.ttl_seconds, nx=True
            )
            if acquired:
                return True

            await asyncio.sleep(0.5)
        return False

    async def start_heartbeat(self):
        if self._heartbeat_task:
            return

        async def _heartbeat():
            try:
                while True:
                    await asyncio.sleep(self.heartbeat_interval)
                    ok = await self._compare_and_expire()
                    if not ok:
                        logger.warning(
                            f"Receiver lease lost for session {self.session_id}. "
                            "Another instance may have taken ownership."
                        )
                        break
            except asyncio.CancelledError:
                pass

        self._heartbeat_task = asyncio.create_task(_heartbeat())

    async def stop(self, release: bool = True):
        if self._heartbeat_task:
            self._heartbeat_task.cancel()
            try:
                await self._heartbeat_task
            except asyncio.CancelledError:
                pass
            self._heartbeat_task = None

        if release:
            await self._compare_and_delete()
