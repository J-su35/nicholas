from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any

from qdrant_client import QdrantClient, AsyncQdrantClient 
from qdrant_client.models import PointStruct, VectorParams, Distance



# class QdrantDBABC(ABC):
#     """
#     Interface for loading prompts from an external source.

#     Implementations can load prompt definitions from:
#     - A database
#     - A REST service
#     - S3 or Azure Blob Storage
#     - A YAML or JSON file
#     - LangChain Hub
#     - A prompt-management platform
#     """

#     @abstractmethod
#     def load_prompt(
#         self,
#         *,
#         prompt_key: str,
#         environment: str,
#     ) -> PromptDefinition:
#         """Load a prompt definition from an external source."""
#         raise NotImplementedError


class QdrantDB:
    """
    Manages the Qdrant client connection and lifecycle.

    This class is responsible only for:
    - Creating the Qdrant client
    - Exposing the client
    - Performing health checks
    - Closing the connection

    It should not contain document indexing or search logic.
    """
    def __init__(self,   conn: Dict[str, Any] = None) ->None:
        # config = {
        #     "url": "http://localhost:6333",
        #     "api_key": "crecaichatbot",
        #     "port": None,
        #     "grpc_port": None,
        #     "prefer_grpc": False
        # }        
        # # Connect to Qdrant
        # conn = default_config if conn is None else {**default_config, **conn}
        try:
            # self._client = QdrantClient(**conn)
            # self.async_client = AsyncQdrantClient(**conn)
            print(f"📡 กำลังเชื่อมต่อ Qdrant ไปยังตำแหน่ง: {conn.get('url')} (prefer_grpc={conn.get('prefer_grpc')})")
            self._client = QdrantClient(**conn)
            self.async_client = AsyncQdrantClient(**conn)
            print("✅ เชื่อมต่อ Qdrant Client สำเร็จทั้งคู่")            
        except Exception as e:
            print(f"❌ Error connecting to Qdrant at  {e}")
            raise
        
        self._conn = conn
    def get_collections(self):
        return self._client.get_collections().collections
    def async_reconn(self):
        self.async_client = AsyncQdrantClient(**self._conn)
