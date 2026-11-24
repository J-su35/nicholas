from __future__ import annotations
from abc import ABC, abstractmethod
from dataclasses import asdict, dataclass, field
import hashlib
import logging
import uuid
import asyncio
import json
from qdrant_client import models
from typing import Any, Mapping, Sequence

import sys
from pathlib import Path
project_root = Path(__file__).resolve().parent.parent
if str(project_root) not in sys.path:
    sys.path.append(str(project_root))
from models.models import RAGDocument  
from services.embedservice import Thai2VecEmbeddings as Embeddings
from services.qdrantdbservice import QdrantDB
from helpers.geoscorehelper import geo_score
 
LOGGER = logging.getLogger(__name__)

class Vectordb(QdrantDB):
    def __init__(
        self,
        *,
        # database: QdrantDB,
        # embedding_provider: EmbeddingProvider,
        embedding_provider: Embeddings = None,
        conn: Dict[str, Any] = None
    ) -> None:
        # self._database = database
        # self._client = database.client
        if embedding_provider is None:
            self._embedding = Embeddings()
        else:
            self._embedding = embedding_provider
        if conn is None:
            conn = default_config if conn is None else {**default_config, **conn}
        super().__init__(conn=conn)
    @abstractmethod
    def collection_exists(self, collection_name: str) -> bool:
        """Determine which feature should process the input."""
        raise NotImplementedError     
    @abstractmethod
    def create_collection(self, *, collection_name: str, recreate: bool = False, ) -> None:
        """Determine which feature should process the input."""
        raise NotImplementedError  
    @abstractmethod
    def add_documents( self, *, collection_name: str, documents: Sequence[RAGDocument], ) -> None:
        """Determine which feature should process the input."""
        raise NotImplementedError  
    @abstractmethod
    def search(  self, *, collection_name: str, query: str, limit: int = 5, score_threshold: float | None = None, ) -> tuple[RAGDocument, ...]:
        """Determine which feature should process the input."""
        raise NotImplementedError  
    @abstractmethod
    def delete_collection(self, collection_name: str) -> None:
        """Determine which feature should process the input."""
        raise NotImplementedError                                     
class QdrantVector(Vectordb):
    """
    Encapsulates low-level Qdrant vector operations.

    Responsibilities:
    - Create collections
    - Check whether collections exist
    - Add or update documents
    - Search vectors
    - Convert Qdrant payloads into application documents

    This class does not decide which logical collection a feature should use.
    """
    def __init__(self, collection_name: str = None, embedding_provider: Embeddings = None, conn: Dict[str, Any] = None):
        if collection_name is not None:
            self.collection_name = collection_name
        super().__init__(conn=conn)


    def collection_exists(self, collection_name: str = None) -> bool:
        """Return whether a collection exists."""
        if collection_name is None:
            collecion_name = self.collection_name

        collections = self._client.get_collections().collections

        return any(
            collection.name == collection_name
            for collection in collections
        )

    def create_collection(
        self,
        *,
        collection_name: str,
        recreate: bool = False,
    ) -> None:
        """
        Create a cosine-similarity collection.

        If recreate is True, an existing collection is deleted first.
        This should normally be used only in development or controlled
        migrations.
        """

        from qdrant_client.models import Distance, VectorParams

        if recreate and self.collection_exists(collection_name):
            LOGGER.warning(
                "Recreating Qdrant collection '%s'.",
                collection_name,
            )
            self._client.delete_collection(
                collection_name=collection_name,
            )

        if self.collection_exists(collection_name):
            return

        self._client.create_collection(
            collection_name=collection_name,
            vectors_config=VectorParams(
                size=self._embedding.dimension,
                distance=Distance.COSINE,
            ),
        )

        LOGGER.info(
            "Created Qdrant collection '%s'.",
            collection_name,
        )

    def add_documents(
        self,
        *,
        collection_name: str,
        documents: Sequence[RAGDocument],
    ) -> None:
        """
        Embed and upsert documents into Qdrant.

        Upsert makes this operation safe to repeat when the same document ID
        is used.
        """

        from qdrant_client.models import PointStruct

        if not documents:
            return

        self.create_collection(collection_name=collection_name)

        points: list[PointStruct] = []

        for document in documents:
            vector = self._embedding.embed_text(
                document.content
            )

            point_id = self._stable_point_id(document.document_id)

            payload: dict[str, Any] = {
                "document_id": document.document_id,
                "content": document.content,
                "source": document.source,
                "metadata": dict(document.metadata),
            }

            points.append(
                PointStruct(
                    id=point_id,
                    vector=vector,
                    payload=payload,
                )
            )

        self._client.upsert(
            collection_name=collection_name,
            points=points,
            wait=True,
        )

        LOGGER.info(
            "Upserted %d documents into '%s'.",
            len(points),
            collection_name,
        )

    def search(
        self,
        *,
        collection_name: str = None,
        query: str,
        limit: int = 5,
        score_threshold: float | None = None,
    ) -> tuple[RAGDocument, ...]:
        """
        Perform vector similarity search.

        The current Qdrant client uses query_points. This method keeps the
        provider-specific API isolated from the rest of the application.
        """
        if collection_name is None:
            collection_name = self.collection_name
        if limit <= 0:
            raise ValueError("Search limit must be greater than zero.")

        if not self.collection_exists(collection_name):
            LOGGER.warning(
                "Qdrant collection '%s' does not exist.",
                collection_name,
            )
            return ()
        # print(query)
        # print(collection_name)
        # print(self.head())
        query_vector = self._embedding.embed_query(query)

        response = self._client.query_points(
            collection_name=collection_name,
            query=query_vector,
            limit=limit,
            with_payload=True,
            score_threshold=score_threshold,
        )

        documents: list[RAGDocument] = []

        for point in response.points:

            payload = point.payload or {}
           

            document_id = str(
                payload.get("document_id", point.id)
            )

            content = str(payload.get("content", ""))
            source = str(payload.get("source", "unknown"))
            metadata = payload.get("metadata", {})

            if not isinstance(metadata, Mapping):
                metadata = {}

            documents.append(
                RAGDocument(
                    document_id=point.id,
                    content=point.payload,
                    source=source,
                    score=float(point.score),
                    metadata=dict(metadata),
                )
            )

        return tuple(documents)
    async def geosearch(self, lat: float, lon: float, k: int = 10, max_distance_km: float = 20.0):
        """ใช้ฟีเจอร์ Geo Filter ของ Qdrant โดยตรง ไม่ต้องดึงข้อมูลมาวนลูปเอง"""
        # print(f"getsearch lat:{lat}  , lon:{lon}")
        # print(self.collection_name)   
        try:
            if self.async_client is None: 
                print("resonnect to qdrant")
                await self.async_reconn()
            # print(f"📡 DEBUG URL จริงที่ Async กำลังยิงไปหา: {self.async_client._client.target_init}")
            response = self._client.query_points(
                collection_name=self.collection_name,
                query=None,                 
                query_filter=models.Filter(
                    must=[
                        models.FieldCondition(
                            key="metadata.geo_coord", # ฟิลด์ที่ทำ Geo Index ไว้
                            geo_radius=models.GeoRadius(
                                center=models.GeoPoint(lat=lat, lon=lon),
                                radius=max_distance_km * 1000.0  # เปลี่ยนกิโลเมตรเป็นเมตร
                            ),
                        )
                    ]
                ),
                limit=k,
                with_payload=True
            )
            
            results = []
            for point in response.points:
                metadata =  point.payload.get('metadata', {})
                results.append({
                    "id": str(point.id),
                    "doc": point.payload.get('text', ''),
                    "metadata": point.payload.get('metadata', {}),
                    "geo_score" : geo_score(lat, lon,  metadata["geo_coord"]["lat"], metadata["geo_coord"]["lon"], max_distance_km),
                    "type": "geo_native"
                })
            # print(f"🎉 ดึงข้อมูลสำเร็จ! พบตู้ชาร์จรอบพิกัดนี้ทั้งหมด: {len(results)} สถานี")
            
            return results

        except Exception as e:
            print(f"⚠️ Error in native geo search: {e}")
            return []
    def delete_collection(self, collection_name: str) -> None:
        """Delete a collection."""

        if self.collection_exists(collection_name):
            self._client.delete_collection(
                collection_name=collection_name,
            )

    def head(self):
        try:
            response = self._client.scroll(
                collection_name=self.collection_name,
                limit=1,
                with_payload=True,
                with_vectors=False  # Keep False to avoid flooding the table with raw numbers
            )
            records, _ = response 
            if records:
                payload = records[0].payload
                return json.dumps(payload, indent=4, ensure_ascii=False)
            else :
                return False
            
        except Exception as e:
            print(f"vector head error: {e}")
            self.noti = f"vector head error: {e}"
            return False 

    @staticmethod
    def _stable_point_id(document_id: str) -> str:
        """
        Convert an arbitrary application document ID into a deterministic UUID.

        Qdrant point IDs must be integers or UUIDs.
        """

        namespace = uuid.UUID("00000000-0000-0000-0000-000000000001")

        return(
            uuid.uuid5(namespace, document_id)
        )

async def main():
    default_config = {
    "url": "https://linebot.ngrok.dev/",
    "api_key": "crecaichatbot",
    "port": None,
    "grpc_port": None,
    "prefer_grpc": False
    }    
    collection_mapping={'voltacharging' : ['text' , 'metadata'], 'elexnptt' :  ['text' , 'metadata'] , 'voltafaq' : ['question', 'answer'] }
    vector = QdrantVector(collection_name='elexnptt', conn=default_config)
    # collections = vector.get_collections()
    # print(collections)
    # collections = await vector.async_client.get_collections()
    
    # print("\n🎉 [สำเร็จ] AsyncQdrantClient ทำงานได้ปกติ!")
    # print(f"📦 จำนวนคอลเลกชันที่พบ: {len(collections.collections)}")
    # for col in collections.collections:
    #     print(f"   - {col.name}")    
    print(vector.head())
    
    # points, next_offset = vector._client.scroll(
    #     collection_name="voltacharging",
    #     limit=5,
    #     offset=0,
    #     with_payload=True
    # )
    # for point in points:
    #     payload = point.payload
    #     metadata = payload.get("metadata", {})
    #     print(metadata)


if __name__ == "__main__":
     asyncio.run(main())