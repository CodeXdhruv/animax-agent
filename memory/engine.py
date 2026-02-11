"""ChromaDB Continuity Memory Engine — stores character arcs, visual themes, season timeline."""
from __future__ import annotations
import logging
import json
from typing import Any

import chromadb
from chromadb.config import Settings

import config

logger = logging.getLogger("anime_director.memory")


class MemoryEngine:
    """Persistent memory using ChromaDB for continuity across sessions."""

    COLLECTIONS = ["characters", "visual_themes", "season_timeline", "world_lore"]

    def __init__(self):
        self._client = None
        self._collections: dict[str, Any] = {}

    @property
    def client(self):
        if self._client is None:
            self._client = chromadb.Client(Settings(
                anonymized_telemetry=False,
            ))
            self._init_collections()
        return self._client

    def _init_collections(self):
        """Initialize all memory collections."""
        for name in self.COLLECTIONS:
            self._collections[name] = self._client.get_or_create_collection(
                name=name,
                metadata={"hnsw:space": "cosine"},
            )
        logger.info(f"Memory engine initialized with collections: {self.COLLECTIONS}")

    def store(
        self,
        collection_name: str,
        doc_id: str,
        content: str,
        metadata: dict[str, Any] | None = None,
    ) -> None:
        """Store a document in a collection."""
        if collection_name not in self.COLLECTIONS:
            logger.warning(f"Unknown collection: {collection_name}")
            return

        coll = self._collections.get(collection_name)
        if coll is None:
            _ = self.client  # force init
            coll = self._collections[collection_name]

        coll.upsert(
            ids=[doc_id],
            documents=[content],
            metadatas=[metadata or {}],
        )
        logger.info(f"Stored doc '{doc_id}' in '{collection_name}' ({len(content)} chars)")

    def query(
        self,
        collection_name: str,
        query_text: str,
        n_results: int = 3,
    ) -> list[dict[str, Any]]:
        """Query a collection for relevant memories."""
        if collection_name not in self.COLLECTIONS:
            return []

        coll = self._collections.get(collection_name)
        if coll is None:
            _ = self.client
            coll = self._collections[collection_name]

        try:
            results = coll.query(
                query_texts=[query_text],
                n_results=min(n_results, 5),
            )
            docs = []
            for i, doc in enumerate(results.get("documents", [[]])[0]):
                meta = results.get("metadatas", [[]])[0][i] if results.get("metadatas") else {}
                doc_id = results.get("ids", [[]])[0][i] if results.get("ids") else ""
                docs.append({"id": doc_id, "content": doc, "metadata": meta})
            return docs
        except Exception as e:
            logger.error(f"Memory query failed: {e}")
            return []

    def store_state_snapshot(self, state) -> None:
        """Store key parts of the anime state into memory collections."""
        # Store characters
        for char in state.characters:
            self.store(
                "characters",
                f"char_{char.name}",
                f"{char.name} ({char.role}): {char.personality}. Arc: {char.arc_summary}",
                {"role": char.role, "stage": char.evolution_stage},
            )

        # Store visual themes
        if state.visual_style:
            self.store(
                "visual_themes",
                f"style_{state.session_id}",
                json.dumps(state.visual_style, default=str),
                {"session": state.session_id},
            )

        # Store season timeline
        for ep in state.episodes:
            self.store(
                "season_timeline",
                f"ep_{ep.number}",
                f"Episode {ep.number}: {ep.title} — {ep.summary}",
                {"arc": ep.arc, "number": ep.number},
            )

        # Store world lore
        if state.universe:
            self.store(
                "world_lore",
                f"universe_{state.session_id}",
                json.dumps(state.universe, default=str),
                {"session": state.session_id},
            )

        logger.info("State snapshot stored in memory")

    def get_context_for_prompt(self, query: str) -> str:
        """Get relevant memory context for an agent prompt."""
        context_parts = []
        for collection_name in self.COLLECTIONS:
            results = self.query(collection_name, query, n_results=2)
            if results:
                context_parts.append(f"[{collection_name}]")
                for r in results:
                    context_parts.append(f"  - {r['content'][:150]}")
        return "\n".join(context_parts) if context_parts else ""


# Singleton
memory_engine = MemoryEngine()
