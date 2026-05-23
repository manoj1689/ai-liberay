"""
Text Chunking Service - Split documents into chunks for vector embedding
"""
from typing import List, Dict, Any, Optional, Tuple
from dataclasses import dataclass
import re
import uuid


@dataclass
class Chunk:
    """Represents a text chunk with metadata"""
    content: str
    index: int
    token_count: int
    metadata: Dict[str, Any]
    vector_id: str


class ChunkingService:
    """
    Service for splitting documents into chunks suitable for embedding.
    Uses recursive character splitting with configurable overlap.
    """

    def __init__(
        self,
        chunk_size: int = 1000,
        chunk_overlap: int = 200,
        separators: Optional[List[str]] = None
    ):
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap
        self.separators = separators or ["\n\n", "\n", ". ", " ", ""]

    def estimate_tokens(self, text: str) -> int:
        """Estimate token count (roughly 4 chars per token for English)"""
        return len(text) // 4

    def split_text(self, text: str, separators: Optional[List[str]] = None) -> List[str]:
        """
        Recursively split text using separators, maintaining chunk size limits.
        """
        separators = separators or self.separators
        final_chunks: List[str] = []

        # Get the appropriate separator
        separator = separators[-1]
        new_separators: List[str] = []

        for i, sep in enumerate(separators):
            if sep == "":
                separator = sep
                break
            if sep in text:
                separator = sep
                new_separators = separators[i + 1:]
                break

        # Split by the separator
        splits = text.split(separator) if separator else list(text)

        # Build chunks
        current_chunk: List[str] = []
        current_length = 0

        for split in splits:
            split_length = len(split)

            # If adding this split exceeds chunk size
            if current_length + split_length + (len(separator) if current_chunk else 0) > self.chunk_size:
                if current_chunk:
                    # Join and add to final chunks
                    chunk_text = separator.join(current_chunk)
                    if chunk_text.strip():
                        final_chunks.append(chunk_text.strip())

                    # Handle overlap - keep some of the current chunk
                    overlap_text = ""
                    overlap_length = 0
                    for item in reversed(current_chunk):
                        if overlap_length + len(item) <= self.chunk_overlap:
                            overlap_text = item + (separator if overlap_text else "") + overlap_text
                            overlap_length += len(item) + len(separator)
                        else:
                            break

                    current_chunk = [overlap_text] if overlap_text else []
                    current_length = len(overlap_text)

                # If single split is too large, recursively split it
                if split_length > self.chunk_size:
                    if new_separators:
                        sub_chunks = self.split_text(split, new_separators)
                        final_chunks.extend(sub_chunks)
                    else:
                        # Force split at chunk_size
                        for i in range(0, len(split), self.chunk_size - self.chunk_overlap):
                            final_chunks.append(split[i:i + self.chunk_size].strip())
                else:
                    current_chunk.append(split)
                    current_length += split_length
            else:
                current_chunk.append(split)
                current_length += split_length + (len(separator) if len(current_chunk) > 1 else 0)

        # Add remaining chunk
        if current_chunk:
            chunk_text = separator.join(current_chunk)
            if chunk_text.strip():
                final_chunks.append(chunk_text.strip())

        return final_chunks

    def chunk_document(
        self,
        text: str,
        source_type: str = "book",
        source_id: Optional[int] = None,
        additional_metadata: Optional[Dict[str, Any]] = None
    ) -> List[Chunk]:
        """
        Split a document into chunks with metadata.

        Args:
            text: The document text to chunk
            source_type: Type of source (book, novel, article)
            source_id: ID of the source document
            additional_metadata: Extra metadata to include

        Returns:
            List of Chunk objects ready for embedding
        """
        # Clean the text
        text = self._clean_text(text)

        # Split into chunks
        text_chunks = self.split_text(text)

        # Create Chunk objects
        chunks: List[Chunk] = []
        for i, chunk_text in enumerate(text_chunks):
            metadata = {
                "source_type": source_type,
                "source_id": source_id,
                "chunk_index": i,
                "total_chunks": len(text_chunks),
                **(additional_metadata or {})
            }

            chunk = Chunk(
                content=chunk_text,
                index=i,
                token_count=self.estimate_tokens(chunk_text),
                metadata=metadata,
                vector_id=str(uuid.uuid4())
            )
            chunks.append(chunk)

        return chunks

    def chunk_book_by_chapters(
        self,
        chapters: List[Dict[str, Any]],
        book_id: int,
        book_title: str
    ) -> List[Chunk]:
        """
        Chunk a book while preserving chapter boundaries in metadata.

        Args:
            chapters: List of dicts with 'id', 'number', 'title', 'content'
            book_id: ID of the book
            book_title: Title of the book

        Returns:
            List of Chunk objects with chapter metadata
        """
        all_chunks: List[Chunk] = []
        global_index = 0

        for chapter in chapters:
            chapter_chunks = self.chunk_document(
                text=chapter.get("content", ""),
                source_type="book",
                source_id=book_id,
                additional_metadata={
                    "book_id": book_id,
                    "book_title": book_title,
                    "chapter_id": chapter.get("id"),
                    "chapter_number": chapter.get("number"),
                    "chapter_title": chapter.get("title"),
                }
            )

            # Update global indices
            for chunk in chapter_chunks:
                chunk.index = global_index
                chunk.metadata["global_index"] = global_index
                global_index += 1
                all_chunks.append(chunk)

        return all_chunks

    def _clean_text(self, text: str) -> str:
        """Clean and normalize text before chunking"""
        # Remove excessive whitespace
        text = re.sub(r'\s+', ' ', text)
        # Remove page numbers patterns
        text = re.sub(r'\n\s*\d+\s*\n', '\n', text)
        # Normalize line endings
        text = text.replace('\r\n', '\n').replace('\r', '\n')
        # Remove excessive newlines
        text = re.sub(r'\n{3,}', '\n\n', text)
        return text.strip()

    def merge_small_chunks(
        self,
        chunks: List[Chunk],
        min_size: int = 100
    ) -> List[Chunk]:
        """
        Merge chunks that are too small with adjacent chunks.
        """
        if not chunks:
            return chunks

        merged: List[Chunk] = []
        current = chunks[0]

        for next_chunk in chunks[1:]:
            if len(current.content) < min_size:
                # Merge with next chunk
                current = Chunk(
                    content=current.content + "\n\n" + next_chunk.content,
                    index=current.index,
                    token_count=current.token_count + next_chunk.token_count,
                    metadata={**current.metadata, "merged": True},
                    vector_id=current.vector_id
                )
            else:
                merged.append(current)
                current = next_chunk

        merged.append(current)

        # Re-index
        for i, chunk in enumerate(merged):
            chunk.index = i
            chunk.metadata["chunk_index"] = i

        return merged


# Singleton instance
chunking_service = ChunkingService()
