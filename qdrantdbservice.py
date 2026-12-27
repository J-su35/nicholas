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


def main() -> None:
    import os
    import shlex
    import json
    from pathlib import Path
    from urllib.parse import urlsplit

    env_file = Path(__file__).with_name(".env")
    settings = {}
    if env_file.is_file():
        for line in env_file.read_text(encoding="utf-8").splitlines():
            name, _, value = line.partition("=")
            name = name.strip().removeprefix("export ").strip()
            if name in {"QDRANT_URL", "QDRANT_APIKEY"}:
                settings[name] = " ".join(shlex.split(value, comments=True))

    url = os.getenv("QDRANT_URL", settings.get("QDRANT_URL"))
    if not url:
        raise SystemExit("Set QDRANT_URL in .env or in the environment.")

    conn = {
        "url": url,
        "api_key": os.getenv("QDRANT_APIKEY", settings.get("QDRANT_APIKEY")),
    }
    if urlsplit(url).scheme == "https":
        conn["port"] = 443

    db = QdrantDB(conn)
    print([collection.name for collection in db.get_collections()])


    collection_name = "voltacharging"

    # ดูรายละเอียด Collection
    # info = db._client.get_collection(
    #     collection_name=collection_name
    # )

    # print("Status:", info.status)
    # print("จำนวนข้อมูล:", info.points_count)
    # print("Vector Config:", info.config.params.vectors)

    # # ดึงข้อมูล 5 รายการแรก
    # points, next_offset = db._client.scroll(
    #     collection_name=collection_name,
    #     # limit=5,
    #     with_payload=True,
    #     with_vectors=False
    # )

    # for point in points:
    #     print("=" * 60)
    #     print("ID:", point.id)
    #     print(json.dumps(
    #         point.payload,
    #         indent=4,
    #         ensure_ascii=False
    #     ))

    keyword = "การไฟฟ้าส่วนภูมิภาค"
    offset = None
    count = 0

    while True:
        points, offset = db._client.scroll(
            collection_name=collection_name,
            offset=offset,
            with_payload=True,
            with_vectors=False
        )

        for point in points:
            payload = point.payload or {}
            text = payload.get("text")

            # แสดงเฉพาะ text ที่ไม่มีคำที่กำหนด
            if isinstance(text, str) and keyword not in text:
                count += 1
                print("=" * 60)
                print("ลำดับ:", count)
                print("ID:", point.id)
                print("Text:", text)
                print("Metadata:", json.dumps(
                    payload.get("metadata"),
                    indent=4,
                    ensure_ascii=False
                ))

        if offset is None:
            break

    print(f"\nพบทั้งหมด {count} รายการ")


if __name__ == "__main__":
    main()


