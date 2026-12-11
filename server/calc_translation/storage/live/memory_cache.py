"""Bounded transcript history for a single API process."""

import json
from collections import OrderedDict
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field

from calc_translation.config import settings

MEBIBYTE = 1024 * 1024


@dataclass
class LanguageHistory:
    messages: OrderedDict[str, bytes] = field(default_factory=OrderedDict)
    size: int = 0


class MemoryTranscriptCache:
    """Use the same message and export contract as the Redis transcript cache."""

    def __init__(self, max_size_mb: int = settings.MAX_CACHE_MB, total_size_mb: int = settings.MAX_MEMORY_CACHE_MB):
        self._language_limit = max_size_mb * MEBIBYTE
        self._total_limit = total_size_mb * MEBIBYTE
        self._total_size = 0
        self._history: OrderedDict[tuple[str, str], LanguageHistory] = OrderedDict()

    async def ping(self):
        pass

    async def close(self):
        self._history.clear()
        self._total_size = 0

    def _evict_oldest(self, key: tuple[str, str]):
        group = self._history[key]
        _, message = group.messages.popitem(last=False)
        group.size -= len(message)
        self._total_size -= len(message)
        if not group.messages:
            del self._history[key]

    async def process_message(self, session_id: str, language_code: str, payload: dict):
        message_id = payload.get("message_id")
        if not language_code or not message_id:
            return

        if not payload.get("speaker"):
            payload["speaker"] = "Backfill"
        key = (session_id, language_code)
        group = self._history.get(key)
        previous = group.messages.get(message_id) if group else None
        if previous is None:
            if payload.get("isfinalize") is not True:
                return
        elif payload.get("type") == "correction" or payload.get("is_backfill"):
            pass
        elif payload.get("type") == "status_update":
            payload = {**json.loads(previous), **payload}
        else:
            return

        encoded = json.dumps(payload, separators=(",", ":")).encode("utf-8")
        if group is None:
            group = self._history[key] = LanguageHistory()
        difference = len(encoded) - len(previous or b"")
        group.messages[message_id] = encoded
        group.size += difference
        self._total_size += difference
        self._history.move_to_end(key)
        while group.size > self._language_limit and key in self._history:
            self._evict_oldest(key)
        while self._history and self._total_size > self._total_limit:
            self._evict_oldest(next(iter(self._history)))

    async def get_history(self, session_id: str, language_code: str) -> list[dict]:
        group = self._history.get((session_id, language_code))
        return [json.loads(message) for message in group.messages.values()] if group else []

    async def get_message(self, session_id: str, language_code: str, message_id: str) -> dict | None:
        group = self._history.get((session_id, language_code))
        message = group.messages.get(message_id) if group else None
        return json.loads(message) if message else None

    async def clear_language_cache(self, session_id: str, language_code: str):
        group = self._history.pop((session_id, language_code), None)
        if group:
            self._total_size -= group.size

    def _languages(self, session_id: str) -> list[str]:
        return [language for meeting, language in self._history if meeting == session_id]

    async def flush_history(
        self, session_id: str, save_language: Callable[[str, list[dict]], Awaitable[None]]
    ):
        for language in self._languages(session_id):
            history = await self.get_history(session_id, language)
            if history:
                await save_language(language, history)
                await self.clear_language_cache(session_id, language)

    async def discard_history(self, session_id: str):
        for language in self._languages(session_id):
            await self.clear_language_cache(session_id, language)

    async def get_usage_stats(self, top_n: int = 10) -> dict:
        entries = sorted(self._history.items(), key=lambda item: item[1].size, reverse=True)
        return {
            "total_bytes": self._total_size,
            "total_mb": round(self._total_size / MEBIBYTE, 2),
            "top_entries": [
                {"session_id": session_id, "language_code": language, "size_bytes": group.size}
                for (session_id, language), group in entries[:top_n]
            ],
        }
