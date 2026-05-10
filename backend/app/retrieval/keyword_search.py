"""
Keyword search service — performs PostgreSQL full-text search (BM25)
on document chunks with strict tenant isolation.
"""

import logging
from typing import List

from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.chunk import Chunk
from app.models.document import Document
from app.retrieval.vector_search import SearchResult

logger = logging.getLogger(__name__)


class KeywordSearchService:
    """Handles full-text keyword search in PostgreSQL."""

    def __init__(self, db: AsyncSession):
        self.db = db

    async def search(
        self,
        query: str,
        tenant_id: str,
        top_k: int = 5,
    ) -> List[SearchResult]:
        """
        Perform a full-text search (FTS) on chunks matching the query.
        Strictly isolated by tenant_id.
        """
        if not query.strip():
            return []

        try:
            # PostgreSQL full-text search query
            # We use websearch_to_tsquery for natural language, or plainto_tsquery
            tsquery = func.websearch_to_tsquery("english", query)
            tsvector = func.to_tsvector("english", Chunk.content)

            # Calculate rank (using ts_rank)
            rank = func.ts_rank(tsvector, tsquery)

            # Build query joining Chunk and Document (to get the filename)
            stmt = (
                select(Chunk, Document, rank)
                .join(Document, Chunk.document_id == Document.id)
                .where(
                    Chunk.tenant_id == tenant_id,
                    tsvector.op("@@")(tsquery),
                )
                .order_by(rank.desc())
                .limit(top_k)
            )

            result = await self.db.execute(stmt)
            rows = result.all()

            search_results = []
            for chunk, document, score in rows:
                search_results.append(
                    SearchResult(
                        chunk_id=str(chunk.id),
                        document_id=str(document.id),
                        document_name=document.filename,
                        content=chunk.content,
                        score=float(score),
                        metadata=chunk.chunk_metadata or {},
                    )
                )

            logger.info(
                f"Keyword search returned {len(search_results)} results for query: '{query}'"
            )
            return search_results

        except Exception as e:
            logger.error(f"Keyword search failed: {e}")
            return []
