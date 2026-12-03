from __future__ import annotations
from abc import ABC, abstractmethod
import sys
from pathlib import Path
from typing import Any, Final, Mapping, Sequence
import os
import asyncio
from os.path import join, dirname
from openai import ( OpenAI, APIConnectionError, APIStatusError, APITimeoutError,AsyncOpenAI,)
from dotenv import load_dotenv
project_root = Path(__file__).resolve().parent.parent
if str(project_root) not in sys.path:
    sys.path.append(str(project_root))

from models.models import AIRequest, AIResponse


# -----------------------------------------------------------------------------
# AI Client Abstractions
# -----------------------------------------------------------------------------

class AIClient(ABC):
    """
    Abstract AI provider interface.

    Implement this class using an external SDK such as:
    - OpenAI
    - Anthropic
    - Azure OpenAI
    - AWS Bedrock
    - Google Gemini
    - Ollama
    """

    @abstractmethod
    def run(self, request: AIRequest) -> AIResponse:
        """Generate a response using the configured AI provider."""
        raise NotImplementedError


class MockAIClient(AIClient):
    """
    Deterministic mock implementation.

    Replace this class with an adapter around the desired AI SDK.
    """

    def __init__(self, model: str = "mock-model") -> None:
        self._model = model

    def run(self, request: AIRequest) -> AIResponse:
        """
        Simulate an AI provider call.

        Example OpenAI integration would be implemented inside this method
        using the provider's SDK and then mapped to AIResponse.
        """


        # if context_summary:
        #     answer = (
        #         f"[Mock AI response]\n"
        #         f"Based on the following retrieved context:\n"
        #         f"{context_summary}\n\n"
        #         f"Answer to the user query: {request.user_query}"
        #     )
        # else:
        #     answer = (
        #         f"[Mock AI response]\n"
        #         f"No relevant knowledge-base context was found.\n\n"
        #         f"Answer to the user query: {request.user_query}"
        #     )

        return AIResponse(
            text=answer,
            model=self._model,
            usage={
                "input_tokens": len(request.user_query.split()),
                "output_tokens": len(answer.split()),
            },
        )

class LlmRequest(AIClient):
    def __init__(self, apikey, url,  model: str = "mock-model", timeout_seconds: float = 60.0,) -> None:
        try:
            self._llm = AsyncOpenAI(
                base_url=url,
                api_key=apikey,
                timeout=timeout_seconds,
            )
        except Exception as e:
            self._llm = None
            raise RuntimeError(f"Getting Error on LLM: {e}")
        self._model = model
        self._location_cache = {}
            
    async def run(self, request: AIRequest, temperature: float = 0.2) -> AIResponse:
        # context_summary = " ".join(
        #     document.content for document in request.retrieved_context
        # )
        messages = self._build_messages(
            request,
        )

        # full_user_content = (
        #     f"Context Information:\n{request.retrieved_context}\n\n"
        #     f"User Question: {request.user_query}"
        # )

        try:
            response = await self._llm.chat.completions.create(
                extra_headers={
                    "HTTP-Referer": "<YOUR_SITE_URL>",
                    "X-Title": "<YOUR_SITE_NAME>",
                },
                model= self._model,
                messages=messages,
                temperature=temperature,
            )
   
            return AIResponse(
                text= response.choices[0].message.content,
                model=self._model,
                usage={
                    "input_tokens": response.usage.prompt_tokens,
                    "output_tokens": response.usage.completion_tokens,
                },
            )
            # return response.choices[0].message.content
        except Exception as e:
            raise RuntimeError(f"เกิดข้อผิดพลาดในการประมวลผลคำตอบจาก LLM: {e}")
            return False
    
    @staticmethod
    def _build_messages(
        request: AIRequest,
    ) -> list[dict[str, str]]:
        """
        Keep system instructions separate from user-provided context.

        Memory and RAG content are user/context data, not system instructions.
        """

        context_sections: list[str] = []

        if request.short_memory.strip():
            context_sections.append(
                "Recent conversation history:\n"
                f"{request.short_memory.strip()}"
            )

        if request.retrieved_context:
            # rag_text = "\n\n".join(
            #     (
            #         f"Source: {document.source}\n"
            #         f"Content: {document.content}"
            #     )
            #     for document in request.retrieved_context
            # )

            context_sections.append(
                "Retrieved knowledge-base context:\n"
                f"{request.retrieved_context.strip()}"
            )

        context_sections.append(
            "Current user question:\n"
            f"{request.user_query.strip()}"
        )

        user_content = "\n\n".join(
            context_sections,
        )

        return [
            {
                "role": "system",
                "content": request.system_prompt,
            },
            {
                "role": "user",
                "content": user_content,
            },
        ]


    


async def main():

    from types import SimpleNamespace
    from models.models import UserInput
    from helpers.sampleseedhelper import generate_conversation_id
    from services.promptservice import JsonFilePromptSource as FilePrompt, ExternalPromptSource
    dotenv_path = os.path.abspath(os.path.join(os.path.dirname( __file__ ), '.env'))
    # dotenv_path = join(dirname(__file__), '.env')
    print(os.getcwd())
    load_dotenv()  

    # print(os.environ.get('DEEPSEEK_API_KEY'))
    # ai = DeepSeek(os.getenv('DEEPSEEK_API_KEY'),os.getenv('OPENROUTER_BASE_URL'))
    llmparams = SimpleNamespace(
        apikey=os.getenv('DEEPSEEK_API_KEY') ,
        url=os.getenv('OPENROUTER_BASE_URL'),
        model=os.getenv('GEMINI25_MODEL')
    )
    print(llmparams)
    pmt_path = "/prompts/pmtfeatures.json"
    prompt_provider = FilePrompt(str(project_root) + pmt_path)     
    ai_client = LlmRequest(apikey= llmparams.apikey, url= llmparams.url,  model= llmparams.model)
    feature_name = "generalev"
    chatmemory = """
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
    user_input = UserInput(
        query= "ควรแจ้งช่างซ่อมหรือเปลี่ยนใหมดีกว่า ขอเหตุผล",
        user_id="usertest-123",
        conversation_id= generate_conversation_id(),
        short_memory = chatmemory,
        metadata={"platform" : "line" }
           
    )
    retrieved_context = {}
    ai_request = AIRequest(
                system_prompt=prompt_provider._compose_prompt(prompt_provider.load_prompt(prompt_key=feature_name,),),
                user_query=user_input.query,
                short_memory=user_input.short_memory,
                retrieved_context=retrieved_context if isinstance(retrieved_context, str) else "\n\n".join(d.content for d in retrieved_context),
                metadata={
                    "feature_name": "llm test featurename",
                    "user_id": user_input.user_id,
                    "conversation_id": user_input.conversation_id,
                    "userdata" : user_input.metadata
                },
            )    
    if ai_client._llm is not False:
        ai_response = await  ai_client.run(ai_request)
    else :
        print("llm not aviable")
        return False
    print(ai_response.text)
    
if __name__ == "__main__":
    asyncio.run(main())
