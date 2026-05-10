"""
Document service — business logic for document management.
"""

import logging
import uuid
from typing import List, Optional

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.document import Document
from app.models.chunk import Chunk
from app.retrieval.vector_search import VectorSearchService

logger = logging.getLogger(__name__)


class DocumentService:
    """Handles document CRUD operations with tenant isolation."""

    def __init__(self, db: AsyncSession):
        self.db = db

    async def list_documents(
        self,
        tenant_id: str,
        user_id: str,
        role: str,
        skip: int = 0,
        limit: int = 50,
        knowledge_base_id: Optional[str] = None,
    ) -> tuple[List[Document], int]:
        """
        List documents for a tenant with pagination, optionally filtered by KB segment.
        Enforces user role access levels for non-admins.

        Returns:
            Tuple of (documents, total_count).
        """
        kb_uuid = None
        if knowledge_base_id and knowledge_base_id != "null":
            try:
                kb_uuid = uuid.UUID(knowledge_base_id)
            except ValueError:
                pass

        # Build base queries
        try:
            t_id = uuid.UUID(tenant_id)
        except ValueError:
            return [], 0

        query = select(Document).where(Document.tenant_id == t_id)
        count_query = select(func.count(Document.id)).where(Document.tenant_id == t_id)

        # Enforce permission bounds for non-admin employees
        if role != "admin":
            permitted_ids = await self.get_user_permitted_document_ids(user_id, tenant_id, role)
            permitted_uuids = []
            for p_id in permitted_ids:
                try:
                    permitted_uuids.append(uuid.UUID(p_id))
                except ValueError:
                    continue
            query = query.where(Document.id.in_(permitted_uuids))
            count_query = count_query.where(Document.id.in_(permitted_uuids))

        if knowledge_base_id:
            if knowledge_base_id == "null":
                query = query.where(Document.knowledge_base_id == None)
                count_query = count_query.where(Document.knowledge_base_id == None)
            elif kb_uuid:
                query = query.where(Document.knowledge_base_id == kb_uuid)
                count_query = count_query.where(Document.knowledge_base_id == kb_uuid)

        # Get total count
        count_result = await self.db.execute(count_query)
        total = count_result.scalar()

        # Get documents
        result = await self.db.execute(
            query.order_by(Document.created_at.desc())
            .offset(skip)
            .limit(limit)
        )
        documents = result.scalars().all()

        return documents, total

    async def get_document(
        self, document_id: str, tenant_id: str
    ) -> Optional[Document]:
        """Get a single document — tenant-scoped."""
        result = await self.db.execute(
            select(Document).where(
                Document.id == document_id,
                Document.tenant_id == tenant_id,
            )
        )
        return result.scalar_one_or_none()

    async def delete_document(
        self, document_id: str, tenant_id: str
    ) -> bool:
        """
        Delete a document and all its chunks — tenant-scoped.

        Also removes vectors from Qdrant.
        """
        doc = await self.get_document(document_id, tenant_id)
        if doc is None:
            return False

        # Delete vectors from Qdrant
        vector_service = VectorSearchService()
        await vector_service.delete_by_document(document_id, tenant_id)

        # Delete from PostgreSQL (cascades to chunks)
        await self.db.execute(
            delete(Document).where(
                Document.id == document_id,
                Document.tenant_id == tenant_id,
            )
        )
        await self.db.flush()

        logger.info(f"Deleted document {document_id} for tenant {tenant_id}")
        return True

    async def get_user_permitted_document_ids(
        self, user_id: str, tenant_id: str, role: str
    ) -> List[str]:
        """
        Get the list of document IDs that the user has permission to access.
        - Admins have access to ALL documents in the tenant.
        - Non-admins have access to:
          1. Documents with knowledge_base_id is NULL (global public files).
          2. Documents belonging to a KnowledgeBase that the user has been mapped to.
        """
        import uuid
        from app.models.user import User
        from app.models.knowledge_base import KnowledgeBase

        try:
            u_id = uuid.UUID(user_id)
            t_id = uuid.UUID(tenant_id)
        except ValueError:
            return []

        if role == "admin":
            # Admin gets everything
            stmt = select(Document.id).where(Document.tenant_id == t_id)
            res = await self.db.execute(stmt)
            ids = res.scalars().all()
            return [str(i) for i in ids]

        # Non-admin
        # 1. Fetch document IDs with knowledge_base_id IS NULL
        stmt_global = select(Document.id).where(Document.tenant_id == t_id, Document.knowledge_base_id == None)
        res_global = await self.db.execute(stmt_global)
        global_ids = res_global.scalars().all()

        # 2. Fetch document IDs belonging to assigned KBs
        stmt_assigned = (
            select(Document.id)
            .join(KnowledgeBase, Document.knowledge_base_id == KnowledgeBase.id)
            .join(KnowledgeBase.users)
            .where(
                Document.tenant_id == t_id,
                User.id == u_id
            )
        )
        res_assigned = await self.db.execute(stmt_assigned)
        assigned_ids = res_assigned.scalars().all()

        all_ids = set(global_ids + assigned_ids)
        return [str(i) for i in all_ids]

