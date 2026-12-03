

from abc import ABC, abstractmethod
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Final, Mapping, Sequence
import re
import sys
import asyncio
from pathlib import Path
project_root = Path(__file__).resolve().parent.parent
if str(project_root) not in sys.path:
    sys.path.append(str(project_root))


from services.promptservice import ExternalPromptSource as Promptprovider
from models.models import UserInput, RouteDecision, AIRequest, AIResponse
# -----------------------------------------------------------------------------
# Router Abstractions
# -----------------------------------------------------------------------------

class InputRouter(ABC):
    """Abstract interface for intent classification and routing."""

    @abstractmethod
    def route(self, user_input: UserInput) -> RouteDecision:
        """Determine which feature should process the input."""
        raise NotImplementedError


class KeywordInputRouter(InputRouter):
    """
    Keyword-based router.

    This can later be replaced by:
    - An embedding classifier
    - An LLM intent classifier
    - A machine-learning model
    - A rules engine
    """

    def __init__(
        self,
        feature_keywords: Mapping[str, Sequence[str]],
        llm: Any,
        *,
        fallback_feature: str =None,
        pmtrouter: Promptprovider,
        minimum_confidence: float = 0.20,
    ) -> None:
        if not feature_keywords:
            raise ValueError("At least one feature must be configured.")

        # self._feature_keywords = {
        #     feature: frozenset(keyword.lower() for keyword in keywords)
        #     for feature, keywords in feature_keywords.items()
        # }
        self._feature_keywords =  feature_keywords
        self._llm = llm
        self._fallback_feature = fallback_feature
        self._minimum_confidence = minimum_confidence
        self.pmtrouter = pmtrouter

    async def route(self, user_input: UserInput) -> RouteDecision:
        contextual_query = self._build_contextual_query(
            user_input,
        )
        retrieved_context = {}
        

        airequest = AIRequest( 
            system_prompt=self.pmtrouter.system_prompt,
            user_query=user_input.query.lower(),
            short_memory=user_input.short_memory,
            retrieved_context=retrieved_context if isinstance(retrieved_context, str) else "\n\n".join(d.content for d in retrieved_context),)
        response = await self._llm.run(request=airequest)
        print(response)
        responsetxt = self.convert_text_to_dict(response.text)
        print(responsetxt)
        feature = next((k for k, v in self._feature_keywords.items() if responsetxt['feature'] in v), None)
        # print(feature)
        # normalized_query = user_input.query.lower()
        # query_tokens = set(self._tokenize(normalized_query))

        # best_feature: str | None = None
        # best_score = 0.0
        # best_matches: tuple[str, ...] = ()

        # for feature_name, keywords in self._feature_keywords.items():
        #     matched_keywords = tuple(
        #         sorted(keyword for keyword in keywords if keyword in query_tokens)
        #     )

        #     if not matched_keywords:
        #         continue

        #     score = min(
        #         len(matched_keywords) / max(len(keywords), 1),
        #         1.0,
        #     )

        #     if score > best_score:
        #         best_feature = feature_name
        #         best_score = score
        #         best_matches = matched_keywords

        # if (
        #     best_feature is None
        #     or best_score < self._minimum_confidence
        # ):
        #     return RouteDecision(
        #         feature_name=self._fallback_feature,
        #         confidence=0.0,
        #         reason="No feature met the minimum routing confidence.",
        #     )
        best_feature = "feature"
        best_score = 0.89
        best_matches = ("keyword1", "keyword2",)


        return RouteDecision(
            feature_name=feature,
            confidence=best_score,
            keywords=best_matches,
            reason="Feature selected using keyword overlap.",
        )

    @staticmethod
    def _build_contextual_query(
        user_input: UserInput,
    ) -> str:
        if not user_input.short_memory.strip():
            return user_input.query

        return (
            "Recent conversation history:\n"
            f"{user_input.short_memory}\n\n"
            "Current user question:\n"
            f"{user_input.query}"
        )

    @staticmethod
    def _tokenize(value: str) -> list[str]:
        return re.findall(r"\b[a-zA-Z0-9]+\b", value)
    @staticmethod
    def convert_text_to_dict(text: str) -> dict | None:
        """convert llm response 
        llm router response "ตัวเลือก:" และข้อความหลังคำว่า "คำค้นหา:"  
        to dict {'feature : , keyword }"""
        feature_match = re.search(r"ตัวเลือก:\s*(\d+)", text)
        keyword_match = re.search(r"คำค้นหา:\s*(.*)", text)

        if feature_match and keyword_match:
            return {
                "feature": int(feature_match.group(1)), 
                "keyword": keyword_match.group(1).strip(),  
            }

        return None  # คืนค่า None หากข้อความไม่ตรงตามรูปแบบ

async def main():
    import os
    from types import SimpleNamespace
    from dotenv import load_dotenv
    from helpers.sampleseedhelper import generate_conversation_id
    from helpers.gmaphelper import is_maps_url, parse_maps_url
    from services.promptservice import JsonFilePromptSource as FilePrompt, ExternalPromptSource
    from services.llmservices import LlmRequest
    rootpath = os.path.dirname(os.path.dirname(os.path.abspath(__file__))) 
    load_dotenv()
    pmt_path = "/prompts/pmtfeatures.json"
    pmtpjson = FilePrompt(str(project_root) + pmt_path)     
    geminiparams = SimpleNamespace(
        apikey=os.getenv('DEEPSEEK_API_KEY') ,
        url=os.getenv('OPENROUTER_BASE_URL'),
        model=os.getenv('GEMINI25_MODEL')
    ) 
    gemini35params = SimpleNamespace(
        apikey=os.getenv('DEEPSEEK_API_KEY') ,
        url=os.getenv('OPENROUTER_BASE_URL'),
        model=os.getenv('GEMINI35_MODEL')
    )     
    
    feature_keywords= {"generalev": (1,),"wallcharger": (2,),"cp": (3,),"tripplan": (4,),"faq": (5,),"reject": (6,), "feedback": (7,),}    
    gemini25 = LlmRequest(apikey= geminiparams.apikey, url= geminiparams.url,  model= gemini35params.model)
    router = KeywordInputRouter(pmtrouter=pmtpjson.load_prompt(prompt_key="router", ), llm=gemini25, feature_keywords=feature_keywords)    
    chatmemory1 = """
=== Recent Conversation History ===
Q: ตู้ชาร์ทที่บ้านเสียขอคำแนะนำเปลี่ยนเครื่องชาร์ทติดที่บ้าน
A: สวัสดีครับ ขอแสดงความเสียใจด้วยที่ตู้ชาร์จเสียครับ แต่ไม่ต้องกังวลไปครับ การเปลี่ยนเครื่องชาร์จใหม่เป็นโอกาสดีที่จะได้อัปเกรดให้ดีขึ้นและปลอดภัยกว่าเดิม ขอแนะนำขั้นตอนและสิ่งที่ต้องพิจารณาเป็นลำดับดังนี้ครับ

### ขั้นตอนที่ 1: ตรวจสอบให้แน่ใจก่อนว่า "เสียจริง" (Troubleshooting เบื้องต้น)
... (memory truncated)

Q: เชคแล้วตู้เสียจริงที่บ้านไฟ2สายรถMG
A: หากตรวจสอบแล้วพบว่าตู้ชาร์จมีปัญหาโปรดติดต่อ1129PEAContactCenterเพื่อดำเนินการแก้ไขต่อไปครับ

Q: เชคแล้วเครื่องชาร์ทที่บ้านเสียจริงที่บ้านไฟ2สายรถMG
A: สวัสดีครับ ปัญหาที่เจอคือเครื่องชาร์จที่บ้านเสีย และบ้านใช้ไฟ 2 สาย (คือไฟบ้านมาตรฐาน 220V เฟสเดียว หรือ 1 Phase 2 Wires) รถเป็น MG ครับ

ผมขอสรุปให้เข้าใจง่าย ๆ และแนะนำวิธีเลือกเครื่องชาร์จใหม่ให้เหมาะสมกับบ้านและรถของคุณครับ

---

## 1. ไฟ 2 สาย หมายความว่าอะไร? ชาร์จได้กี่ kW?
... (memory truncated)
====================================
    """    

    chatmemory2 = """
=== Recent Conversation History ===
Q: หาที่ชาร์ทอำเภอบ้านไร่
A: สวัสดีค่ะกำลังมองหาสถานีชาร์จรถEVในอำเภอบ้านไร่ใช่ไหมคะ🚗

ตอนนี้มีสถานีชาร์จที่น่าสนใจในบริเวณใกล้เคียงมาแนะนำค่ะ

1.PEAVOLTAสถานีชาร์จบ้านไร่
ที่ตั้ง:ปั๊มน้ำมันPTบ้านไร่
ประเภท:ชาร์จเร็ว
📍ดูแผนที่:https://maps.google.com/?q=15.256789,99.789012

2.EleXbyEGATสถานีชาร์จบ้านไร่
ที่ตั้ง:ใกล้ที่ว่าการอำเภอบ้านไร่
ประเภท:ชาร์จเร็ว
... (memory truncated)

Q: elexaอัตราการขาร์ทกี่บาท
A: ขออภัยค่ะไม่พบข้อมูลเกี่ยวกับ"elexa"ในระบบPEAVOLTAค่ะ

Q: อยากทราบค่าขาร์ทระบบelexaอัตราการขาร์ทกี่บาท
A: ขออภัยค่ะไม่พบข้อมูลเกี่ยวกับ"ระบบelexa"ในฐานข้อมูลที่ใช้ตอบคำถามนี้ค่ะ

Q: รถตู้MGอัตราชาร์ทเท่าไรกี่kw
A: ขออภัยค่ะไม่ทราบว่าคุณลูกค้าหมายถึงรถตู้MGรุ่นใดคะรบกวนแจ้งข้อมูลเพิ่มเติมเพื่อที่ดิฉันจะได้ให้คำแนะนำที่ถูกต้องได้ค่ะ

Q: รถตู้ไฟฟ้าMGอัตราชาร์ทเท่าไรกี่kw
A: สวัสดีค่ะสำหรับรถตู้ไฟฟ้าMGนั้นอัตราเร่งจะขึ้นอยู่กับรุ่นและขนาดของมอเตอร์ไฟฟ้าค่ะโดยทั่วไปแล้วรถตู้ไฟฟ้าจะมีกำลังมอเตอร์ที่หลากหลายค่ะ

หากต้องการข้อมูลที่เจาะจงมากขึ้นรบกวนแจ้งรุ่นรถตู้ไฟฟ้าMGที่สนใจได้เลยนะคะจะได้ให้ข้อมูลที่ถูกต้องและตรงกับความต้องการของคุณลูกค้าได้มากที่สุดค่ะ
====================================    
    """ 
    query1 =   "ควรแจ้งช่างซ่อมหรือเปลี่ยนใหมดีกว่า ขอเหตุผล"      
    user_question1 = UserInput(
        query= await parse_maps_url(query1) if is_maps_url(query1) else query1,
        user_id="usertest-123",
        conversation_id=generate_conversation_id(),
        short_memory = chatmemory1,
        metadata={"platform" : "line" }        
        
        
    ) 
    userinput = "12.81274, 99.94252"
    userinput = "https://maps.app.goo.gl/mbMD4B1eLaUx9YXH7?g_st=al"
    userinput ="https://maps.app.goo.gl/ut1nxTcpN9TttikS6"
    user_question2 = UserInput(
        query= await parse_maps_url(userinput) if is_maps_url(userinput) else userinput,
        user_id="user-123",
        conversation_id=generate_conversation_id(),
        short_memory = chatmemory2,
        metadata={"platform" : "line" }          
        
        
    )  
    user_question3 = UserInput(
        query= "อยากทราบราคาบริการ PEA VOLTA   ",
        user_id="user-123",
        conversation_id=generate_conversation_id(),
        short_memory = chatmemory1,
        metadata={"platform" : "line" }      
        
        
    )        
    user_question4 = UserInput(
        query= "ระบบนำทางที่บอทส่งให้ไม่ตรงแต่แค่ใก้ลเคียง ทำให้หาจุดหมายไม่เจอ",
        user_id="user-444",
        conversation_id=generate_conversation_id(),
        short_memory = chatmemory1,
        metadata={"platform" : "line" }  
        
        
        
    )  
    featurename =  await router.route(user_question2)
    await asyncio.sleep(1)
    print(featurename.feature_name)
    
    # print(pmtpjson._compose_prompt(pmtpjson.load_prompt(prompt_key="faq",)))



if __name__ == "__main__":
    asyncio.run(main())