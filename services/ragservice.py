

from __future__ import annotations

from typing import Mapping, List, Any



import sys
from pathlib import Path
project_root = Path(__file__).resolve().parent.parent
if str(project_root) not in sys.path:
    sys.path.append(str(project_root))
from models.models import RAGDocument  
from services.qdrantvectorservice import Vectordb

class RAGStore:
    """
    Logical application-level RAG service.

    Responsibilities:
    - Hide Qdrant collection names from feature handlers
    - Map logical knowledge bases to physical Qdrant collections
    - Provide application-friendly add and search methods
    - Enforce retrieval limits and validation

    Feature handlers should depend on this class instead of directly
    depending on QdrantVector.
    """

    def __init__(
        self,
        *,
        vector_store: Vectordb,
        collection_mapping: Mapping[str, str],
        default_limit: int = 5,
        max_limit: int = 20,
        asynctask: bool = False,
    ) -> None:
        if default_limit <= 0:
            raise ValueError("Default retrieval limit must be positive.")

        if max_limit < default_limit:
            raise ValueError(
                "Maximum retrieval limit cannot be smaller than default limit."
            )

        self._vector_store = vector_store
        self._collection_mapping = dict(collection_mapping)
        self._default_limit = default_limit
        self._max_limit = max_limit

    def initialize_collections(self) -> None:
        """Create all configured logical RAG collections."""

        for physical_collection in self._collection_mapping.values():
            self._vector_store.create_collection(
                collection_name=physical_collection,
            )

    def add_documents(
        self,
        *,
        knowledge_base: str,
        documents: tuple[RAGDocument, ...],
    ) -> None:
        """Add documents to a logical knowledge base."""

        physical_collection = self._resolve_collection(
            knowledge_base
        )

        self._vector_store.add_documents(
            collection_name=physical_collection,
            documents=documents,
        )

    def search(
        self,
        *,
        knowledge_base: str,
        query: str,
        limit: int | None = None,
        score_threshold: float | None = None,
        point_keys: List[Any] = None,
    ) -> str:
        """
        Search a logical knowledge base.

        The feature does not need to know whether the backend is Qdrant,
        another vector database, or a hybrid search engine.
        """

        if not query.strip():
            raise ValueError("RAG search query cannot be empty.")

        requested_limit = limit or self._default_limit

        if requested_limit > self._max_limit:
            requested_limit = self._max_limit

        # physical_collection = self._resolve_collection(
        #     knowledge_base
        # )

        responses = self._vector_store.search(
            collection_name=knowledge_base,
            query=query,
            limit=requested_limit,
            score_threshold=score_threshold,
        )
        content_parts = []
        if point_keys is not None:
            
            
            for payload in responses :
                _tmpval = []
                for key in point_keys:

                    value = payload.content.get(key)
                    # print(value)
                    if value:
                        _tmpval.append(f"{key.capitalize()}: {value}")
                         
                content_parts.append(f'context_id: {payload.document_id} \n {"\n".join(_tmpval)}')
            combined_contents = "\n".join(content_parts)
        else:
            for payload in responses :
                combined_content = "\n".join( f"{key.capitalize()}: {value}" 
                        for key, value in payload.items() 
                        if value  
                    )                
        return combined_contents

    def _resolve_collection(self, knowledge_base: str) -> str:
        try:
            return self._collection_mapping[knowledge_base]
        except KeyError as exc:
            raise KeyError(
                f"Unknown logical knowledge base: '{knowledge_base}'."
            ) from exc