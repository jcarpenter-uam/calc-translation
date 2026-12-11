"""Redis Pub/Sub transport for meeting events and owner controls."""

import asyncio
import json
import logging

from calc_translation.observability.logging_setup import log_step

logger = logging.getLogger(__name__)


async def publish(redis, channel: str, message: dict):
    await redis.publish(channel, json.dumps(message, separators=(",", ":")))


async def listen(redis, events_pattern, control_channel, instance_id, on_event, on_control):
    pubsub = redis.pubsub()
    try:
        await pubsub.psubscribe(events_pattern)
        await pubsub.subscribe(control_channel)
        logger.info("Redis pubsub started for instance %s", instance_id)
        while True:
            message = await pubsub.get_message(
                ignore_subscribe_messages=True, timeout=1.0
            )
            if not message:
                await asyncio.sleep(0.05)
                continue

            msg_type = message.get("type")
            data = message.get("data")
            if not data:
                continue

            try:
                parsed = json.loads(data)
            except json.JSONDecodeError:
                continue
            if not isinstance(parsed, dict):
                continue

            if msg_type == "pmessage":
                sender_instance = parsed.get("sender_instance")
                if sender_instance == instance_id:
                    continue
                session_id = parsed.get("session_id")
                payload = parsed.get("payload")
                if session_id and isinstance(payload, dict):
                    await on_event(session_id, payload, parsed.get("shared_two_way_mode"))

            elif msg_type == "message":
                await on_control(parsed)
    except asyncio.CancelledError:
        with log_step("CONN-MANAGER"):
            logger.info("Redis pubsub loop cancelled.")
        raise
    finally:
        await pubsub.aclose()
