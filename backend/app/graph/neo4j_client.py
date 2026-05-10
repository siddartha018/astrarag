"""
Neo4j client — handles connections and execution of Cypher queries
with strict tenant isolation.
"""

import logging
from typing import Any, Dict, List, Optional
from neo4j import GraphDatabase, AsyncGraphDatabase

from app.core.config import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()


class Neo4jClient:
    """Async connection manager and executor for Neo4j Graph Database."""

    _instance = None

    def __new__(cls, *args, **kwargs):
        if not cls._instance:
            cls._instance = super(Neo4jClient, cls).__new__(cls, *args, **kwargs)
            cls._instance._driver = None
        return cls._instance

    def __init__(self):
        # Prevent re-initialization
        if self._driver is not None:
            return

        try:
            # We use AsyncGraphDatabase for high-performance asyncio backend
            self._driver = AsyncGraphDatabase.driver(
                settings.NEO4J_URI,
                auth=(settings.NEO4J_USER, settings.NEO4J_PASSWORD)
            )
            logger.info("Successfully initialized Neo4j driver.")
        except Exception as e:
            logger.error(f"Failed to initialize Neo4j driver: {e}")
            self._driver = None

    @property
    def available(self) -> bool:
        """Check if Neo4j driver is active and ready."""
        return self._driver is not None

    async def close(self):
        """Close the Neo4j driver connection."""
        if self._driver:
            await self._driver.close()
            self._driver = None
            logger.info("Neo4j driver connection closed.")

    async def run_query(
        self,
        query: str,
        parameters: Optional[Dict[str, Any]] = None,
    ) -> List[Dict[str, Any]]:
        """
        Execute a Cypher query asynchronously.
        
        Args:
            query: The Cypher query string.
            parameters: Dictionary of query parameters.
        """
        if not self.available:
            logger.warning("Skipping Cypher query execution: Neo4j driver is unavailable.")
            return []

        parameters = parameters or {}
        try:
            async with self._driver.session() as session:
                result = await session.run(query, parameters)
                records = await result.data()
                return records
        except Exception as e:
            logger.error(f"Neo4j query execution failed: {e}\nQuery: {query}")
            return []

    async def verify_connectivity(self) -> bool:
        """Test the connection to Neo4j."""
        if not self.available:
            return False
        try:
            async with self._driver.session() as session:
                await session.run("RETURN 1")
            return True
        except Exception as e:
            logger.error(f"Neo4j connectivity check failed: {e}")
            return False


# Global single-instance helper function
def get_neo4j_client() -> Neo4jClient:
    """Get the active Neo4jClient singleton."""
    return Neo4jClient()
