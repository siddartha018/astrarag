"""
Redis Short-Term Memory Cache — caches the last few turns of a conversation
to serve immediate context with sub-millisecond latencies, falling back to PostgreSQL.
"""

import json
import logging
from typing import List, Dict, Any, Optional
import redis.asyncio as redis

from app.core.config import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()


class RedisShortTermMemory:
    """Caching layer for short-term conversational turns backed by Redis."""

    def __init__(self):
        # Fallback if REDIS_URL isn't explicitly defined in settings or defaults to localhost
        redis_url = getattr(settings, "REDIS_URL", "redis://localhost:6379/0")
        try:
            self.client = redis.from_url(redis_url, decode_responses=True)
            self.available = True
        except Exception as e:
            logger.warning(f"Failed to connect to Redis memory: {e}. Falling back to PostgreSQL.")
            self.available = False

    async def get_history(self, conversation_id: str, limit: int = 10) -> Optional[List[Dict[str, Any]]]:
        """Fetch cached conversation history. Returns None on cache miss or Redis error."""
        if not self.available:
            return None

        key = f"astrarag:short_term_memory:{conversation_id}"
        try:
            data = await self.client.get(key)
            if data:
                logger.info(f"Redis memory cache HIT for conversation: {conversation_id}")
                messages = json.loads(data)
                return messages[-limit:]
        except Exception as e:
            logger.warning(f"Redis short term get failed: {e}")
            self.available = False
        return None

    async def set_history(self, conversation_id: str, messages: List[Dict[str, Any]], ttl_seconds: int = 1800) -> None:
        """Cache conversation history list in Redis with a 30-minute Time To Live."""
        if not self.available:
            return

        key = f"astrarag:short_term_memory:{conversation_id}"
        try:
            # Only serialize minimal message fields to conserve memory
            serialized_messages = []
            for msg in messages:
                serialized_messages.append({
                    "role": msg.get("role"),
                    "content": msg.get("content"),
                    "created_at": str(msg.get("created_at")) if msg.get("created_at") else None
                })

            await self.client.set(
                name=key,
                value=json.dumps(serialized_messages),
                ex=ttl_seconds,
            )
            logger.info(f"Redis memory cache SET for conversation {conversation_id} with TTL {ttl_seconds}s")
        except Exception as e:
            logger.warning(f"Redis short term set failed: {e}")
            self.available = False
            
    async def clear_history(self, conversation_id: str) -> None:
        """Evict cached history on conversation updates or deletes."""
        if not self.available:
            return

        key = f"astrarag:short_term_memory:{conversation_id}"
        try:
            await self.client.delete(key)
            logger.info(f"Redis memory cache cleared for conversation {conversation_id}")
        except Exception as e:
            logger.warning(f"Redis clear history failed: {e}")
            self.available = False
            
    async def close(self) -> None:
        """Gracefully release Redis connections."""
        if self.available:
            try:
                await self.client.close()
            except Exception:
                pass
