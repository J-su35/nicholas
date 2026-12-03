"""
routing and get lat lon for every 100 km
input : [{lat, lon}, {lat, lon}]  start , stop
return list[lot, lon]
"""
import re
import httpx
import json
import sys
import os
import asyncio
import urllib.parse
import requests
from typing import Any, Callable, Dict, Mapping, Tuple, List
from dotenv import load_dotenv
from pathlib import Path
project_root = Path(__file__).resolve().parent.parent
if str(project_root) not in sys.path:
    sys.path.append(str(project_root))

import logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("logcrec")
rootpath = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  
load_dotenv()

routeurl = os.getenv('ROUTE_URL') 
routeapi = os.getenv('ROUTE_API') 


def get_routinglink(coord: Dict[str, Any] , stop_points: list) -> str:
    """
    [Async] ฟังก์ชันสร้างลิงก์ Google Maps นำทางพร้อมจุดแวะชาร์จรถ EV
    """    
    try:
        origin= f"{coord[0]['lat']},{coord[0]['lon']}"
        destination=f"{coord[1]['lat']},{coord[1]['lon']}"
        base_url = "https://google.com/maps/dir/?api=1"
        
        params = {
            "origin": origin,
            "destination": destination
        }
        
        if stop_points:
            # 🟢 แกะแยกพิกัด lat และ lon ของแต่ละจุดออกมาร้อยต่อกันด้วยเครื่องหมาย |
            waypoints_str = "|".join([f"{lat},{lon}" for lat, lon in stop_points])
            params["waypoints"] = waypoints_str
            
        # ทำการแปลงรหัสตัวอักษรพิเศษ (URL Encode) ป้องกันเครื่องหมายท่อ | หลุดคิว
        final_url = f"{base_url}&{urllib.parse.urlencode(params)}"
        
        logger.info(f"✨ Successfully generated async trip plan link with {len(stop_points)} waypoints")
        return final_url
        
    except Exception as e:
        logger.error(f"🚨 Failed to generate tripplan link: {e}")
        return ""

def extract_llm_response(llm_text: str) -> Tuple[str, List[Tuple[float, float]]]:
    """
    [Async] แยกคำตอบของ LLM ออกเป็น 2 ค่า:
    Value 1: ข้อความภาษาไทยสถิติภาพรวมทริป (สำหรับให้แชตบอทพ่นตอบผู้ใช้)
    Value 2: รายการพิกัด [(lat, lon), ...] (สำหรับส่งเข้าฟังก์ชันสร้างลิงก์ Google Maps)
    """
    # 1. กำหนดคีย์หลักที่ระบุไว้ใน System Prompt เพื่อใช้แบ่งครพย์
    split_keyword = "📦 ข้อมูลโครงสร้างเชิงลึกสำหรับระบบ (JSON Mapping Output):"
    
    # กำหนดค่าเริ่มต้นไว้เผื่อกรณีเกิดเหตุฉุกเฉิน AI พิมพ์ JSON พัง
    user_message = llm_text
    waypoints = []

    try:
        if split_keyword in llm_text:
            # 🟢 [จุดตัดแบ่งฝั่ง ✨] แยกข้อความออกเป็นส่วนบน (ภาษาไทย) และส่วนล่าง (JSON)
            parts = llm_text.split(split_keyword)
            user_message = parts[0].strip()  # ส่วนที่ 1: ข้อความภาษาไทย
            json_part = parts[1].strip()     # ส่วนที่ 2: ข้อความดิบ JSON Array
            
            # ดักคลีนเผื่อ AI เผลอใส่ Markdown Tag ```json มาล้อมรอบ
            json_part = re.sub(r"^```json\s*|^```\s*|```$", "", json_part, flags=re.MULTILINE).strip()
            
            # แปลงข้อความสตริงให้กลายเป็น Python List ของวัตถุพิกัด
            station_list = json.loads(json_part)
            
            # 🟢 [จุดคัดกรองพิกัด 🎯] แกะเฉพาะค่า lat, lon มาปั้นให้อยู่ในรูปของ List of Tuples
            # เพื่อให้สอดคล้องกับฟังก์ชันสร้างลิงก์ Google Maps ของคุณ
            for station in station_list:
                lat = float(station.get("lat", 0.0))
                lon = float(station.get("lon", 0.0))
                if lat != 0.0 and lon != 0.0:
                    waypoints.append((lat, lon))
                    
            logger.info(f"✨ Successfully extracted LLM response. Found {len(waypoints)} stop points.")
        else:
            logger.warning("⚠️ Split keyword not found in LLM text. Using whole text as message.")
            
    except Exception as e:
        logger.error(f"🚨 Failed to extract JSON array from LLM response: {e}")
        # หากส่วน JSON พัง ตัวแปร user_message ก็จะยังคงมีเนื้อหาข้อความภาษาไทยดั้งเดิมอยู่ ปลอดภัยต่อระบบ

    return user_message, waypoints



def get_route_latlon(coord:list):
    
    payload = json.dumps({
    "locations": [
        {
        "lat": coord[0]["lat"],
        "lon": coord[0]["lon"],
        "type": "break"
        },
        {
        "lat": coord[1]["lat"],
        "lon": coord[1]["lon"],
        "type": "break"
        }
    ],
    "costing": "auto",
    "directions_options": {
        "units": "kilometers",
        "language": "th-TH" 
    }
    })
    print(f"get stadia payload {payload}")
    headers = {
    'Content-Type': 'application/json',
    'Authorization': routeapi
    }
    try:
        # 🟢 เปลี่ยนมาใช้ requests.post ส่งผ่าน data=payload ดิบตรงๆ
        response = requests.post(
            routeurl, 
            headers=headers, 
            data=payload,
            timeout=10.0  # ตั้งเวลาตัดสายหากเซิร์ฟเวอร์ตอบช้าเกิน 10 วินาที
        )
        
        # บังคับเช็กสถานะ Network (จะพ่น Error ทันทีถ้าได้รหัส 4xx หรือ 5xx)
        response.raise_for_status()
        
        logger.info("📥 Successfully fetched Stadia route data via requests (Sync)")
        
        # ส่งต่อข้อมูล JSON ที่ได้ให้ฟังก์ชันสกัดพิกัดจริงรายกิโลเมตรประมวลผลต่อ
        return generate_cleaned_route_with_gps(response.json())
        
    except requests.exceptions.HTTPError as exc:
        logger.error(f"🚨 HTTP Error occurred: {exc.response.status_code} - {exc.response.text}")
        return {}
    except requests.exceptions.RequestException as e:
        logger.error(f"🚨 Connection error in Stadia requests Client: {e}")
        return {}
    # async with httpx.AsyncClient() as client:
    #     try:
    #         # 🟢 [จุดแก้ไขสำคัญ ✨] เปลี่ยนเป็น Method POST และส่งผ่านไอพี /v1/route เจาะจงตามคู่มือ Stadia
    #         response = await client.post(
    #             routeurl, 
    #             headers=headers, 
    #             content=payload,
    #             timeout=10.0 # ตั้งเวลาตัดสายหาก Broker ตอบช้าเกิน 10 วินาที
    #         )
            
    #         # บังคับเช็กสถานะ Network (จะพ่น Error ทันทีถ้าได้รหัส 4xx หรือ 5xx)
    #         response.raise_for_status()
            
    #         logger.info("📥 Successfully fetched Stadia route data via Async HTTPX")
    #         return generate_cleaned_route_with_gps(response.json())
            
    #     except httpx.HTTPStatusError as exc:
    #         logger.error(f"🚨 HTTP Error occurred: {exc.response.status_code} - {exc.response.text}")
    #         return {}
    #     except Exception as e:
    #         logger.error(f"🚨 Connection error in Stadia Async Client: {e}")
    #         return {}
    
def decode_polyline_6(polyline_str: str):
    """
    ถอดรหัส Encoded Polyline (Valhalla 6-decimal format) 
    แปลงเป็นรายชื่อพิกัด [{"lat": float, "lon": float}, ...]
    """
    index, length = 0, len(polyline_str)
    lat, lng = 0, 0
    coordinates = []

    while index < length:
        # ถอดรหัส Latitude
        shift, result = 0, 0
        while True:
            b = ord(polyline_str[index]) - 63
            index += 1
            result |= (b & 0x1f) << shift
            shift += 5
            if b < 0x20:
                break
        dlat = ~(result >> 1) if (result & 1) else (result >> 1)
        lat += dlat

        # ถอดรหัส Longitude
        shift, result = 0, 0
        while True:
            b = ord(polyline_str[index]) - 63
            index += 1
            result |= (b & 0x1f) << shift
            shift += 5
            if b < 0x20:
                break
        dlng = ~(result >> 1) if (result & 1) else (result >> 1)
        lng += dlng

        # ทศนิยม 6 ตำแหน่งสำหรับ Stadia/Valhalla
        coordinates.append({
            "lat": lat / 1000000.0,
            "lon": lng / 1000000.0
        })
        
    return coordinates


def generate_cleaned_route_with_gps(response_data: dict) -> str:
    """
    สกัดข้อมูลเส้นทางพร้อมคำนวณหาพิกัด GPS จริง ณ กม.ที่ต้องการส่งให้ AI
    """
    try:
        trip = response_data.get("trip", {})
        legs = trip.get("legs", []) if trip else []
        
        total_km = 0.0
        last_road = ""
        clean_route_lines = []
        all_coords = []

        # 1. รวบรวมและถอดรหัสเส้นพิกัดทั้งหมดในทริป
        for leg in legs:
            shape_str = leg.get("shape", "")
            if shape_str:
                all_coords.extend(decode_polyline_6(shape_str))

        # 2. สกัดจุดเปลี่ยนเส้นทางและระยะทางสะสม
        for leg in legs:
            maneuvers = leg.get("maneuvers", [])
            for m in maneuvers:
                total_km += float(m.get("length", 0))
                street_names = m.get("street_names", [])
                road = street_names[0].strip() if street_names and street_names[0] else ""
                
                if road == "7": 
                    road = "มอเตอร์เวย์ สาย 7"
                elif road == "31": 
                    road = "ทางหลวงหมายเลข 31 (วิภาวดี/โทลล์เวย์)"

                if road and road != last_road:
                    clean_route_lines.append(f"กม. {total_km:.1f}: เข้าสู่ {road}")
                    last_road = road

        # 3. 🚀 คำนวณหาพิกัด GPS จริง ณ กิโลเมตรเป้าหมาย (100, 200, 300, 400, 500)
        target_kms = [100, 200, 300, 400, 500]
        gps_checkpoints = []
        total_coords = len(all_coords)

        if total_coords > 0 and total_km > 0:
            for target in target_kms:
                if total_km >= target:
                    # หาตำแหน่งดัชนี (Index) ที่สัมพันธ์กับสัดส่วนระยะทางในทริปจริง
                    target_index = int((target / total_km) * (total_coords - 1))
                    point = all_coords[target_index]
                    gps_checkpoints.append(
                        {"lat": point['lat'], "lon": point['lon']}
##                        f"กม.ที่ {target} พิกัดจริงคือ Lat: {point['lat']:.6f}, Lon: {point['lon']:.6f}"
                    )

        # 4. ประกอบร่างเป็นข้อความคลีนส่งให้ Gemini
##        final_text = f"ระยะทางรวมทั้งหมด: {total_km:.1f} กม.\n\n"
##        final_text += "📍 [พิกัด GPS จริง ณ จุดที่ต้องแวะชาร์จ]:\n" + "\n".join(gps_checkpoints) + "\n\n"
##        final_text += "🛣️ [จุดเปลี่ยนเส้นทางสำคัญ]:\n" + "\n".join(clean_route_lines)
##        
        logger.info("Extract route with real GPS coordinates successful!")
        return {"distance":  int(total_km), "chargelocation" : gps_checkpoints}

    except Exception as e:
        logger.error(f"Error generating route with GPS: {e}")
        return ""

def clean_route_data(response_data: dict) -> str:
    """
    สกัดและคลีนข้อมูลเส้นทางจาก Stadia Maps Response สำหรับส่งให้ AI อ่าน
    """
    try:
        # ใช้ .get() ซ้อนกัน เพื่อดึงข้อมูลอย่างปลอดภัยแบบเดียวกับตัวแปร ?. ใน JS
        trip = response_data.get("trip", {})
        legs = trip.get("legs", []) if trip else []
        
        checkpoints = []
        total_km = 0.0
        last_road = ""

        # ลูปเจาะลึกเข้าไปในเส้นทาง (Legs) และจุดเลี้ยว (Maneuvers)
        for leg in legs:
            maneuvers = leg.get("maneuvers", [])
            for m in maneuvers:
                # 1. คำนวณระยะทางสะสม
                total_km += float(m.get("length", 0))
                
                # 2. ดึงชื่อถนนเส้นปัจจุบัน
                street_names = m.get("street_names", [])
                road = street_names[0].strip() if street_names and street_names[0] else ""
                
                # 3. แปลงเลขทางหลวงให้ AI อ่านง่ายขึ้น
                if road == "7": 
                    road = "มอเตอร์เวย์ สาย 7"
                elif road == "31": 
                    road = "ทางหลวงหมายเลข 31 (วิภาวดี/โทลล์เวย์)"

                # 4. บันทึกเฉพาะจุดที่มีชื่อถนน และต้องไม่ซ้ำกับถนนเส้นก่อนหน้า
                if road and road != last_road:
                    checkpoints.append(f"กม. {total_km:.1f}: เข้าสู่ {road}")
                    last_road = road

        # 5. จัดรูปแบบข้อความสรุปปลายทาง
        checkpoints_text = "\n".join(checkpoints)
        final_text = f"ระยะทางรวมทั้งหมด: {total_km:.1f} กม.\nจุดเปลี่ยนเส้นทางสำคัญ:\n{checkpoints_text}"
        
        logger.info("Extract and clean route data 100% success!")
        return final_text

    except Exception as e:
        logger.error(f"Error cleaning route data: {e}")
        return ""