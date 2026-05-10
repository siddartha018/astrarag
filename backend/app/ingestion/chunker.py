"""
Recursive text chunker — splits text into overlapping chunks.

Strategy: Split by paragraph → sentence → word boundaries,
preserving context via configurable overlap.
"""

import logging
from dataclasses import dataclass, field
from typing import Dict, List

logger = logging.getLogger(__name__)


@dataclass
class ChunkResult:
    """A single chunk of text with metadata."""
    content: str
    chunk_index: int
    metadata: Dict = field(default_factory=dict)


class RecursiveChunker:
    """
    Recursively splits text using a hierarchy of separators.

    Order: double newline → newline → period+space → space → character
    """

    def __init__(self, chunk_size: int = 500, chunk_overlap: int = 100):
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap
        self.separators = ["\n\n", "\n", ". ", " ", ""]

    def chunk(self, text: str, metadata: Dict = None) -> List[ChunkResult]:
        """
        Split text into overlapping chunks.

        Args:
            text: The full document text.
            metadata: Optional metadata to attach to each chunk.

        Returns:
            List of ChunkResult objects.
        """
        if not text or not text.strip():
            return []

        base_metadata = metadata or {}
        chunks = self._split_text(text, self.separators)

        results = []
        for i, chunk_content in enumerate(chunks):
            if chunk_content.strip():
                results.append(
                    ChunkResult(
                        content=chunk_content.strip(),
                        chunk_index=i,
                        metadata={**base_metadata, "chunk_index": i},
                    )
                )

        logger.info(f"Created {len(results)} chunks from {len(text)} characters")
        return results

    def _split_text(self, text: str, separators: List[str]) -> List[str]:
        """Recursively split text using separator hierarchy."""
        final_chunks = []

        # Find the best separator
        separator = separators[-1]
        new_separators = []
        for i, sep in enumerate(separators):
            if sep == "" or sep in text:
                separator = sep
                new_separators = separators[i + 1:]
                break

        # Split by the chosen separator
        if separator:
            splits = text.split(separator)
        else:
            splits = list(text)

        # Merge small splits and handle overlap
        current_chunk = []
        current_length = 0

        for split in splits:
            split_len = len(split)

            if current_length + split_len + len(separator) > self.chunk_size:
                if current_chunk:
                    chunk_text = separator.join(current_chunk)

                    # If chunk is still too large and we have more separators, recurse
                    if len(chunk_text) > self.chunk_size and new_separators:
                        final_chunks.extend(
                            self._split_text(chunk_text, new_separators)
                        )
                    else:
                        final_chunks.append(chunk_text)

                    # Keep overlap
                    while current_length > self.chunk_overlap and current_chunk:
                        removed = current_chunk.pop(0)
                        current_length -= len(removed) + len(separator)

                current_chunk.append(split)
                current_length += split_len + len(separator)
            else:
                current_chunk.append(split)
                current_length += split_len + len(separator)

        # Don't forget the last chunk
        if current_chunk:
            chunk_text = separator.join(current_chunk)
            final_chunks.append(chunk_text)

        return final_chunks
