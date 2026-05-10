"""
Graph entity and relationship extractor — parses unstructured text chunks
and extracts structured entities & relationships using Google Gemini's JSON schema support.
"""

import logging
from typing import List, Dict, Any
from pydantic import BaseModel, Field

from app.core.llm import llm_client

from app.core.config import get_settings
from app.graph.neo4j_client import get_neo4j_client

logger = logging.getLogger(__name__)
settings = get_settings()


# Define Pydantic schema for structured Gemini extraction
class ExtractedEntity(BaseModel):
    name: str = Field(description="Name of the entity, in standard casing. Example: 'Google', 'John Doe'")
    type: str = Field(description="Category of the entity. Standard categories: PERSON, ORGANIZATION, LOCATION, TECHNOLOGY, CONCEPT, EVENT, PRODUCT")
    description: str = Field(description="A brief sentence describing what this entity is or does based on the text.")


class ExtractedRelationship(BaseModel):
    source_entity: str = Field(description="The exact name of the source entity.")
    target_entity: str = Field(description="The exact name of the target entity.")
    type: str = Field(description="The verb or relation type, UPPERCASE with underscores. Example: WORKS_FOR, LOCATED_IN, ACQUIRED, PART_OF, SPECIALIZES_IN")
    description: str = Field(description="A brief description of why these entities are related based on the text.")


class GraphExtractionResult(BaseModel):
    entities: List[ExtractedEntity] = Field(description="List of entities found in the text.")
    relationships: List[ExtractedRelationship] = Field(description="List of relationships linking the extracted entities.")


class GraphExtractor:
    """Uses Google Gemini to extract graph elements from text and write them to Neo4j."""

    def __init__(self):
        self.neo4j = get_neo4j_client()

    async def extract_and_store(
        self,
        content: str,
        tenant_id: str,
        document_id: str,
    ) -> Dict[str, Any]:
        """
        Extract entities and relationships from a text chunk and insert them into Neo4j.
        Strictly isolatess everything using the tenant_id.
        """
        if not self.neo4j.available:
            logger.warning("Skipping Graph Extraction: Neo4j is not available.")
            return {"entities_count": 0, "relationships_count": 0}

        if not content.strip():
            return {"entities_count": 0, "relationships_count": 0}

        try:
            # 1. Ask Gemini to extract structured graph data
            prompt = (
                "You are an expert knowledge graph engine. Analyze the text below and extract "
                "important real-world entities (people, companies, locations, tech, products, concepts) "
                "and the semantic relationships between them. Do not extract generic words.\n\n"
                f"TEXT CONTENT:\n{content}"
            )
            extraction = await llm_client.generate_structured_output(
                prompt=prompt,
                response_schema=GraphExtractionResult,
                temperature=0.1,
            )

            logger.info(
                f"Gemini extracted {len(extraction.entities)} entities and "
                f"{len(extraction.relationships)} relationships from text chunk."
            )

            # 2. Store extracted entities in Neo4j (strictly scoped to tenant_id)
            for entity in extraction.entities:
                # Merge entities so we don't create duplicates, updating description and source document
                cypher_entity = (
                    "MERGE (e:Entity {name: $name, tenant_id: $tenant_id}) "
                    "ON CREATE SET e.type = $type, e.description = $description, e.document_ids = [$document_id] "
                    "ON MATCH SET e.description = coalesce(e.description, '') + '; ' + $description, "
                    "             e.document_ids = apoc.coll.toSet(e.document_ids + $document_id)"
                )
                await self.neo4j.run_query(
                    cypher_entity,
                    {
                        "name": entity.name.strip(),
                        "tenant_id": tenant_id,
                        "type": entity.type.upper(),
                        "description": entity.description,
                        "document_id": document_id,
                    }
                )

            # 3. Store extracted relationships in Neo4j (strictly scoped to tenant_id)
            for rel in extraction.relationships:
                # Merge relationship dynamically on type
                # Note: Cypher doesn't allow dynamic relationship type parameters directly without APOC or string interpolation.
                # Since we sanitize and validate type from the Gemini response, we can safely format the type into the Cypher query.
                safe_type = "".join(c for c in rel.type.upper() if c.isalnum() or c == "_")
                if not safe_type:
                    safe_type = "RELATED_TO"

                cypher_rel = (
                    "MATCH (source:Entity {name: $source_name, tenant_id: $tenant_id}) "
                    "MATCH (target:Entity {name: $target_name, tenant_id: $tenant_id}) "
                    f"MERGE (source)-[r:{safe_type} {{tenant_id: $tenant_id}}]->(target) "
                    "ON CREATE SET r.description = $description, r.document_ids = [$document_id] "
                    "ON MATCH SET r.document_ids = apoc.coll.toSet(r.document_ids + $document_id)"
                )
                await self.neo4j.run_query(
                    cypher_rel,
                    {
                        "source_name": rel.source_entity.strip(),
                        "target_name": rel.target_entity.strip(),
                        "tenant_id": tenant_id,
                        "description": rel.description,
                        "document_id": document_id,
                    }
                )

            return {
                "entities_count": len(extraction.entities),
                "relationships_count": len(extraction.relationships),
            }

        except Exception as e:
            logger.error(f"Graph extraction / storage failed: {e}")
            return {"entities_count": 0, "relationships_count": 0}
