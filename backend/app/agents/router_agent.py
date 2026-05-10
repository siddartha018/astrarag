"""
Router Agent — analyzes the user query and routes it to the most appropriate
retrieval, graph, or relational SQL agent(s) using Gemini Structured Outputs.
"""

import logging
from typing import List
from pydantic import BaseModel, Field

from app.core.llm import llm_client

from app.core.config import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()


class RoutingDecision(BaseModel):
    primary_agent: str = Field(
        description="The primary agent to answer the query. Must be 'retrieval' (general text search), 'graph' (connections, relationships, entity maps), or 'sql' (database queries, system metadata, user stats)."
    )
    secondary_agents: List[str] = Field(
        description="Any additional auxiliary agents that could supply helpful supplementary context. Return an empty list if none are needed."
    )
    reasoning: str = Field(
        description="A concise sentence explaining why this routing path was selected."
    )


class RouterAgent:
    """Intelligently routes queries to retrieval, graph, or SQL agents using Gemini."""

    def __init__(self):
        pass

    async def route(self, query: str) -> RoutingDecision:
        """Analyze query and return routing decision."""
        prompt = (
            "You are an intelligent query router for AstraRAG. Analyze the user's query and decide "
            "which specialized retrieval systems are required to construct the best response.\n\n"
            "SYSTEMS CAPABILITIES:\n"
            "- 'retrieval' (Vector/Keyword Hybrid): Best for general document semantic lookups, facts, "
            "and text passages directly from the knowledge base.\n"
            "- 'graph' (Neo4j Graph Database): Best for looking up relationships between entities, "
            "organizational hierarchies, technological maps, and cross-document concept linkages.\n"
            "- 'sql' (PostgreSQL DB Metas): Best for counting, listing, or checking system logs, "
            "such as user metadata, document counts, upload times, and messaging statistics.\n\n"
            f"USER QUERY: '{query}'"
        )

        try:
            decision = await llm_client.generate_structured_output(
                prompt=prompt,
                response_schema=RoutingDecision,
                temperature=0.0,
            )
            logger.info(
                f"Router selected primary agent '{decision.primary_agent}' "
                f"(Reasoning: {decision.reasoning})"
            )
            return decision

        except Exception as e:
            logger.error(f"Routing failed: {e}. Falling back to 'retrieval'.")
            return RoutingDecision(
                primary_agent="retrieval",
                secondary_agents=[],
                reasoning=f"Router exception: {str(e)}"
            )
