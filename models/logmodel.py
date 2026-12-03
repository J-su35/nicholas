from __future__ import annotations

import logging
import re

from abc import ABC, abstractmethod
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Final, Mapping, Sequence
from sqlalchemy import String, Text, Integer, DateTime, JSON
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

@dataclass(frozen=True)
class LLMMessage:
    """
    Represents one complete LLM processing event.

    Sensitive information should be redacted before creating this object.
    """
    #basic parameters
    request_id: str
    model_name: str
    provider_name: str    
    status: str              #{"started", "success","error","timeout"}    
    system_prompt: str | None
    user_question: str | None
    llm_response: str | None    
    user_id: str | None = None
    conversation_id: str | None = None

    #feature operate
    feature: str | None = None
    handler: str | None = None

    #llm operate

    prompt_name: str | None = None


    error_message: str | None = None

    #llm performance
    input_tokens: int | None = None
    output_tokens: int | None = None
    total_tokens: int | None = None
    latency_ms: int | None = None

    llmmetadata: Mapping[str, Any] = field(default_factory=dict)

    created_at: datetime = field(
        default_factory=lambda: datetime.now(timezone.utc),
    )

    def __post_init__(self) -> None:
        if not self.request_id.strip():
            raise ValueError("request_id cannot be empty.")

        if not self.model_name.strip():
            raise ValueError("model_name cannot be empty.")

        if not self.provider_name.strip():
            raise ValueError("provider_name cannot be empty.")

        valid_statuses = {
            "started",
            "success",
            "error",
            "timeout",
        }

        if self.status not in valid_statuses:
            raise ValueError(
                f"Invalid LLM message status: {self.status}"
            )

        if self.input_tokens is not None and self.input_tokens < 0:
            raise ValueError("input_tokens cannot be negative.")

        if self.output_tokens is not None and self.output_tokens < 0:
            raise ValueError("output_tokens cannot be negative.")

        if self.total_tokens is not None and self.total_tokens < 0:
            raise ValueError("total_tokens cannot be negative.")

        if self.latency_ms is not None and self.latency_ms < 0:
            raise ValueError("latency_ms cannot be negative.")

    def to_db(self) -> dict[str, Any]:
        """
        Convert the data model into PostgreSQL-compatible values.

        Metadata is serialized to JSON because asyncpg does not automatically
        encode arbitrary Python mappings for JSONB columns.
        """

        return {
            "request_id": self.request_id,
            "user_id": self.user_id,
            "conversation_id": self.conversation_id,
            "feature": self.feature,
            "handler": self.handler,
            "model_name": self.model_name,
            "provider_name": self.provider_name,
            "prompt_name": self.prompt_name,
            "system_prompt": self.system_prompt,
            "user_question": self.user_question,
            "llm_response": self.llm_response,
            "status": self.status,
            "error_message": self.error_message,
            "input_tokens": self.input_tokens,
            "output_tokens": self.output_tokens,
            "total_tokens": self.total_tokens,
            "latency_ms": self.latency_ms,
            
            
            "llmmetadata": self.llmmetadata,
            "created_at": self.created_at,
        }
    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "LLMMessage":
        """แปลงจาก Dictionary to LLMMessage Object """
        
        created_at_val = data.get("created_at")
        if isinstance(created_at_val, str):
            created_at_val = datetime.fromisoformat(created_at_val)
        elif created_at_val is None:
            created_at_val = datetime.now(timezone.utc)

        return cls(
            request_id=data["request_id"],
            user_id=data["user_id"],
            conversation_id=data["conversation_id"],
            feature=data.get("feature"),
            handler=data.get("handler"),
            model_name=data.get("model_name", "google/gemini-2.5-flash-lite"),
            provider_name=data.get("provider_name", "google"),
            prompt_name=data.get("prompt_name"),
            system_prompt=data.get("system_prompt"),
            user_question=data["user_question"],
            llm_response=data["llm_response"],
            status=data.get("status", "success"),
            error_message=data.get("error_message"),
            input_tokens=data.get("input_tokens"),
            output_tokens=data.get("output_tokens"),
            total_tokens=data.get("total_tokens"),
            latency_ms=data.get("latency_ms"),
            llmmetadata=data.get("llmmetadata", {}),
            created_at=created_at_val
        )        

class Base(DeclarativeBase):
    """ pg table base model"""
    pass

class LLMConversationLog(Base):
    __tablename__ = "llm_conversation_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    request_id: Mapped[str] = mapped_column(String(50), nullable=False)
    user_id: Mapped[str] = mapped_column(String(50), nullable=False, index=True) # ทำ Index อัตโนมัติ
    conversation_id: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    
    
    feature: Mapped[str | None] = mapped_column(String(100))
    handler: Mapped[str | None] = mapped_column(String(100))
    
    model_name: Mapped[str] = mapped_column(String(100), default="google/gemini-2.5-flash-lite")
    provider_name: Mapped[str] = mapped_column(String(100), default="google")
    prompt_name: Mapped[str | None] = mapped_column(String(100))
    system_prompt: Mapped[str | None] = mapped_column(Text, nullable=False)
    user_question: Mapped[str] = mapped_column(Text, nullable=False)
    llm_response: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(20), default="success")
    error_message: Mapped[str | None] = mapped_column(Text)
    
    input_tokens: Mapped[int | None] = mapped_column(Integer)
    output_tokens: Mapped[int | None] = mapped_column(Integer)
    total_tokens: Mapped[int | None] = mapped_column(Integer)
    latency_ms: Mapped[int | None] = mapped_column(Integer)
    llmmetadata: Mapped[dict | None] = mapped_column("llmmetadata", JSON) 
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), 
        default=lambda: datetime.now(timezone.utc),
        nullable=False
    )