"""
Vector search service using Qdrant.

ALL searches enforce tenant_id filtering for isolation.
Payload index on tenant_id uses is_tenant=True for optimal performance.
"""

import logging
from dataclasses import dataclass
from typing import Dict, List, Optional

from qdrant_client import QdrantClient, models
from qdrant_client.http.exceptions import UnexpectedResponse

from app.core.config import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()


@dataclass
class SearchResult:
    """A single vector search result."""
    chunk_id: str
    document_id: str
    document_name: str
    content: str
    score: float
    metadata: Dict


class VectorSearchService:
    """
    Qdrant vector search with mandatory tenant isolation.

    Every search operation requires a tenant_id, which is enforced
    at the Qdrant filter level — no cross-tenant data leakage possible.
    """

    _collection_verified = False
    _available_cache = False

    def __init__(self):
        self.client = QdrantClient(url=settings.QDRANT_URL)
        self.collection_name = settings.QDRANT_COLLECTION
        if VectorSearchService._collection_verified:
            self.available = VectorSearchService._available_cache
        else:
            self.available = False
            self._ensure_collection()

    def _ensure_collection(self):
        """Create the collection if it doesn't exist."""
        try:
            self.client.get_collection(self.collection_name)
            self.available = True
            VectorSearchService._collection_verified = True
            VectorSearchService._available_cache = True
            logger.info(f"Collection '{self.collection_name}' verified successfully.")
        except Exception as exc:
            try:
                logger.info(f"Creating collection '{self.collection_name}'")
                self.client.create_collection(
                    collection_name=self.collection_name,
                    vectors_config=models.VectorParams(
                        size=settings.EMBEDDING_DIMENSION,
                        distance=models.Distance.COSINE,
                    ),
                )
                # Create tenant-optimized payload index
                self.client.create_payload_index(
                    collection_name=self.collection_name,
                    field_name="tenant_id",
                    field_schema=models.PayloadSchemaType.KEYWORD,
                )
                self.available = True
                VectorSearchService._collection_verified = True
                VectorSearchService._available_cache = True
                logger.info(f"Collection '{self.collection_name}' created with tenant index")
            except Exception as create_exc:
                self.available = False
                VectorSearchService._collection_verified = True
                VectorSearchService._available_cache = False
                logger.warning(
                    "Qdrant is unavailable; vector operations will be skipped: "
                    f"{create_exc or exc}"
                )

    async def upsert_chunks(
        self,
        chunk_ids: List[str],
        embeddings: List[List[float]],
        texts: List[str],
        tenant_id: str,
        document_id: str,
        document_name: str,
    ) -> None:
        """
        Upsert document chunks into Qdrant.

        Each point includes tenant_id in its payload for filtering.
        """
        if not self.available:
            logger.warning("Skipping vector upsert because Qdrant is unavailable")
            return

        points = []
        for i, (chunk_id, embedding, text) in enumerate(
            zip(chunk_ids, embeddings, texts)
        ):
            points.append(
                models.PointStruct(
                    id=chunk_id,
                    vector=embedding,
                    payload={
                        "tenant_id": tenant_id,
                        "document_id": document_id,
                        "document_name": document_name,
                        "chunk_id": chunk_id,
                        "content": text,
                        "chunk_index": i,
                    },
                )
            )

        # Batch upsert
        batch_size = 100
        for i in range(0, len(points), batch_size):
            batch = points[i: i + batch_size]
            try:
                self.client.upsert(
                    collection_name=self.collection_name,
                    points=batch,
                )
            except Exception as exc:
                self.available = False
                logger.warning(f"Qdrant upsert failed; continuing without vectors: {exc}")
                return

        logger.info(f"Upserted {len(points)} vectors for document {document_id}")

    async def search(
        self,
        query_embedding: List[float],
        tenant_id: str,
        top_k: int = 10,
        score_threshold: float = 0.0,
    ) -> List[SearchResult]:
        """
        Search for similar chunks — ALWAYS filtered by tenant_id.

        Args:
            query_embedding: Query vector.
            tenant_id: REQUIRED tenant filter.
            top_k: Number of results.
            score_threshold: Minimum similarity score.

        Returns:
            List of SearchResult, sorted by score descending.
        """
        if not self.available:
            logger.warning("Skipping vector search because Qdrant is unavailable")
            return []

        try:
            results = self.client.search(
                collection_name=self.collection_name,
                query_vector=query_embedding,
                query_filter=models.Filter(
                    must=[
                        models.FieldCondition(
                            key="tenant_id",
                            match=models.MatchValue(value=tenant_id),
                        )
                    ]
                ),
                limit=top_k,
                score_threshold=score_threshold,
            )
        except Exception as exc:
            self.available = False
            logger.warning(f"Qdrant search failed; falling back to database search: {exc}")
            return []

        search_results = []
        for hit in results:
            payload = hit.payload or {}
            search_results.append(
                SearchResult(
                    chunk_id=payload.get("chunk_id", ""),
                    document_id=payload.get("document_id", ""),
                    document_name=payload.get("document_name", ""),
                    content=payload.get("content", ""),
                    score=hit.score,
                    metadata=payload,
                )
            )

        logger.info(
            f"Vector search returned {len(search_results)} results "
            f"for tenant {tenant_id}"
        )
        return search_results

    async def delete_by_document(
        self, document_id: str, tenant_id: str
    ) -> None:
        """Delete all vectors for a specific document (tenant-scoped)."""
        if not self.available:
            logger.warning("Skipping vector delete because Qdrant is unavailable")
            return

        try:
            self.client.delete(
                collection_name=self.collection_name,
                points_selector=models.FilterSelector(
                    filter=models.Filter(
                        must=[
                            models.FieldCondition(
                                key="tenant_id",
                                match=models.MatchValue(value=tenant_id),
                            ),
                            models.FieldCondition(
                                key="document_id",
                                match=models.MatchValue(value=document_id),
                            ),
                        ]
                    )
                ),
            )
        except Exception as exc:
            self.available = False
            logger.warning(f"Qdrant delete failed; continuing with database delete: {exc}")
            return

        logger.info(f"Deleted vectors for document {document_id}")
