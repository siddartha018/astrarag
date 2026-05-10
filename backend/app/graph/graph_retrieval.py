"""
Graph retrieval service — extracts entities mentioned in user queries,
fetches the relevant subgraph from Neo4j, and formats it as high-context text.
"""

import logging
from typing import List, Set, Dict, Any, Optional
from pydantic import BaseModel, Field

from app.core.llm import llm_client

from app.core.config import get_settings
from app.graph.neo4j_client import get_neo4j_client

logger = logging.getLogger(__name__)
settings = get_settings()


class QueryEntities(BaseModel):
    entities: List[str] = Field(description="List of raw entity names identified in the query text.")


class GraphRetrievalService:
    """Orchestrates structured subgraph retrieval to supplement vector/hybrid RAG."""

    def __init__(self):
        self.neo4j = get_neo4j_client()

    async def retrieve_context(
        self,
        query: str,
        tenant_id: str,
        permitted_doc_ids: Optional[List[str]] = None,
        max_entities: int = 5,
    ) -> str:
        """
        Identify entities in the query, fetch their 1-hop neighbors from Neo4j,
        and format as readable context strings. Strictly isolated by tenant_id.
        """
        if not self.neo4j.available or not query.strip():
            return ""

        try:
            # 1. Identify entities mentioned in the query using Gemini
            entity_extraction_prompt = (
                "You are an NLP entity extractor. Identify important nouns/entities (such as people, "
                "technologies, companies, concepts, locations) in the query below. Return them in raw form.\n\n"
                f"QUERY:\n{query}"
            )
            extracted = await llm_client.generate_structured_output(
                prompt=entity_extraction_prompt,
                response_schema=QueryEntities,
                temperature=0.0,
            )
            query_entities = [e.strip() for e in extracted.entities if e.strip()][:max_entities]

            if not query_entities:
                logger.info(f"No entities identified in query: '{query}'")
                return ""

            logger.info(f"Extracted entities from query: {query_entities}")

            # 2. Match entities and fetch 1-hop connections from Neo4j
            # We match nodes whose names are similar to extracted names (case-insensitive fuzzy match)
            subgraph_facts: Set[str] = set()

            for entity_name in query_entities:
                # Cypher query to find matching entity and its relations, restricting to permitted document IDs if supplied
                if permitted_doc_ids is not None:
                    cypher = (
                        "MATCH (e:Entity {tenant_id: $tenant_id}) "
                        "WHERE toLower(e.name) CONTAINS toLower($entity_name) "
                        "  AND any(doc_id IN e.document_ids WHERE doc_id IN $permitted_doc_ids) "
                        "MATCH (e)-[r]->(neighbor:Entity {tenant_id: $tenant_id}) "
                        "WHERE any(doc_id IN neighbor.document_ids WHERE doc_id IN $permitted_doc_ids) "
                        "RETURN e.name AS source, e.type AS source_type, "
                        "       type(r) AS relation_type, r.description AS description, "
                        "       neighbor.name AS target, neighbor.type AS target_type "
                        "LIMIT 10"
                    )
                else:
                    cypher = (
                        "MATCH (e:Entity {tenant_id: $tenant_id}) "
                        "WHERE toLower(e.name) CONTAINS toLower($entity_name) "
                        "MATCH (e)-[r]->(neighbor:Entity {tenant_id: $tenant_id}) "
                        "RETURN e.name AS source, e.type AS source_type, "
                        "       type(r) AS relation_type, r.description AS description, "
                        "       neighbor.name AS target, neighbor.type AS target_type "
                        "LIMIT 10"
                    )

                records = await self.neo4j.run_query(
                    cypher,
                    {
                        "tenant_id": tenant_id,
                        "entity_name": entity_name,
                        "permitted_doc_ids": permitted_doc_ids or [],
                    }
                )

                for r in records:
                    fact = (
                        f"[{r['source_type']}] {r['source']} —({r['relation_type']})→ "
                        f"[{r['target_type']}] {r['target']} "
                        f"(Relationship: {r.get('description', 'related to')})"
                    )
                    subgraph_facts.add(fact)

            if not subgraph_facts:
                return ""

            formatted_subgraph = "\n".join(sorted(list(subgraph_facts)))
            logger.info(f"Retrieved {len(subgraph_facts)} graph facts for query: '{query}'")
            return f"Relevant Knowledge Graph Facts:\n{formatted_subgraph}"

        except Exception as e:
            logger.error(f"Graph context retrieval failed: {e}")
            return ""
