"""
Graph Agent — encapsulates the Neo4j knowledge graph context retrieval.
"""

import logging
from typing import List, Optional
from app.graph.graph_retrieval import GraphRetrievalService

logger = logging.getLogger(__name__)


class GraphAgent:
    """Wraps GraphRetrievalService to provide structured semantic knowledge maps."""

    def __init__(self):
        self.retrieval_service = GraphRetrievalService()

    async def retrieve(
        self,
        query: str,
        tenant_id: str,
        permitted_doc_ids: Optional[List[str]] = None,
    ) -> str:
        """Fetch 1-hop subgraphs matching query entities from Neo4j."""
        try:
            facts = await self.retrieval_service.retrieve_context(
                query=query,
                tenant_id=tenant_id,
                permitted_doc_ids=permitted_doc_ids,
            )
            return facts
        except Exception as e:
            logger.error(f"GraphAgent retrieval failed: {e}")
            return ""
