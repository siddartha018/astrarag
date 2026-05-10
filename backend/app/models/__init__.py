"""
Models package — imports all SQLAlchemy models for Alembic auto-detection.
"""

from app.models.base import TenantMixin, TimestampMixin
from app.models.tenant import Tenant
from app.models.user import User
from app.models.knowledge_base import KnowledgeBase, user_kb_permissions
from app.models.document import Document
from app.models.chunk import Chunk
from app.models.conversation import Conversation
from app.models.message import Message
from app.models.memory import Memory
from app.models.evaluation import Evaluation

__all__ = [
    "TenantMixin",
    "TimestampMixin",
    "Tenant",
    "User",
    "KnowledgeBase",
    "user_kb_permissions",
    "Document",
    "Chunk",
    "Conversation",
    "Message",
    "Memory",
    "Evaluation",
]
