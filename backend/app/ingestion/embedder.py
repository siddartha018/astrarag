"""
Embedding generator — creates vector embeddings using the Google Gen AI SDK.

Uses the latest gemini-embedding-2 model (3072 dimensions, multimodal).
SDK: google-genai (the google-generativeai package is deprecated).
"""

import logging
import hashlib
import math
from typing import List

from google import genai
from google.genai import types

from app.core.config import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()

# Initialize the Gen AI client
client = genai.Client(api_key=settings.GEMINI_API_KEY)


def _local_embedding(text: str, dimensions: int = None) -> List[float]:
    """Generate a deterministic local embedding for offline development."""
    size = dimensions or settings.EMBEDDING_DIMENSION
    vector = [0.0] * size
    tokens = text.lower().split()

    for token in tokens:
        digest = hashlib.sha256(token.encode("utf-8")).digest()
        index = int.from_bytes(digest[:4], "big") % size
        sign = 1.0 if digest[4] % 2 == 0 else -1.0
        vector[index] += sign

    norm = math.sqrt(sum(value * value for value in vector))
    if norm == 0:
        return vector

    return [value / norm for value in vector]


async def generate_embeddings(
    texts: List[str],
    model: str = None,
) -> List[List[float]]:
    """
    Generate embeddings for a list of texts using Gemini Embedding API.

    Uses task_type=RETRIEVAL_DOCUMENT for document chunks.

    Args:
        texts: List of text strings to embed.
        model: Embedding model name (defaults to config).

    Returns:
        List of embedding vectors (3072 dimensions for gemini-embedding-2).
    """
    if not texts:
        return []

    model_name = model or settings.EMBEDDING_MODEL

    if not settings.GEMINI_API_KEY:
        logger.warning("GEMINI_API_KEY is empty; using local fallback embeddings")
        return [_local_embedding(text) for text in texts]

    try:
        result = client.models.embed_content(
            model=model_name,
            contents=texts,
            config=types.EmbedContentConfig(
                task_type="RETRIEVAL_DOCUMENT",
            ),
        )

        embeddings = [e.values for e in result.embeddings]

        logger.info(f"Generated {len(embeddings)} embeddings ({model_name})")
        return embeddings

    except Exception as e:
        logger.warning(f"Embedding generation failed; using local fallback embeddings: {e}")
        return [_local_embedding(text) for text in texts]


async def generate_single_embedding(
    text: str,
    model: str = None,
) -> List[float]:
    """
    Generate embedding for a single query text.

    Uses task_type=RETRIEVAL_QUERY for search queries.
    """
    model_name = model or settings.EMBEDDING_MODEL

    if not settings.GEMINI_API_KEY:
        logger.warning("GEMINI_API_KEY is empty; using local fallback query embedding")
        return _local_embedding(text)

    try:
        result = client.models.embed_content(
            model=model_name,
            contents=text,
            config=types.EmbedContentConfig(
                task_type="RETRIEVAL_QUERY",
            ),
        )

        return result.embeddings[0].values

    except Exception as e:
        logger.warning(f"Single embedding generation failed; using local fallback embedding: {e}")
        return _local_embedding(text)
