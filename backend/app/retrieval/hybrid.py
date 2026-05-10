"""
Hybrid search service — fuses Vector search (Qdrant) and Keyword search (PostgreSQL)
using Reciprocal Rank Fusion (RRF) for optimal retrieval accuracy.
"""

import logging
from typing import List, Dict

from sqlalchemy.ext.asyncio import AsyncSession

from app.retrieval.vector_search import VectorSearchService, SearchResult
from app.retrieval.keyword_search import KeywordSearchService

logger = logging.getLogger(__name__)


class HybridSearchService:
    """Orchestrates hybrid vector + keyword search and fuses results with RRF."""

    def __init__(self, db: AsyncSession):
        self.db = db
        self.vector_service = VectorSearchService()
        self.keyword_service = KeywordSearchService(db)

    async def search(
        self,
        query: str,
        query_embedding: List[float],
        tenant_id: str,
        top_k: int = 5,
        rrf_k: int = 60,
    ) -> List[SearchResult]:
        """
        Perform vector and keyword searches in parallel, then fuse results using RRF.

        Args:
            query: Raw query string (for keyword search).
            query_embedding: Vector embedding of query (for vector search).
            tenant_id: Organization tenant ID for isolation.
            top_k: Number of final fused results to return.
            rrf_k: RRF constant (default 60).
        """
        if not query.strip():
            return []

        # 1. Fetch vector search results (fetch more than top_k to have better fusion)
        vector_results = []
        try:
            vector_results = await self.vector_service.search(
                query_embedding=query_embedding,
                tenant_id=tenant_id,
                top_k=top_k * 2,
            )
        except Exception as e:
            logger.error(f"Vector search failed during hybrid: {e}")

        # 2. Fetch keyword search results
        keyword_results = []
        try:
            keyword_results = await self.keyword_service.search(
                query=query,
                tenant_id=tenant_id,
                top_k=top_k * 2,
            )
        except Exception as e:
            logger.error(f"Keyword search failed during hybrid: {e}")

        # If one fails completely, return the other
        if not vector_results:
            return keyword_results[:top_k]
        if not keyword_results:
            return vector_results[:top_k]

        # 3. Reciprocal Rank Fusion (RRF)
        rrf_scores: Dict[str, float] = {}
        # Keep track of the original search result objects to reconstruct them later
        result_map: Dict[str, SearchResult] = {}

        # Process vector ranks
        for rank, result in enumerate(vector_results):
            chunk_id = result.chunk_id
            result_map[chunk_id] = result
            # RRF Formula: 1 / (k + rank)
            rrf_scores[chunk_id] = rrf_scores.get(chunk_id, 0.0) + (1.0 / (rrf_k + (rank + 1)))

        # Process keyword ranks
        for rank, result in enumerate(keyword_results):
            chunk_id = result.chunk_id
            result_map[chunk_id] = result
            rrf_scores[chunk_id] = rrf_scores.get(chunk_id, 0.0) + (1.0 / (rrf_k + (rank + 1)))

        # 4. Sort and build final results list
        sorted_chunks = sorted(rrf_scores.items(), key=lambda x: x[1], reverse=True)

        final_results = []
        for chunk_id, score in sorted_chunks[:top_k]:
            orig_result = result_map[chunk_id]
            # Create a new search result with the fused score
            final_results.append(
                SearchResult(
                    chunk_id=orig_result.chunk_id,
                    document_id=orig_result.document_id,
                    document_name=orig_result.document_name,
                    content=orig_result.content,
                    score=score,
                    metadata=orig_result.metadata,
                )
            )

        logger.info(
            f"Hybrid search fused {len(vector_results)} vector and {len(keyword_results)} "
            f"keyword results into {len(final_results)} top-level outputs."
        )

        return final_results
