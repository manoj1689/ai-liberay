"""
Vector Database Service - Semantic Search with Embeddings using ChromaDB
"""
from typing import List, Dict, Any, Optional
import logging
import json
import uuid
from urllib.parse import urlparse

from ..core.config import settings

logger = logging.getLogger(__name__)

try:
    import chromadb
    from chromadb.config import Settings as ChromaSettings
except ImportError:
    chromadb = None
    ChromaSettings = None


class VectorService:
    """
    Service for vector embeddings and semantic search using ChromaDB.
    Supports OpenAI embeddings or can be extended for local models.
    """

    COLLECTION_NAME = "ai_library_content"

    def __init__(self):
        self.client = None
        self.collection = None
        self.openai_client = None
        self._initialized = False

    def _chroma_settings(self):
        if ChromaSettings is None:
            return None
        return ChromaSettings(anonymized_telemetry=False)

    def _init_clients(self):
        """Lazy initialization of clients"""
        if self._initialized:
            return

        if chromadb is None:
            logger.warning(
                "chromadb is not installed; vector search is disabled"
            )
            self._initialized = True
            return

        # Initialize Chroma client. Use an HTTP Chroma server when configured,
        # otherwise persist vectors locally for simple development setups.
        chroma_url = settings.CHROMA_URL or settings.VECTOR_DB_URL
        if chroma_url:
            try:
                parsed = urlparse(chroma_url)
                self.client = chromadb.HttpClient(
                    host=parsed.hostname or chroma_url,
                    port=parsed.port
                    or (443 if parsed.scheme == "https" else 8000),
                    ssl=parsed.scheme == "https",
                    settings=self._chroma_settings(),
                )
                logger.info("Connected to ChromaDB at %s", chroma_url)
            except Exception as e:
                logger.warning(
                    "Failed to connect to ChromaDB at %s: %s",
                    chroma_url,
                    e,
                )
                self.client = chromadb.PersistentClient(
                    path=settings.CHROMA_PERSIST_DIR,
                    settings=self._chroma_settings(),
                )
                logger.info(
                    "Using local persistent ChromaDB at %s",
                    settings.CHROMA_PERSIST_DIR,
                )
        elif settings.CHROMA_HOST:
            try:
                self.client = chromadb.HttpClient(
                    host=settings.CHROMA_HOST,
                    port=settings.CHROMA_PORT,
                    ssl=settings.CHROMA_SSL,
                    settings=self._chroma_settings(),
                )
                logger.info(
                    "Connected to ChromaDB at %s:%s",
                    settings.CHROMA_HOST,
                    settings.CHROMA_PORT,
                )
            except Exception as e:
                logger.warning("Failed to connect to ChromaDB: %s", e)
                self.client = chromadb.PersistentClient(
                    path=settings.CHROMA_PERSIST_DIR,
                    settings=self._chroma_settings(),
                )
                logger.info(
                    "Using local persistent ChromaDB at %s",
                    settings.CHROMA_PERSIST_DIR,
                )
        else:
            self.client = chromadb.PersistentClient(
                path=settings.CHROMA_PERSIST_DIR,
                settings=self._chroma_settings(),
            )
            logger.info(
                "No CHROMA_URL configured, using local persistent "
                "ChromaDB at %s",
                settings.CHROMA_PERSIST_DIR,
            )

        # Initialize OpenAI client for embeddings
        if settings.OPENAI_API_KEY:
            try:
                from openai import OpenAI
                self.openai_client = OpenAI(api_key=settings.OPENAI_API_KEY)
                logger.info("OpenAI client initialized for embeddings")
            except Exception as e:
                logger.warning(f"Failed to initialize OpenAI client: {e}")

        self._initialized = True

    def _get_collection(self):
        self._init_clients()
        if self.client is None:
            return None

        if self.collection is None:
            self.collection = self.client.get_or_create_collection(
                name=self.COLLECTION_NAME,
                metadata={"hnsw:space": "cosine"},
            )

        return self.collection

    def _sanitize_metadata(self, metadata: Dict[str, Any]) -> Dict[str, Any]:
        """Chroma metadata values must be scalar, so encode complex values."""
        clean = {}
        for key, value in metadata.items():
            if value is None:
                continue
            if isinstance(value, (str, int, float, bool)):
                clean[key] = value
            else:
                clean[key] = json.dumps(value)
        return clean

    def _build_where(
        self,
        content_type: Optional[str] = None,
        book_id: Optional[int] = None,
    ) -> Optional[Dict[str, Any]]:
        filters = []
        if content_type:
            filters.append({"source_type": content_type})
        if book_id:
            filters.append({"book_id": book_id})

        if not filters:
            return None
        if len(filters) == 1:
            return filters[0]
        return {"$and": filters}

    def _score_from_distance(self, distance: Optional[float]) -> float:
        if distance is None:
            return 0.0
        return max(0.0, 1.0 - float(distance))

    async def ensure_collection(self) -> bool:
        """Ensure the vector collection exists with proper configuration"""
        try:
            return self._get_collection() is not None
        except Exception as e:
            logger.error(f"Failed to ensure collection: {e}")
            return False

    async def create_embedding(self, text: str) -> List[float]:
        """
        Create embedding vector for text using OpenAI.
        Falls back to zero vector if OpenAI is not available.
        """
        self._init_clients()

        if not self.openai_client:
            logger.warning(
                "OpenAI client not available, returning zero vector"
            )
            return [0.0] * settings.EMBEDDING_DIMENSION

        try:
            response = self.openai_client.embeddings.create(
                model=settings.EMBEDDING_MODEL,
                input=text[:8000]  # Truncate to max tokens
            )
            return response.data[0].embedding
        except Exception as e:
            logger.error(f"Failed to create embedding: {e}")
            return [0.0] * settings.EMBEDDING_DIMENSION

    async def create_embeddings_batch(
        self,
        texts: List[str],
        batch_size: int = 100
    ) -> List[List[float]]:
        """Create embeddings for multiple texts in batches"""
        self._init_clients()

        if not self.openai_client:
            return [[0.0] * settings.EMBEDDING_DIMENSION for _ in texts]

        all_embeddings = []

        for i in range(0, len(texts), batch_size):
            batch = texts[i:i + batch_size]
            # Truncate each text
            batch = [t[:8000] for t in batch]

            try:
                response = self.openai_client.embeddings.create(
                    model=settings.EMBEDDING_MODEL,
                    input=batch
                )
                batch_embeddings = [item.embedding for item in response.data]
                all_embeddings.extend(batch_embeddings)
            except Exception as e:
                logger.error(f"Failed to create batch embeddings: {e}")
                # Fill with zero vectors for failed batch
                all_embeddings.extend(
                    [[0.0] * settings.EMBEDDING_DIMENSION for _ in batch]
                )

        return all_embeddings

    async def index_content(
        self,
        content_id: int,
        content_type: str,
        text: str,
        metadata: Dict[str, Any],
        vector_id: Optional[str] = None
    ) -> Optional[str]:
        """
        Index a single piece of content in the vector database.

        Returns:
            The vector_id of the indexed point, or None if failed
        """
        await self.ensure_collection()

        collection = self._get_collection()
        if collection is None:
            return None

        embedding = await self.create_embedding(text)
        point_id = vector_id or str(uuid.uuid4())

        try:
            collection.upsert(
                ids=[point_id],
                embeddings=[embedding],
                documents=[text[:10000]],
                metadatas=[
                    self._sanitize_metadata({
                        "content_id": content_id,
                        "content_type": content_type,
                        "source_type": metadata.get(
                            "source_type",
                            content_type,
                        ),
                        **metadata
                    })
                ],
            )
            return point_id
        except Exception as e:
            logger.error(f"Failed to index content: {e}")
            return None

    async def index_chunks_batch(
        self,
        chunks: List[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """
        Index multiple chunks in batch for efficiency.

        Args:
            chunks: List of dicts with 'content', 'vector_id', 'metadata'

        Returns:
            Dict with 'success_count', 'failed_count', 'vector_ids'
        """
        await self.ensure_collection()

        collection = self._get_collection()
        if collection is None or not chunks:
            return {
                "success_count": 0,
                "failed_count": len(chunks),
                "vector_ids": [],
            }

        # Extract texts and create embeddings in batch
        texts = [c["content"] for c in chunks]
        embeddings = await self.create_embeddings_batch(texts)

        # Build Chroma payloads
        documents = []
        metadatas = []
        vector_ids = []

        for chunk in chunks:
            point_id = chunk.get("vector_id") or str(uuid.uuid4())
            vector_ids.append(point_id)
            documents.append(chunk["content"][:10000])
            metadatas.append(
                self._sanitize_metadata(chunk.get("metadata", {}))
            )

        # Upsert in batches
        batch_size = 100
        success_count = 0
        failed_count = 0

        for i in range(0, len(vector_ids), batch_size):
            try:
                collection.upsert(
                    ids=vector_ids[i:i + batch_size],
                    embeddings=embeddings[i:i + batch_size],
                    documents=documents[i:i + batch_size],
                    metadatas=metadatas[i:i + batch_size],
                )
                success_count += len(vector_ids[i:i + batch_size])
            except Exception as e:
                logger.error(f"Failed to upsert batch: {e}")
                failed_count += len(vector_ids[i:i + batch_size])

        return {
            "success_count": success_count,
            "failed_count": failed_count,
            "vector_ids": vector_ids
        }

    async def semantic_search(
        self,
        query: str,
        content_type: Optional[str] = None,
        book_id: Optional[int] = None,
        limit: int = 10,
        score_threshold: float = 0.5
    ) -> List[Dict[str, Any]]:
        """
        Perform semantic search across indexed content.

        Args:
            query: Search query text
            content_type: Filter by content type (book, novel, etc.)
            book_id: Filter by specific book
            limit: Maximum results to return
            score_threshold: Minimum similarity score

        Returns:
            List of matching results with scores
        """
        self._init_clients()

        collection = self._get_collection()
        if collection is None:
            return []

        query_embedding = await self.create_embedding(query)
        where_filter = self._build_where(content_type, book_id)

        try:
            results = collection.query(
                query_embeddings=[query_embedding],
                n_results=limit,
                where=where_filter,
                include=["documents", "metadatas", "distances"],
            )

            ids = results.get("ids", [[]])[0]
            documents = results.get("documents", [[]])[0]
            metadatas = results.get("metadatas", [[]])[0]
            distances = results.get("distances", [[]])[0]

            matches = []
            for result_id, document, metadata, distance in zip(
                ids,
                documents,
                metadatas,
                distances,
            ):
                metadata = metadata or {}
                score = self._score_from_distance(distance)
                if score < score_threshold:
                    continue

                matches.append({
                    "id": str(result_id),
                    "score": score,
                    "text": document or "",
                    "source_type": metadata.get("source_type"),
                    "book_id": metadata.get("book_id"),
                    "chapter_id": metadata.get("chapter_id"),
                    "book_title": metadata.get("book_title"),
                    "chapter_title": metadata.get("chapter_title"),
                    "metadata": metadata
                })

            return matches
        except Exception as e:
            logger.error(f"Semantic search failed: {e}")
            return []

    async def find_similar_topics(
        self,
        topic_id: int,
        limit: int = 5
    ) -> List[Dict[str, Any]]:
        """Find topics similar to a given topic"""
        collection = self._get_collection()
        if collection is None:
            return []

        try:
            topic_vector = collection.get(
                ids=[f"topic_{topic_id}"],
                include=["embeddings"],
            )

            if not topic_vector.get("ids"):
                return []

            results = collection.query(
                query_embeddings=[topic_vector["embeddings"][0]],
                n_results=limit + 1,
                include=["documents", "metadatas", "distances"],
            )

            matches = []
            for result_id, document, metadata, distance in zip(
                results.get("ids", [[]])[0],
                results.get("documents", [[]])[0],
                results.get("metadatas", [[]])[0],
                results.get("distances", [[]])[0],
            ):
                if str(result_id) == f"topic_{topic_id}":
                    continue
                matches.append({
                    "id": str(result_id),
                    "score": self._score_from_distance(distance),
                    "text": (document or "")[:200],
                    "metadata": metadata or {}
                })

            return matches[:limit]
        except Exception as e:
            logger.error(f"Find similar topics failed: {e}")
            return []

    async def rag_retrieve(
        self,
        query: str,
        context_type: Optional[str] = None,
        book_id: Optional[int] = None,
        top_k: int = 5
    ) -> List[Dict[str, Any]]:
        """
        Retrieve relevant context for RAG-based AI answering.

        Returns formatted context chunks ready for LLM consumption.
        """
        results = await self.semantic_search(
            query=query,
            content_type=context_type,
            book_id=book_id,
            limit=top_k,
            score_threshold=0.4
        )

        context_chunks = []
        for result in results:
            source_info = []
            if result.get("book_title"):
                source_info.append(result["book_title"])
            if result.get("chapter_title"):
                source_info.append(f"Chapter: {result['chapter_title']}")

            context_chunks.append({
                "text": result.get("text", ""),
                "source": (
                    " - ".join(source_info)
                    if source_info
                    else result.get("source_type", "unknown")
                ),
                "relevance_score": result.get("score", 0),
                "metadata": {
                    "book_id": result.get("book_id"),
                    "chapter_id": result.get("chapter_id")
                }
            })

        return context_chunks

    async def delete_book_vectors(self, book_id: int) -> bool:
        """Delete all vectors associated with a book"""
        collection = self._get_collection()
        if collection is None:
            return False

        try:
            collection.delete(where={"book_id": book_id})
            return True
        except Exception as e:
            logger.error(f"Failed to delete book vectors: {e}")
            return False

    async def get_collection_stats(self) -> Dict[str, Any]:
        """Get statistics about the vector collection"""
        collection = self._get_collection()
        if collection is None:
            return {"status": "not_connected"}

        try:
            return {
                "status": "connected",
                "provider": "chromadb",
                "collection": self.COLLECTION_NAME,
                "persist_dir": settings.CHROMA_PERSIST_DIR,
                "points_count": collection.count(),
                "vectors_count": collection.count(),
                "indexed_vectors_count": collection.count(),
            }
        except Exception as e:
            return {"status": "error", "message": str(e)}


# Singleton instance
vector_service = VectorService()
