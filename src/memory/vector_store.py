"""Vector store using ChromaDB for pattern and preference retrieval."""

import chromadb
from chromadb.config import Settings
from pathlib import Path
from typing import Optional
from dataclasses import dataclass

from ..config import get_config


@dataclass
class SearchResult:
    """A single search result from the vector store."""
    id: str
    document: str
    metadata: dict
    distance: float


class VectorStore:
    """
    ChromaDB-based vector store for:
    - Code patterns (successful generations)
    - User preferences (learned styles)
    """

    def __init__(self, persist_path: str = None):
        if persist_path is None:
            config = get_config()
            persist_path = config.storage.chroma

        # Ensure path exists
        Path(persist_path).mkdir(parents=True, exist_ok=True)

        self.client = chromadb.PersistentClient(
            path=persist_path,
            settings=Settings(anonymized_telemetry=False)
        )

        # Initialize collections
        self._patterns = self.client.get_or_create_collection(
            name="code_patterns",
            metadata={"description": "Successful code generation patterns"}
        )
        self._preferences = self.client.get_or_create_collection(
            name="user_preferences",
            metadata={"description": "User style and behavior preferences"}
        )

    # ==================== Code Patterns ====================

    def add_pattern(
        self,
        pattern_id: str,
        description: str,
        code: str,
        user_id: str,
        app_type: str,
        score: float,
        tags: list[str] = None,
    ) -> None:
        """Store a successful code pattern."""
        self._patterns.upsert(
            ids=[pattern_id],
            documents=[description],
            metadatas=[{
                "user_id": user_id,
                "app_type": app_type,
                "score": score,
                "tags": ",".join(tags or []),
                "code_preview": code[:500],  # Store preview for quick access
            }]
        )

    def search_patterns(
        self,
        query: str,
        user_id: Optional[str] = None,
        app_type: Optional[str] = None,
        n_results: int = 5,
    ) -> list[SearchResult]:
        """Search for similar code patterns."""
        where = {}
        if user_id:
            where["user_id"] = user_id
        if app_type:
            where["app_type"] = app_type

        results = self._patterns.query(
            query_texts=[query],
            n_results=n_results,
            where=where if where else None,
        )

        return self._parse_results(results)

    # ==================== User Preferences ====================

    def set_preference(
        self,
        user_id: str,
        preference_type: str,
        description: str,
        details: dict,
    ) -> None:
        """Store or update a user preference."""
        pref_id = f"{user_id}:{preference_type}"

        self._preferences.upsert(
            ids=[pref_id],
            documents=[description],
            metadatas=[{
                "user_id": user_id,
                "preference_type": preference_type,
                **{k: str(v) for k, v in details.items()}  # Flatten details
            }]
        )

    def get_preferences(self, user_id: str) -> list[SearchResult]:
        """Get all preferences for a user."""
        results = self._preferences.get(
            where={"user_id": user_id},
        )

        if not results["ids"]:
            return []

        return [
            SearchResult(
                id=results["ids"][i],
                document=results["documents"][i],
                metadata=results["metadatas"][i],
                distance=0.0,
            )
            for i in range(len(results["ids"]))
        ]

    def search_preferences(
        self,
        query: str,
        user_id: str,
        n_results: int = 3,
    ) -> list[SearchResult]:
        """Search user preferences by semantic similarity."""
        results = self._preferences.query(
            query_texts=[query],
            n_results=n_results,
            where={"user_id": user_id},
        )

        return self._parse_results(results)

    # ==================== Helpers ====================

    def _parse_results(self, results: dict) -> list[SearchResult]:
        """Parse ChromaDB results into SearchResult objects."""
        if not results["ids"] or not results["ids"][0]:
            return []

        parsed = []
        for i in range(len(results["ids"][0])):
            parsed.append(SearchResult(
                id=results["ids"][0][i],
                document=results["documents"][0][i],
                metadata=results["metadatas"][0][i] if results["metadatas"] else {},
                distance=results["distances"][0][i] if results["distances"] else 0.0,
            ))

        return parsed


# Singleton instance
_vector_store: VectorStore = None


def get_vector_store() -> VectorStore:
    """Get the global VectorStore instance."""
    global _vector_store
    if _vector_store is None:
        _vector_store = VectorStore()
    return _vector_store
