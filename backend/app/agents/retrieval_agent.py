"""
Retrieval Agent — encapsulates the hybrid vector-keyword semantic search logic.
"""

import logging
from typing import List, Optional
from sqlalchemy.ext.asyncio import AsyncSession

from app.ingestion.embedder import generate_single_embedding
from app.retrieval.hybrid import HybridSearchService
from app.retrieval.vector_search import SearchResult

logger = logging.getLogger(__name__)


class RetrievalAgent:
    """Wraps HybridSearchService into a standardized multi-agent context block."""

    def __init__(self, db: AsyncSession):
        self.search_service = HybridSearchService(db)

    async def retrieve(
        self,
        query: str,
        tenant_id: str,
        permitted_doc_ids: Optional[List[str]] = None,
        top_k: int = 5,
    ) -> List[SearchResult]:
        """Fetch matching document chunks using hybrid search."""
        try:
            query_embedding = await generate_single_embedding(query)
            # Query a larger candidate pool to ensure we have enough results after filtering
            fetch_k = top_k * 4 if permitted_doc_ids is not None else top_k
            results = await self.search_service.search(
                query=query,
                query_embedding=query_embedding,
                tenant_id=tenant_id,
                top_k=fetch_k,
            )

            if permitted_doc_ids is not None:
                permitted_set = set(permitted_doc_ids)
                results = [r for r in results if str(r.document_id) in permitted_set]

            return results[:top_k]
        except Exception as e:
            logger.error(f"RetrievalAgent retrieval failed: {e}")
            return []
