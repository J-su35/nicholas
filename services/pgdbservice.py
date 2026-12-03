import logging
import asyncio
import sys
import os
from pathlib import Path
from typing import Dict, Any, List, Optional
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker, async_scoped_session
from sqlalchemy import select, text

from dotenv import load_dotenv
project_root = Path(__file__).resolve().parent.parent
if str(project_root) not in sys.path:
    sys.path.append(str(project_root))

from models.logmodel import Base, LLMConversationLog as Llmlog, LLMMessage as Llmmessage

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

    # Load environment variables
load_dotenv()
_dbconfig = {
              "host" : os.getenv('PG_HOST') , 
              "user" : os.getenv('PG_USER') , 
              "pwd" : os.getenv('PG_PWD') , 
              "port" : os.getenv('PG_PORT') , 
              "db" : os.getenv('PG_DB') , 
    }

class Pgdbservice:
    def __init__(self, db_config: Dict[str, Any] =_dbconfig) -> None:
        self.config = db_config
        self.engine = None
        self.session_factory = None

    async def initialize(self) -> None:
        """connect to DB Host and check existing table"""
        try:
            # 💡 แปลงค่า config เป็นตัวแปร Connection String ของ asyncpg
            db_url = (
                f"postgresql+asyncpg://{self.config['user']}:{self.config['pwd']}"
                f"@{self.config['host']}:{self.config.get('port', 5432)}/{self.config['db']}"
            )
            
            logger.info("🐘 กำลังเปิดใช้งาน SQLAlchemy Async Engine...")
            # เปิดใช้ระบบจัดสรรท่อส่งคำสั่ง (Connection Pool) อัตโนมัติหลังบ้าน
            self.engine = create_async_engine(
                                db_url, 
                                echo=False, 
                                pool_size=5, 
                                max_overflow=10,
                                pool_pre_ping=True,
                                pool_recycle=1800
                                            )
            
            # สร้างตัวผลิต Session สำหรับเรียกใช้งานในลูป Async
            self.session_factory = async_sessionmaker(
                bind=self.engine, 
                class_=AsyncSession, 
                expire_on_commit=False
            )
            self.async_session_maker = async_sessionmaker(
                bind=self.engine, 
                expire_on_commit=False
            )            
            
            # 📦 สั่งตรวจสอบและสร้างตารางรวมถึง Index อัตโนมัติจากตัวแปรโมดูล Base
            async with self.engine.begin() as conn:
                await conn.run_sync(Base.metadata.create_all)
                
            logger.info("✅ เชื่อมต่อและตั้งค่าระบบ Async ORM สำเร็จ")
        except Exception as e:
            logger.error(f"❌ ระบบ Async ORM ตั้งค่าล้มเหลว: {e}")
            raise

    async def add_llm_message(self, message: Llmmessage) -> bool:
        """รับอินสแตนซ์วัตถุของ LLMMessage ดึงค่าไปบันทึกผ่านระบบ ORM (ไม่ต้องเขียนคำสั่ง SQL เอง)"""
        try:
            # ดึงค่าข้อมูลดิบมาจาก Dataclass ของคุณ
            vals = message.to_db()
            
            # 🟢 สร้าง Object ของตารางขึ้นมาจากคลาสโมเดลตรงๆ (สะอาดตามาก)
            db_log = Llmlog(
                request_id=vals["request_id"],
                user_id=vals["user_id"],
                conversation_id=vals["conversation_id"],
                feature=vals["feature"],
                handler=vals["handler"],
                model_name=vals["model_name"],
                provider_name=vals["provider_name"],
                prompt_name=vals["prompt_name"],
                system_prompt=vals["system_prompt"],
                user_question=vals["user_question"],
                llm_response=vals["llm_response"],
                status=vals["status"],
                error_message=vals["error_message"],
                input_tokens=vals["input_tokens"],
                output_tokens=vals["output_tokens"],
                total_tokens=vals["total_tokens"],
                latency_ms=vals["latency_ms"],
                metadata=message.llmmetadata, 
                created_at=vals["created_at"]
            )
            
            # เปิด Session ดันวัตถุเข้าสู่ขั้นตอนเซฟลงฐานข้อมูลแบบ Async
            # async with self.session_factory() as session:
            #     async with session.begin():
            #         session.add(db_log)
            async with self.session_factory() as session:
                try:
                    async with session.begin():
                        # แปลงข้อมูลให้อยู่ในรูปแบบของ Model สอดคล้องกับตารางของคุณ
                        # db_data = llmlog.to_db() 
                        session.add(db_log)
                        
                    # สั่ง commit และเคลียร์ข้อมูลออกจากหน่วยความจำอย่างปลอดภัย
                    await session.flush() 
                    # await session.commit()
                    logger.info(f"[ORM Log] SUCCESS Request: {db_log.request_id}")
                    return True            
                except Exception as e:
                    # await session.rollback() # หากพังให้ถอยกลับเฉพาะงานนี้
                    logger.error(f"Database error: {e}")
                    return False            
            logger.info(f"[ORM Log] SUCCESS Request: {vals['request_id']}")
            return True
        except Exception as e:
            logger.error(f"[ORM Log] Error: {e}")
            return False
    async def user_conversation(self, user_id: str, limit: int = 6) -> List[Dict[str, Any]]:
        """ดึงประวัติการคุยล่าสุดแบบสลับคู่สนทนา เพื่อทำคลังความจำย้อนหลังป้อนให้ AI"""
        async with self.session_factory() as session:
            # 🟢 ใช้ Syntax คิวรี่ของ SQLAlchemy 2.0 (Select เหมือนภาษาเขียนทั่วไป)
            stmt = (
                select(Llmlog)
                .where(Llmlog.user_id == user_id)
                .order_by(Llmlog.created_at.desc())
                .limit(limit)
            )
            result = await session.execute(stmt)
            # ดึงข้อมูลออกมาแกะกล่องเป็นแถวรายชื่อ
            rows = result.scalars().all()
            
            # แปลงแถวข้อมูลกลับเป็น Python Dict เพื่อความสะดวกในการไปส่งต่อยัด prompt
            return [
                {
                    "conversation_id" : f"{r.conversation_id or 'unknown'}",
                    "question": f"{r.user_question or 'unknown'}",
                    "answer": f"{r.llm_response or 'unknown'}",
                    "feature": f"{r.feature or 'unknown'}.{r.handler or 'unknown'}",
                    "time": r.created_at.isoformat()
                }
                for r in rows
            ]
    def _clean_spaced_text(self, text: str) -> str:
        """
        Cleans the input text by removing malformed character spacing issues 
        caused by log storage errors (e.g., 'เ ต ิ ม เ ง ิ น' -> 'เติมเงิน').
        """
        if not text:
            return ""
        
        # Remove all whitespace characters to reassemble fragmented words
        cleaned = text.replace(" ", "")
        
        # Clean up excessive newlines while preserving structure
        return cleaned.replace("\n\n\n", "\n\n").strip()
    async def get_global_last_logs(self, limit: int = 10) -> List[Dict[str, Any]]:
        """
        Retrieves the most recent overall conversation logs from the database table across all users.
        Useful for general administrative timeline monitor dashboards.
        """
        async with self.session_factory() as session:
            # Query global rows ordered chronologically from newest to oldest
            stmt = (
                select(Llmlog)
                .order_by(Llmlog.created_at.desc())
                .limit(limit)
            )
            result = await session.execute(stmt)
            rows = result.scalars().all()
            
            # Formulate structured payload dictionary matching the output schema of user_conversation
            return [
                {
                    "conversation_id": f"{r.conversation_id or 'unknown'}",
                    "question": f"{self._clean_spaced_text(r.user_question) or 'unknown'}",
                    "answer": f"{r.llm_response or 'unknown'}",
                    "feature": f"{r.feature or 'unknown'}.{r.handler or 'unknown'}",
                    "time": r.created_at.isoformat()
                }
                for r in rows
            ]
    async def close_all_connections(self) -> None:
        """ close Engine Pipline from Ubuntu"""
        if self.engine:
            await self.engine.dispose()
            logger.info("🔌 close Async ORM already")

async def main():
    logger.info("🚀 PG database class testing")
    pghost = Pgdbservice()
    await pghost.initialize()
    mock_message = Llmmessage(
        request_id="req-test-002",
        user_id="user-line-great123",
        conversation_id="conv-room-466",
        feature="chargepoints",
        handler="chargepoints",
        model_name="google/gemini-2.5-flash-lite",
        provider_name="google",
        user_question="ตู้ชาร์ทที่บ้านเสีย ขอคำแนะนำเปลี่ยนเครื่องชาร์ทติดที่บ้าน45641",
        llm_response="ทดสอบการตอบข้อความจาก llm156412",
        prompt_name="rankstations",
        system_prompt="ทดสอบ systemprompt",
        status="success",
        input_tokens=250,
        output_tokens=250,
        total_tokens=500,
        latency_ms=57,
        llmmetadata={"platform": "line_testing", "status_code": 200
         }
    )
    try:
        # 5. สั่งบันทึกข้อมูลเข้าฐานข้อมูลแบบ Async (Non-blocking) ทั้งคู่
        logger.info("⏳ กำลังทดสอบคำสั่งบันทึก (Insert) ข้อมูลลง PostgreSQL...")
        success_ai = await pghost.add_llm_message(mock_message)
        
        if success_ai:
            logger.info("✅ คำสั่งบันทึกสำเร็จครบถ้วนทั้งก้อนขาเข้าและขาออก")
        else:
            logger.warning("⚠️ มีบางคำสั่งบันทึกไม่สำเร็จ โปรดเช็ก Log บรรทัดบน")
        await asyncio.sleep(2.0) 
    except Exception as e:
        logger.error(f"❌ เกิดข้อผิดพลาดระหวางรันสคริปต์เทส: {e}", exc_info=True)
        
    finally:
        # 7. ปิดระบบเชื่อมต่อและล้างพอร์ตเสร็จสิ้นการทำงาน
        await pghost.close_all_connections()
        logger.info("🔌 ปิดการเชื่อมต่อเรียบร้อย จบกระบวนการทดสอบ")
if __name__ == "__main__":
    asyncio.run(main())
    