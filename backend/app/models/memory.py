"""Memory model — long-term memory storage for users."""

import uuid

from sqlalchemy import Column, ForeignKey, String, Text
from sqlalchemy.dialects.postgresql import UUID

from app.core.database import Base
from app.models.base import TenantMixin, TimestampMixin


class Memory(Base, TenantMixin, TimestampMixin):
    __tablename__ = "memories"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    content = Column(Text, nullable=False)
    memory_type = Column(String(50), nullable=False)  # preference / summary / fact

    # Embedding stored in Qdrant (separate collection) for semantic retrieval
    # In Phase 5, we'll add pgvector support here

    def __repr__(self):
        return f"<Memory(id={self.id}, type={self.memory_type})>"
