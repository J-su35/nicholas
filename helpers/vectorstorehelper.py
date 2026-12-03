from __future__ import annotations
import os
from dotenv import load_dotenv
from abc import ABC, abstractmethod
from dataclasses import asdict, dataclass, field
import hashlib
import logging
import uuid
import json

from typing import Any, Mapping, Sequence

import sys
from pathlib import Path
project_root = Path(__file__).resolve().parent.parent
if str(project_root) not in sys.path:
    sys.path.append(str(project_root))
from models.models import RAGDocument  
from services.embedservice import Thai2VecEmbeddings as Embeddings
from services.qdrantdbservice import QdrantDB
from services.qdrantvectorservice import Vectordb, QdrantVector
collection_mapping={'voltacharging' : ['text' , 'metadata'], 'elexnptt' :  ['text' , 'metadata'] , 'voltafaq' : ['question', 'answer'] }
load_dotenv()
#initial qdrant vector
default_config = {
    "url": os.getenv('QDRANT_URL'),
    "api_key": os.getenv('QDRANT_APIKEY'),
    "port": None,
    "grpc_port": None,
    "prefer_grpc": False
}  
def backupvector(collection_name):
    vector = QdrantVector(collection_name=collection_name, conn=default_config)
    print(f"📦 กำลังสร้าง Snapshot สำหรับ Collection: {collection_name}...")

    # สั่งสร้าง Snapshot
    snapshot_info = vector._client.create_snapshot(collection_name=collection_name)

    print(f"✅ สร้างสำเร็จ!")
    print(f"🔹 ชื่อไฟล์ย่อย: {snapshot_info.name}")
    print(f"🔹 ขนาดไฟล์: {snapshot_info.size} bytes")    
def addcoordtovector(collection_name):
    """
            function to add new metadata to charging station vector stors volta and ptt
            existing volta document:
                {
                    "text": "ชื่อสถานี: PEA VOLTA เมืองยะลา ที่ตั้ง: การไฟฟ้าส่วนภูมิภาค กฟจ.ยะลา ที่อยู่: สะเตงนอก/เมือง/ยะลา พิกัดแผนที่: 6.522706018,101.2712907 เครื่องอัดประจุ: 50kW 2 เครื่อง",
                    "metadata": {
                        "ชื่อสถานี": [
                            "PEA VOLTA เมืองยะลา"
                        ],
                        "lat": 6.522706018,
                        "lon": 101.2712907
                    }
                }        
            exsiting ptt document:
                {
                    "text": "สถานี: เทอร์มินอล 21 โคราช | ผู้ให้บริการ: PTT | ที่ตั้ง: 99 ถ.มิตรภาพ ต.ในเมือง อ.เมืองนครราชสีมา นครราชสีมา 30000 | พิกัด: 102.0882,14.98156,0",
                    "metadata": {
                        "station_name": "เทอร์มินอล 21 โคราช",
                        "provider": "PTT",
                        "power": null,
                        "location": "99 ถ.มิตรภาพ ต.ในเมือง อ.เมืองนครราชสีมา นครราชสีมา 30000",
                        "coordinates": "102.0882,14.98156,0",
                        "province": "นครราชสีมา"
                    }
                }        
            add new metadata field
            "geo_coord": {                     
                "lat": 14.98156,
                "lon": 102.0882
            },
    """    
    vector = QdrantVector(collection_name=collection_name, conn=default_config)
    # print(vector.head())
    points, next_offset = vector._client.scroll(
        collection_name=collection_name,
        limit=300,
        offset=0,
        with_payload=True
    )    
    for point in points:
        payload = point.payload
        metadata = payload.get("metadata", {})
        print(f"กำลังประมวลข้อมูล {payload.get("text", {})}")
        try:
            if collection_name == "voltacharging":
                lat = float(metadata.get("lat", ""))
                lon = float(metadata.get("lon", ""))
            elif  collection_name == "elexnptt":
                coord_str = metadata.get("coordinates") # "102.0882,14.98156,0"    
                parts = coord_str.split(",")
                lat = float(parts[1])
                lon = float(parts[0])   
            metadata["geo_coord"] = {
                "lat": lat,
                "lon": lon
            }
            payload["metadata"] = metadata 
            vector._client.set_payload(
                    collection_name=collection_name,
                    payload=payload,
                    points=[point.id]
            )
        except Exception as e:
            print(f"ข้าม Point ID {point.id} เนื่องจากแปลงพิกัดไม่สำเร็จ: {e}")                        
    print("✅ แปลงข้อมูลเก่าเรียบร้อยแล้ว!")
def main():
    # backupvector('elexnptt')
    addcoordtovector('elexnptt')
    vector = QdrantVector(collection_name='elexnptt', conn=default_config)
    print(vector.head())

if __name__ == "__main__":
    main()


