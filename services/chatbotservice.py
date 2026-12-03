import sys
from pathlib import Path
import logging
import asyncio
from dataclasses import replace
project_root = Path(__file__).resolve().parent.parent
if str(project_root) not in sys.path:
    sys.path.append(str(project_root))

# --- ส่วนจัดการ Path สำหรับตอนสั่งรันไฟล์นี้ตรงๆ เพื่อทดสอบ ---
# .parent คือโฟลเดอร์ service / .parent.parent คือโฟลเดอร์หลัก my_project
# project_root = Path(__file__).resolve().parent.parent
# if str(project_root) not in sys.path:
#     sys.path.append(str(project_root))
from models.responsemodel import ResponseFormatter
from models.models import UserInput, StandardResponse
from services.routerservices import InputRouter
from services.featureservices import FeatureRegistryService
from services.memoriesservice import ChatMemory

# -----------------------------------------------------------------------------
# Main Orchestration Service
# -----------------------------------------------------------------------------
import logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("logcrec")
class ChatbotRouterService:
    """
    Main chatbot orchestration service.

    Responsibilities:
    1. Validate the incoming user request.
    2. Load short-term memory using user_id.
    3. Combine memory with the current question.
    4. Route the enriched request.
    5. Execute the selected feature.
    6. Return the final response.

    Short-memory preparation belongs here because it is part of request
    orchestration, not a separate business service.
    """


    def __init__(
        self,
        *,
        router: InputRouter,
        feature_registry: FeatureRegistryService,
        response_formatter: ResponseFormatter = ResponseFormatter,
        memory_provider: ChatMemory | None = ChatMemory,
        memory_limit: int = 5,

    ) -> None:
        self._router = router
        self._feature_registry = feature_registry
        self._response_formatter = response_formatter()
        self._chatmemory = memory_provider()
        self._memory_limit = memory_limit


    async def process(
        self,
        *,
        request_id: str,
        user_input: UserInput,
    ) -> StandardResponse:
        """Process a user request through the complete routing pipeline."""

        try:
            self._validate_input(user_input)



            # LOGGER.info(
            #     "Request %s routed to feature=%s confidence=%.2f",
            #     request_id,
            #     route_decision.feature_name,
            #     route_decision.confidence,
            # )
            enriched_input = await self._enrich_user_input(
                user_input,
            )
            print(enriched_input)
            route_decision = await self._router.route(enriched_input)
            print(route_decision.feature_name)

            feature_handler = self._feature_registry.get(
                route_decision.feature_name
            )

            feature_result = asyncio.create_task(feature_handler.execute(
                user_input=enriched_input,
                route_decision=route_decision,
            ))
            # print(feature_result)
            results = await feature_result
            # if feature_result.feature_name == "fallback":
            #     return self._response_formatter.format_fallback(
            #         request_id=request_id,
            #         result=feature_result,
            #     )
            # print(f"feature: {results.feature_name}  llmanswer: {results.answer}")
            return self._response_formatter.format_success(
                request_id=request_id,
                result=results,
            )

        except ValueError as exc:
            LOGGER.warning(
                "Validation error for request %s: %s",
                request_id,
                exc,
            )

            return self._response_formatter.format_error(
                request_id=request_id,
                error_code="INVALID_INPUT",
                error_message=str(exc),
            )

        except KeyError as exc:
            LOGGER.error(
                "Configuration error for request %s: %s",
                request_id,
                exc,
            )

            return self._response_formatter.format_error(
                request_id=request_id,
                error_code="FEATURE_NOT_CONFIGURED",
                error_message="The requested feature is not configured.",
            )

        except Exception:
            # Do not expose provider, database, or internal exception details
            # to the client. Log them internally with a real observability stack.
            logger.error(
                "Unhandled pipeline error for request %s",
                request_id,
            )

            return self._response_formatter.format_error(
                request_id=request_id,
                error_code="INTERNAL_ERROR",
                error_message="An unexpected error occurred.",
            )

    async def _enrich_user_input(
        self,
        user_input: UserInput,
    ) -> UserInput:
        """
        Load recent memory and attach it to UserInput.

        Memory failure is non-fatal. The chatbot continues using the current
        question without historical context.
        """

        if (
            self._chatmemory is None
            or not user_input.user_id
        ):
            print("cannot get chat memory")
            return user_input

        try:
            short_memory = (
                await self._chatmemory.fetch_shortmemory(
                    user_id=user_input.user_id,
                    limit=self._memory_limit,
                )
            )
            print(short_memory)

            return replace(
                user_input,
                short_memory=short_memory,
            )

        except Exception:
            logger.exception(
                "Unable to load short memory for user_id=%s",
                user_input.user_id,
            )

            return user_input


    @staticmethod
    def _validate_input(user_input: UserInput) -> None:
        if not isinstance(user_input.query, str):
            raise ValueError("The query must be a string.")

        if not user_input.query.strip():
            raise ValueError("The query cannot be empty.")

        if len(user_input.query) > 10_000:
            raise ValueError("The query exceeds the maximum allowed length.")



async def main():
    from typing import Dict, Tuple, List, Optional  
    from types import SimpleNamespace    
    import os
    from dotenv import load_dotenv    
    from services.chatbotservice import ChatbotRouterService
    from services.routerservices import KeywordInputRouter as FeatureRouter 
    from services.featureservices import FeatureRegistryService as Featureregistry
    from services.llmservices import LlmRequest
    from services.promptservice import JsonFilePromptSource as FilePrompt, PromptRegistry
    from services.ragservice import RAGStore as Rag
    
    from features.wallchargerfeature import WallchargerFeature as Wallchargerfeature
    from features.faqfeature import FaqFeature as Faqfeature
    from features.cpfeature import ChargepointsFeature as Cpfeature
    from features.rejectfeature import RejectFeature as Rejectfeature
    from features.generalevfeature import GeneralevFeature as Evfeature
    from features.tripplanfeature import TripplanFeature as Tripfeature

    from helpers.sampleseedhelper import generate_conversation_id
    from helpers.gmaphelper import is_maps_url, parse_maps_url
    from models.models import UserInput    
    # Go up to project root
    rootpath = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))      
    load_dotenv()    
    # init parameters
    geminiparams = SimpleNamespace(
        apikey=os.getenv('DEEPSEEK_API_KEY') ,
        url=os.getenv('OPENROUTER_BASE_URL'),
        model=os.getenv('GEMINI25_MODEL')
    )  
    features = [ "generalev", "wallcharger", "cp", "tripplan","faq", "reject"]
    feature_handlers = (
        Evfeature(),
        Wallchargerfeature( ),
        Faqfeature(),
        Cpfeature(),
        Tripfeature(),
        Rejectfeature()
    )    
    feature_registry = Featureregistry(feature_handlers)    
    #initail prompts
    pmt_path = "/prompts/pmtfeatures.json"
    pmtpjson = FilePrompt(str(project_root) + pmt_path)    
    pmttuple = []
    for feature in features:
        # print ( feature)
        # print(pmtpjson.load_prompt(prompt_key=feature, ).system_prompt)
        pmttuple.append(pmtpjson.load_prompt(prompt_key=feature, ))
    pmtfeatures = PromptRegistry(tuple(pmttuple))    
    #initail router
    gemini25 = LlmRequest(apikey= geminiparams.apikey, url= geminiparams.url,  model= geminiparams.model)
    feature_keywords= {"generalev": (1,),"wallcharger": (2,),"cp": (3,),"tripplan": (4,),"faq": (5,),"reject": (6,),}    
    router = FeatureRouter(pmtrouter=pmtpjson.load_prompt(prompt_key="router", ), llm=gemini25, feature_keywords=feature_keywords)
    #initial chatbot
    chatbot = ChatbotRouterService(router=router, feature_registry=feature_registry)

    # answering process testing   
    query = "ควรแจ้งช่างซ่อมหรือเปลี่ยนใหมดีกว่า ขอเหตุผล"
    user_question3 = UserInput(
        query= await parse_maps_url(query) if is_maps_url(query) else query,
        user_id="usertest-123",
        conversation_id= generate_conversation_id(),
        metadata={"platform" : "line" } 
        
        
    )     
    query ="https://maps.app.goo.gl/ut1nxTcpN9TttikS6"
    user_question2 = UserInput(
        query= await parse_maps_url(query) if is_maps_url(query) else query,
        user_id = "U372dad5551629b0733df700a2163be9c"   ,
        conversation_id=generate_conversation_id(),
        metadata={"platform" : "line" }          
        
        
    )  
    user_questions = [user_question3, user_question2]
    for question in user_questions:
        asyncio.create_task(chatbot.process(request_id=question.conversation_id, user_input=question))    
        await asyncio.sleep(0.2)
    print("delay for clearing process")
    await asyncio.sleep(90)
    print("chat bot terminated")
if __name__ == "__main__":
    asyncio.run(main())