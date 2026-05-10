"""
Long-Term Memory Service — extracts, indexes, and retrieves semantic user-specific
historical preferences, profiles, and facts, persisting them in PostgreSQL.
"""

import logging
import uuid
from typing import List, Optional, Dict, Any
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.llm import llm_client
from pydantic import BaseModel, Field

from app.core.config import get_settings
from app.models.memory import Memory

logger = logging.getLogger(__name__)
settings = get_settings()


class ExtractedMemory(BaseModel):
    is_personal_fact_or_preference: bool = Field(
        description="True if the message contains a lasting personal fact, preference, profile, or setting about the user (e.g. name, job title, coding language preference, system guidelines). False otherwise."
    )
    content: Optional[str] = Field(
        description="The distilled memory statement (e.g. 'User prefers Python for coding questions', 'User's name is Sid'). Return null if is_personal_fact_or_preference is false."
    )
    memory_type: Optional[str] = Field(
        description="Must be 'preference', 'fact', or 'summary'. Return null if is_personal_fact_or_preference is false."
    )


class LongTermMemoryService:
    """Manages extraction, persistence, and contextual lookup of long-term user memories."""

    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_user_memories_context(self, user_id: str, tenant_id: str) -> str:
        """Fetch all long-term memories for a user and format them as system instruction facts."""
        try:
            stmt = select(Memory).where(
                Memory.user_id == uuid.UUID(user_id),
                Memory.tenant_id == tenant_id
            )
            result = await self.db.execute(stmt)
            memories = result.scalars().all()

            if not memories:
                return ""

            facts = [f"- {m.content} (Type: {m.memory_type})" for m in memories]
            return "### User Profile & Preferences (Long-term Memory):\n" + "\n".join(facts)
        except Exception as e:
            logger.error(f"Failed to retrieve user memories: {e}")
            return ""

    async def extract_and_save_memory(
        self,
        query: str,
        user_id: str,
        tenant_id: str,
    ) -> None:
        """
        Analyze a user query using Gemini to detect and extract lasting memories,
        saving them securely in the memories table.
        """
        # Exclude short questions or empty inputs
        if len(query.strip()) < 10:
            return

        prompt = (
            "Analyze the following user chat message. Decide if it expresses a personal fact, "
            "role/profile details, or direct preference that would be valuable to remember "
            "for personalizing future conversations. If so, extract the distilled fact.\n\n"
            "EXAMPLES:\n"
            "- 'I am Siddhartha, a fresher developer' -> {is_personal_fact_or_preference: true, content: 'User is Siddhartha, a fresher developer', memory_type: 'fact'}\n"
            "- 'I prefer concise answers with code snippets' -> {is_personal_fact_or_preference: true, content: 'User prefers concise answers with code snippets', memory_type: 'preference'}\n"
            "- 'How does vector database work?' -> {is_personal_fact_or_preference: false}\n\n"
            f"MESSAGE: '{query}'"
        )

        try:
            extracted = await llm_client.generate_structured_output(
                prompt=prompt,
                response_schema=ExtractedMemory,
                temperature=0.0,
            )
            if extracted.is_personal_fact_or_preference and extracted.content:
                # Check if this memory statement already exists to avoid duplication
                check_stmt = select(Memory).where(
                    Memory.user_id == uuid.UUID(user_id),
                    Memory.content == extracted.content,
                    Memory.tenant_id == tenant_id
                )
                check_res = await self.db.execute(check_stmt)
                existing = check_res.scalar_one_or_none()

                if not existing:
                    memory_record = Memory(
                        user_id=uuid.UUID(user_id),
                        tenant_id=tenant_id,
                        content=extracted.content,
                        memory_type=extracted.memory_type or "preference"
                    )
                    self.db.add(memory_record)
                    await self.db.commit()
                    logger.info(f"Extracted and saved long-term user memory: {extracted.content}")
        except Exception as e:
            logger.error(f"Long term memory extraction failed: {e}")
