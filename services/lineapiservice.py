import os
import json
import httpx  
from dotenv import load_dotenv
load_dotenv()
class LineapiService :
    def __init__(self, token: str = None, url:str =None) -> None:
        if token is None:
            self.Authorization = 'Bearer ' + os.getenv('LINE_ACCESS_TOKEN')
        if url is None:
            self.url = os.getenv('LINE_URL')
    async def post(self, replyToken: str, msg: str):
        Authorization = self.Authorization
        _msg = {
            "replyToken": replyToken,
            "messages": [{"type": "text", "text": msg}]
        }   
             
        async with httpx.AsyncClient() as client:
            try:
                # 3. ใส่ await หน้าคำสั่ง post และเปลี่ยนจาก data=json.dumps เป็น json=_msg ได้เลยครับ คลีนกว่า
                response = await client.post(
                    url=self.url, 
                    headers={
                        "Content-Type": "application/json",
                        "Authorization": Authorization
                    }, 
                    json=_msg  
                )      
                if response.status_code == 200:
                    print("📤 ส่งข้อความกลับหาผู้ใช้ทาง LINE สำเร็จ")
                    return True
                else:
                    print(f"⚠️ LINE API คืนสถานะผิดพลาด: {response.status_code} - {response.text}")
                    return False
            except Exception as e:
                print(f"❌ เกิดข้อผิดพลาดในการเชื่อมต่อเครือข่ายผ่าน httpx: {e}")             
                return False         