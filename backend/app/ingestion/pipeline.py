"""
Document ingestion pipeline — orchestrates the full flow from
upload through parsing, chunking, embedding, and storage.
"""

import logging
import uuid
from typing import List, Optional

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.ingestion.chunker import RecursiveChunker
from app.ingestion.embedder import generate_embeddings
from app.ingestion.parser import parse_file
from app.models.chunk import Chunk
from app.models.document import Document
from app.retrieval.vector_search import VectorSearchService
from app.graph.extractor import GraphExtractor

logger = logging.getLogger(__name__)
settings = get_settings()


class IngestionPipeline:
    """
    Full document ingestion pipeline:
    Upload → Parse → Chunk → Embed → Store (Postgres + Qdrant)
    """

    def __init__(self, db: AsyncSession):
        self.db = db
        self.chunker = RecursiveChunker(
            chunk_size=settings.CHUNK_SIZE,
            chunk_overlap=settings.CHUNK_OVERLAP,
        )
        self.vector_service = VectorSearchService()
        self.graph_extractor = GraphExtractor()

    async def ingest(
        self,
        file_bytes: bytes,
        filename: str,
        file_type: str,
        tenant_id: str,
        user_id: str,
        document_id: Optional[str] = None,
    ) -> Document:
        """
        Process a document through the full ingestion pipeline.
        Saves states to DB sequentially to allow real-time UI tracking.
        """
        # Step 1: Create or fetch document record
        document = None
        if document_id:
            document = await self.db.get(Document, uuid.UUID(document_id))
            if document:
                document.status = "parsing"
                await self.db.commit()

        if not document:
            document = Document(
                tenant_id=tenant_id,
                filename=filename,
                file_type=file_type,
                file_size=len(file_bytes),
                status="parsing",  # Start with parsing status
                created_by=user_id,
            )
            self.db.add(document)
            await self.db.commit()  # Commit immediately so frontend gets the ID and "parsing" status
            await self.db.refresh(document)

        try:
            # Step 2: Parse file
            logger.info(f"Parsing {filename} ({file_type})")
            text = parse_file(file_bytes, file_type)

            if not text.strip():
                document.status = "failed"
                await self.db.commit()
                raise ValueError("Document contains no extractable text")

            # Step 3: Chunk text
            logger.info(f"Chunking text ({len(text)} chars)")
            document.status = "embedding"  # Update status to embedding
            await self.db.commit()

            chunk_results = self.chunker.chunk(
                text,
                metadata={
                    "tenant_id": tenant_id,
                    "document_id": str(document.id),
                    "source": filename,
                },
            )

            if not chunk_results:
                document.status = "failed"
                await self.db.commit()
                raise ValueError("No chunks generated from document")

            # Step 4: Generate embeddings
            logger.info(f"Generating embeddings for {len(chunk_results)} chunks")
            chunk_texts = [c.content for c in chunk_results]
            embeddings = await generate_embeddings(chunk_texts)

            # Step 5: Store chunks in PostgreSQL
            logger.info("Storing chunks in PostgreSQL")
            chunk_ids = []
            for i, chunk_result in enumerate(chunk_results):
                chunk_id = uuid.uuid4()
                chunk_ids.append(str(chunk_id))

                db_chunk = Chunk(
                    id=chunk_id,
                    tenant_id=tenant_id,
                    document_id=document.id,
                    content=chunk_result.content,
                    chunk_index=chunk_result.chunk_index,
                    chunk_metadata={
                        **chunk_result.metadata,
                        "chunk_id": str(chunk_id),
                    },
                )
                self.db.add(db_chunk)

            await self.db.commit()

            # Step 6: Upsert vectors to Qdrant
            logger.info("Upserting vectors to Qdrant")
            await self.vector_service.upsert_chunks(
                chunk_ids=chunk_ids,
                embeddings=embeddings,
                texts=chunk_texts,
                tenant_id=tenant_id,
                document_id=str(document.id),
                document_name=filename,
            )

            # Step 7: Extract knowledge graph entities and store in Neo4j
            logger.info("Extracting and storing knowledge graph entities in Neo4j")
            document.status = "extracting_graph"  # Update to graph extraction
            document.chunk_count = len(chunk_results)
            await self.db.commit()

            for chunk_text in chunk_texts:
                try:
                    await self.graph_extractor.extract_and_store(
                        content=chunk_text,
                        tenant_id=tenant_id,
                        document_id=str(document.id),
                    )
                except Exception as ex:
                    logger.warning(f"Graph extraction failed for a chunk: {ex}")

            # Step 8: Update document status to ready
            document.status = "ready"
            await self.db.commit()

            logger.info(
                f"Successfully ingested {filename}: "
                f"{len(chunk_results)} chunks, "
                f"{len(embeddings)} embeddings"
            )

            return document

        except Exception as e:
            logger.error(f"Ingestion failed for {filename}: {e}")
            document.status = "failed"
            await self.db.commit()
            raise
