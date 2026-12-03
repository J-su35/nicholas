import math

def geo_score(
    input_lat: float, 
    input_lon: float, 
    target_lat: float, 
    target_lon: float, 
    max_distance_km: float = 20.0
) -> float:
    """คำนวณและส่งกลับค่าคะแนนภูมิศาสตร์เดี่ยว (0.0 - 1.0) โดยอ้างอิงจากระยะทางจริงและรัศมีสูงสุด"""
    
    # 1. คำนวณระยะทางจริง (Haversine Formula) ออกมาเป็นกิโลเมตร
    dlat = math.radians(target_lat - input_lat)
    dlon = math.radians(target_lon - input_lon)
    
    a = (math.sin(dlat / 2) ** 2 + 
         math.cos(math.radians(input_lat)) * math.cos(math.radians(target_lat)) * 
         math.sin(dlon / 2) ** 2)
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
    distance_km = 6371.0 * c  # รัศมีของโลก 6371 กม.

    # 2. แปลงระยะทางเป็นคะแนนสเกล 0.0 - 1.0
    if distance_km >= max_distance_km:
        return 0.0
        
    geo_score = 1.0 - (distance_km / max_distance_km)
    return round(geo_score, 4)
def main():
    user_lat, user_lon = 14.93135, 102.0567
    station_lat, station_lon = 14.9570521137, 102.1259999972 
    score = geo_score(user_lat, user_lon, station_lat, station_lon)
    print(score)
if __name__ == "__main__":
    main()