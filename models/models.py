from __future__ import annotations

import logging
import re

from abc import ABC, abstractmethod
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Final, Mapping, Sequence
# -----------------------------------------------------------------------------
# Domain Models
# -----------------------------------------------------------------------------

class ResponseStatus(str, Enum):
    """Standardized response status."""

    SUCCESS = "success"
    FALLBACK = "fallback"
    ERROR = "error"


@dataclass(frozen=True)
class UserInput:
    """Input received from the main application."""

    query: str
    user_id: str | None = None
    conversation_id: str | None = None
    metadata: Mapping[str, Any] = field(default_factory=dict)
    short_memory: str = ""


@dataclass(frozen=True)
class RouteDecision:
    """Result of routing or intent classification."""

    feature_name: str
    confidence: float
    keywords: tuple[str, ...] = ()
    reason: str = ""


@dataclass(frozen=True)
class RAGDocument:
    """A document returned by the retrieval layer."""

    document_id: str
    content: str
    source: str
    score: float
    metadata: Mapping[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class AIRequest:
    """Provider-independent AI generation request."""

    system_prompt: str
    user_query: str
    retrieved_context: tuple[RAGDocument, ...] | str = () 
    metadata: Mapping[str, Any] = field(default_factory=dict)
    short_memory: str = ""


@dataclass(frozen=True)
class AIResponse:
    """Provider-independent AI generation response."""

    text: str
    model: str
    usage: Mapping[str, int] = field(default_factory=dict)
    raw_response: Any | None = None
    def to_dict(self) -> dict[str, Any]:

        usage_dict = dict(self.usage) if self.usage else {}
        
        return {
            "text": self.text, # แมปเข้าชื่อฟิลด์ข้อความขาออก
            "model": self.model,        # แมปจาก model -> model_name สำหรับ LLMMessage
            "input_tokens": usage_dict.get("input_tokens", 0),
            "output_tokens": usage_dict.get("output_tokens", 0),
            "total_tokens": usage_dict.get("total_tokens", 0),
        }

@dataclass(frozen=True)
class FeatureResult:
    """Internal result returned by a feature handler."""

    feature_name: str
    answer: str
    model: str
    confidence: float
    citations: tuple[str, ...] = ()
    metadata: Mapping[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class StandardResponse:
    """Public response returned to the main application."""

    request_id: str
    status: ResponseStatus
    feature: str | None
    answer: str
    confidence: float
    citations: tuple[str, ...]
    error_code: str | None
    error_message: str | None
    created_at: str
    metadata: Mapping[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        """Convert the response into a JSON-serializable dictionary."""

        response = asdict(self)
        response["status"] = self.status.value
        return response

@dataclass(frozen=True)
class PromptDefinition:
    """
    Prompt configuration loaded from an external source.

    `system_prompt` contains the main system instruction.

    `rules` contains additional domain-specific rules, for example:
    - Safety policies
    - Tone rules
    - Escalation rules
    - Output-format rules
    - Compliance instructions
    """

    prompt_key: str
    system_prompt: str
    display_name: str = None
    description: str = None
    rules: tuple[str, ...] = ()
    version: str = "1"
    enabled: bool = True
    metadata: Mapping[str, Any] = field(default_factory=dict)