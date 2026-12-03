from __future__ import annotations
import os
import requests
import asyncio
import threading
import json
from dotenv import load_dotenv
from abc import ABC, abstractmethod
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Final, Mapping, Sequence


import sys
from pathlib import Path
project_root = Path(__file__).resolve().parent.parent
if str(project_root) not in sys.path:
    sys.path.append(str(project_root))

from models.logmodel import LLMMessage as Llmmessage
from services.promptservice import ExternalPromptSource as Promptprovider
from services.llmservices import LlmRequest

load_dotenv()
import logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("logcrec")
# -----------------------------------------------------------------------------
# Feature Registry
# -----------------------------------------------------------------------------

class FeatureRegistryService:
    """Stores and resolves feature handlers by unique feature name."""

    def __init__(self, handlers: Sequence[BaseFeatureService]) -> None:
        if not handlers:
            raise ValueError("At least one feature handler is required.")

        self._handlers: dict[str, BaseFeatureService] = {}

        for handler in handlers:
            if handler.feature_name in self._handlers:
                raise ValueError(
                    f"Duplicate feature name: {handler.feature_name}"
                )

            self._handlers[handler.feature_name] = handler

    def get(self, feature_name: str) -> BaseFeatureService:
        """Return a feature handler or raise a descriptive error."""

        try:
            return self._handlers[feature_name]
        except KeyError as exc:
            raise KeyError(
                f"No feature handler registered for '{feature_name}'."
            ) from exc

    def names(self) -> tuple[str, ...]:
        """Return all registered feature names."""

        return tuple(self._handlers.keys())


# -----------------------------------------------------------------------------
# Feature Handler Abstractions
# -----------------------------------------------------------------------------

class BaseFeatureService(ABC):
    """
    Abstract base class for all feature-specific handlers.

    Each feature owns:
    - Its system prompt
    - Its RAG collection
    - Its retrieval behavior
    - Its domain-specific execution logic
    """

    def __init__(
        self,
        *,
        rag_store: RAGStore | None = None,
        ai_client: LlmRequest,
        prompt_provider: SystemPromptProvider,
        top_k: int = 5,
    ) -> None:
        self._rag_store = rag_store
        self._ai_client = ai_client
        self._pmt = prompt_provider
        self._top_k = top_k
        _url = os.getenv("LOGS_HOST", "http://localhost:8008/addllmlogs")
        self._log_server_url = _url if _url.endswith("addllmlogs") else f"{_url.rstrip('/')}/addllmlogs"
        self.pmt_info = {"prompt_name" : "", "system_prompt" : ""}

    @property
    @abstractmethod
    def feature_name(self) -> str:
        raise NotImplementedError

    @abstractmethod
    def retrieve_context(
        self,
        user_input: UserInput,
    ) -> tuple[RAGDocument, ...]:
        raise NotImplementedError

    @property
    @abstractmethod
    def execute(self) -> FeatureResult:
        raise NotImplementedError

    def add_log(self, log_message: LLMMessage) -> None:
        """ get llmmessage to preapir async post  to fastapi"""
        try:
            # print(f"xxx post llm message {log_message}")
            
            # loop = asyncio.get_running_loop()
            # loop.create_task(self._send_log_async(log_message))
            threadpost = threading.Thread(target=self._send_log_async, args=(log_message,))
            threadpost.start()
        except RuntimeError:

            asyncio.run(self._send_log_async(log_message))
        return True

    def _send_log_async(self, log_message: LLMMessage) -> None:
        """HTTP POST SON Payload to FastAPI llm logs"""
        try:
            # convert Dataclass to Python Dictionary
            # print(self._log_server_url)
            payload = asdict(log_message)
            
            # modify datetime for json
            payload["created_at"] = payload["created_at"].isoformat()
            
            # Posting process API 
            headers = {'Content-Type': 'application/json'}

            response = requests.request("POST", self._log_server_url,  headers=headers, data=json.dumps(payload))
                # response = await client.post(self._log_server_url, json=log_dict)
            if response.status_code == 200:
                logger.info(f"📤 [_add_log] completed (Req: {log_message.request_id})")
            else:
                logger.warning(f"⚠️ [_add_log] error : {response.status_code}")
        except Exception as e:
            import traceback
            logger.error(f"Featrue add log error: {e}")
            traceback.print_exc()           
    def handle(
        self,
        *,
        user_input: UserInput,
        route_decision: RouteDecision,
    ) -> FeatureResult:
        """Retrieve context, resolve the prompt, and call the AI client."""

        if not user_input.query.strip():
            raise ValueError("The user query cannot be empty.")

        retrieved_context = self.retrieve_context(user_input)

        system_prompt = self._pmt.get_system_prompt(
            user_query=user_input.query,
            metadata={
                "feature_name": self.feature_name,
                "user_id": user_input.user_id,
                "conversation_id": user_input.conversation_id,
            },
        )

        ai_request = AIRequest(
            system_prompt=system_prompt,
            user_query=user_input.query,
            retrieved_context=retrieved_context,
            metadata={
                "feature_name": self.feature_name,
                "prompt_name": self._pmt.prompt_name,
            },
        )

        ai_response = self._ai_client.generate(ai_request)

        citations = tuple(
            sorted(
                {
                    document.source
                    for document in retrieved_context
                }
            )
        )

        return FeatureResult(
            feature_name=self.feature_name,
            answer=ai_response.text,
            model=ai_response.model,
            confidence=route_decision.confidence,
            citations=citations,
            metadata={
                "prompt_name": self._pmt.prompt_name,
                "matched_keywords": route_decision.matched_keywords,
                "routing_reason": route_decision.reason,
                "retrieved_document_count": len(retrieved_context),
                "usage": dict(ai_response.usage),
            },
        )


    @staticmethod
    def _validate_input(user_input: UserInput) -> None:
        if not user_input.query.strip():
            raise ValueError("The user query cannot be empty.")

