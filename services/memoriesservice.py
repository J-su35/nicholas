from __future__ import annotations

from abc import ABC, abstractmethod
import httpx
import logging
from typing import List, Dict, Any, Mapping
import asyncio
import os
from dotenv import load_dotenv

# Go up to project root
rootpath = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  
load_dotenv()
logger = logging.getLogger(__name__)

# -----------------------------------------------------------------------------
# ChatMemory  load last 5 memories to current question
# -----------------------------------------------------------------------------
class ShortMemoryProvider(ABC):
    """
    Abstract interface for short-term conversation memory.

    The router service depends on this interface rather than directly
    depending on ChatMemory or httpx.
    """

    @abstractmethod
    async def fetch_shortmemory(
        self,
        *,
        user_id: str,
        limit: int = 5,
    ) -> str:
        """Return recent conversation history."""
        raise NotImplementedError


class ChatMemory:
    """
    HTTP-based short-term memory provider.

    This class retrieves recent conversation messages from the external
    logging service.
    """

    def __init__(self, base_url: str | None = None,
        timeout_seconds: float = 5.0,
        default_limit: int = 5,
    ) -> None:
        resolved_base_url = (
            base_url
            or os.getenv("LOGS_HOST")
            or ""
        ).rstrip("/")
        if not resolved_base_url:
            raise ValueError(
                "LOGS_HOST or base_url must be configured."
            )

        if timeout_seconds <= 0:
            raise ValueError(
                "timeout_seconds must be greater than zero."
            )

        if default_limit <= 0:
            raise ValueError(
                "default_limit must be greater than zero."
            )

        self._endpoint = (
            f"{resolved_base_url}/api/v2/logs"
        )
        self._timeout_seconds = timeout_seconds
        self._default_limit = default_limit

        self.endpoint = f"{base_url}api/v2/logs"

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

    async def _request(
        self,
        *,
        method: str,
        url: str,
        params: dict[str, Any] | None = None,
        json_data: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """
        Execute an asynchronous HTTP request.

        A new AsyncClient is created per call here for simplicity. For a
        high-throughput application, inject and reuse one AsyncClient.
        """

        try:
            async with httpx.AsyncClient(
                timeout=self._timeout_seconds,
            ) as client:
                response = await client.request(
                    method=method.upper(),
                    url=url,
                    params=params,
                    json=json_data,
                )

                response.raise_for_status()

                payload = response.json()

                if not isinstance(payload, dict):
                    logger.error(
                        "Memory service returned a non-object payload."
                    )
                    return {}

                return payload

        except httpx.HTTPStatusError as exc:
            logger.error(
                "Memory service returned HTTP %s: %s",
                exc.response.status_code,
                exc,
            )
            return {}

        except httpx.HTTPError as exc:
            logger.error(
                "Memory service network error: %s",
                exc,
            )
            return {}

        except ValueError as exc:
            logger.error(
                "Memory service returned invalid JSON: %s",
                exc,
            )
            return {}

        except Exception:
            logger.exception(
                "Unexpected short-memory failure."
            )
            return {}


    async def fetch_shortmemory(
        self,
        *,
        user_id: str,
        limit: int | None = None,
    ) -> str:
        """
        Retrieve recent memory and format it for an LLM request.

        The external service is assumed to return records in newest-first
        order. The records are reversed before being sent to the LLM so the
        context is chronological.
        """

        if not user_id.strip():
            logger.warning(
                "Short-memory lookup skipped because user_id is empty."
            )
            return ""

        requested_limit = (
            limit
            if limit is not None
            else self._default_limit
        )

        if requested_limit <= 0:
            return ""

        response_data = await self._request(
            method="GET",
            url=self._endpoint,
            params={
                "user_id": user_id,
            },
        )

        if response_data.get("status") != "success":
            logger.warning(
                "Short-memory service did not return success for user=%s",
                user_id,
            )
            return ""

        raw_logs = response_data.get("data", [])

        if not isinstance(raw_logs, list):
            logger.warning(
                "Short-memory data is not a list."
            )
            return ""

        # Assumes newest-first response from the log service.
        selected_logs = list(raw_logs[:requested_limit])
        selected_logs.reverse()

        history: list[str] = []

        for log in selected_logs:
            if not isinstance(log, dict):
                continue

            question = self._clean_spaced_text(
                str(log.get("question", ""))
            )

            answer_value = str(
                log.get("answer", "")
            )

            if "###" in answer_value:
                answer = answer_value.strip()
            else:
                answer = self._clean_spaced_text(
                    answer_value
                )

            if not question and not answer:
                continue

            history.append(
                self._format_turn(
                    question=question,
                    answer=answer,
                )
            )

        if not history:
            return ""

        conversation_history = "\n\n".join(
            smart_truncate_memory(turn)
            for turn in history
        )

        logger.info(
            "Loaded %d short-memory turns for user=%s",
            len(history),
            user_id,
        )

        return (
            "=== Recent Conversation History ===\n"
            f"{conversation_history}\n"
            "===================================="
        )

    @staticmethod
    def _format_turn(
        *,
        question: str,
        answer: str,
    ) -> str:
        parts: list[str] = []

        if question:
            parts.append(f"Q: {question}")

        if answer:
            parts.append(f"A: {answer}")

        return "\n".join(parts)

    @staticmethod
    def _clean_spaced_text(
        text: str,
    ) -> str:
        """
        Removes malformed character spacing.

        Example:
            'เ ต ิ ม เ ง ิ น' -> 'เติมเงิน'

        Use carefully because removing every space may be inappropriate for
        some languages or formatted content.
        """

        if not text:
            return ""

        return (
            text
            .replace(" ", "")
            .replace("\n\n\n", "\n\n")
            .strip()
        )

def smart_truncate_memory(
    text: str,
    max_chars: int = 400,
) -> str:
    """Truncate one conversation turn at a safe boundary."""

    if len(text) <= max_chars:
        return text

    truncated = text[:max_chars]
    last_newline = truncated.rfind("\n")

    if last_newline > max_chars * 0.6:
        return (
            truncated[:last_newline].strip()
            + "\n... (memory truncated)"
        )

    return truncated.strip() + "... (memory truncated)"

async def main():
    memories = ChatMemory()
    # userid = "U372dad5551629b0733df700a2163be9c"
    userid ="usertest-123"
    # userid = "U69dd8977e81727b47d383ec63a924227"
    chat_history = await memories.fetch_shortmemory(user_id=userid)
    await asyncio.sleep(1)
    print(chat_history)
    # print(pmtpjson.load_prompt(prompt_key="faq",).system_prompt)
    # print(pmtpjson._compose_prompt(pmtpjson.load_prompt(prompt_key="faq",)))



if __name__ == "__main__":
    asyncio.run(main())