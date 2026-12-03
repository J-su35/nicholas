"""
gmap function for get google map  link and extract lat, lon
for example
gmap(https://maps.app.goo.gl/GbxfdjKf6KWMCc5u5?g_st=al)
shoule return 12.000,101.0000
"""
import re
import httpx
from urllib.parse import unquote, urlparse

async def gmap(short_url):
    # 1. กำหนด Header เพื่อปลอมตัวเป็น Web Browser (ป้องกันโดนบล็อก)
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/115.0.0.0 Safari/537.36"
        )
    }

    try:
        print(short_url)
        async with httpx.AsyncClient() as client:
            # ใช้ await หน้าคำสั่ง get และเปลี่ยนพารามิเตอร์เป็น follow_redirects=True
            response = await client.get(
                url=short_url, 
                headers=headers, 
                follow_redirects=True
            )
            # ดึง URL ตัวเต็มที่ถูกแกะออกมาเรียบร้อยแล้ว
            final_url = str(response.url)

        

        pin_match = re.search(r"!3d(-?\d+\.\d+)!4d(-?\d+\.\d+)", final_url)
        if pin_match:
            lat, lon = pin_match.group(1), pin_match.group(2)
            return float(lat), float(lon)

        # แบบที่ 2: พิกัดจุดกึ่งกลางหน้าจอ (ค้นหาหลังสัญลักษณ์ @)
        center_match = re.search(r"@(-?\d+\.\d+),(-?\d+\.\d+)", final_url)
        if center_match:
            lat, lon = center_match.group(1), center_match.group(2)
            return float(lat), float(lon)

        # แบบที่ 3: พิกัดจาก Query parameter (ค้นหา query=lat,lon)
        query_match = re.search(
            r"query=(-?\d+\.\d+)%2C(-?\d+\.\d+)", final_url
        ) or re.search(r"query=(-?\d+\.\d+),(-?\d+\.\d+)", final_url)
        if query_match:
            lat, lon = query_match.group(1), query_match.group(2)
            return float(lat), float(lon)

        return None, None

    except Exception as e:
        return None, None, f"เกิดข้อผิดพลาดในการเชื่อมต่อ: {e}"

async def parse_maps_url(short_url: str) -> str:
  headers = {
      "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
  }

  try:
    async with httpx.AsyncClient(
        headers=headers, follow_redirects=True, timeout=10.0
    ) as client:
      response = await client.get(short_url)
      # Convert httpx.URL object to str before calling unquote
      full_url = unquote(str(response.url))
  except Exception as e:
    return f"เกิดข้อผิดพลาดในการดึงลิงก์: {e}"

  # --- เช็กกรณีแบบ 2 จุด (เส้นทาง) ---
  dir_match = re.search(r"/maps/dir/([^/]+)/([^/]+)", full_url)
  data_coords = re.findall(r"!1d([0-9.-]+)!2d([0-9.-]+)", full_url)

  if dir_match:
    origin_raw = dir_match.group(1).split("@")[0].strip()
    dest_raw = dir_match.group(2).split("@")[0].strip()

    pt_a = origin_raw.split(",") if "," in origin_raw else [origin_raw]
    pt_b = dest_raw.split(",") if "," in dest_raw else [dest_raw]

    lat_a, lon_a = (
        (pt_a[0], pt_a[1]) if len(pt_a) == 2 else ("ไม่ระบุ", "ไม่ระบุ")
    )
    lat_b, lon_b = (
        (pt_b[0], pt_b[1]) if len(pt_b) == 2 else ("ไม่ระบุ", "ไม่ระบุ")
    )

    if lat_a == "ไม่ระบุ" and len(data_coords) >= 2:
      lon_a, lat_a = data_coords[0]
      lon_b, lat_b = data_coords[1]

    return f"{lat_a}, {lon_a} \n {lat_b}, {lon_b}"

  elif len(data_coords) >= 2:
    lon_a, lat_a = data_coords[0]
    lon_b, lat_b = data_coords[1]
    return f"{lat_a}, {lon_a} \n {lat_b}, {lon_b}"

  # --- เช็กกรณีแบบ 1 จุด (ปักหมุด) ---
  pin_match = re.search(r"!3d([0-9.-]+)!4d([0-9.-]+)", full_url)
  at_match = re.search(r"@([0-9.-]+),([0-9.-]+)", full_url)

  if pin_match:
    lat, lon = pin_match.group(1), pin_match.group(2)
    return f"{lat}, {lon}"
  elif at_match:
    lat, lon = at_match.group(1), at_match.group(2)
    return f"{lat}, {lon}"

  return "❌ ไม่สามารถดึงพิกัดจากลิงก์นี้ได้"

def is_maps_url(text: str) -> bool:
  if not isinstance(text, str):
    return False
  try:
    result = urlparse(text.strip())
    if result.scheme not in ("http", "https") or not result.netloc:
      return False

    domain = result.netloc.lower()
    allowed_domains = ("maps.app.goo.gl", "goo.gl", "://google.com")
    return domain in allowed_domains or domain.startswith("www.google.")
  except ValueError:
    return False


async def main():
  
  url = "https://maps.app.goo.gl/2tRBREQgzyeBgbdJ9?g_st=al"
#   result = await parse_maps_url(url)
  result = is_maps_url(url)
  print(result)




if __name__ == "__main__":
  import asyncio
  asyncio.run(main())