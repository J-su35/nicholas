from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any, Mapping
import json
import sys
from pathlib import Path
project_root = Path(__file__).resolve().parent.parent
if str(project_root) not in sys.path:
    sys.path.append(str(project_root))

from models.models import PromptDefinition

class ExternalPromptSource(ABC):
    """
    Interface for loading prompts from an external source.

    Implementations can load prompt definitions from:
    - A database
    - A REST service
    - S3 or Azure Blob Storage
    - A YAML or JSON file
    - LangChain Hub
    - A prompt-management platform
    """

    @abstractmethod
    def load_prompt(
        self,
        *,
        prompt_key: str,
        environment: str,
    ) -> PromptDefinition:
        """Load a prompt definition from an external source."""
        raise NotImplementedError
    @staticmethod
    def _compose_prompt(
        definition: PromptDefinition,
    ) -> str:
        """
        Combine the main prompt with externally managed rules.

        Rules are formatted deterministically so the AI provider receives a
        stable system message.
        """

        sections: list[str] = [
            definition.system_prompt.strip(),
        ]

        if definition.rules:
            formatted_rules = "\n".join(
                f"{index}. {rule.strip()}"
                for index, rule in enumerate(
                    definition.rules,
                    start=1,
                )
            )

            sections.append(
                "Additional operational rules:\n"
                f"{formatted_rules}"
            )


        return "\n\n".join(sections)        


class InMemoryPromptSource(ExternalPromptSource):
    """
    Mock external source for development and testing.

    The data structure is intentionally similar to what could be returned
    by a database or REST API.
    """

    def __init__(
        self,
        prompts: Mapping[
            str,
            Mapping[str, Mapping[str, Any]],
        ],
    ) -> None:
        self._prompts = prompts

    def load_prompt(
        self,
        *,
        prompt_key: str,
        environment: str,
    ) -> PromptDefinition:
        try:
            environment_prompts = self._prompts[environment]
            raw_prompt = environment_prompts[prompt_key]
        except KeyError as exc:
            raise KeyError(
                f"Prompt '{prompt_key}' was not found for environment "
                f"'{environment}'."
            ) from exc

        return PromptDefinition(
            prompt_key=prompt_key,
            system_prompt=str(
                raw_prompt["system_prompt"]
            ),
            rules=tuple(
                str(rule)
                for rule in raw_prompt.get("rules", ())
            ),
            version=str(
                raw_prompt.get("version", "1")
            ),
            enabled=bool(
                raw_prompt.get("enabled", True)
            ),
            metadata=raw_prompt.get("metadata", {}),
        )


class JsonFilePromptSource(ExternalPromptSource):
    """
    Loads prompt definitions from a JSON file.

    Example file format:

    {
        "production": {
            "tech_support": {
                "system_prompt": "...",
                "rules": ["...", "..."],
                "version": "3",
                "enabled": true
            }
        }
    }
    """

    def __init__(self, file_path: str | Path) -> None:
        self._file_path = Path(file_path)

    def load_prompt(
        self,
        *,
        prompt_key: str,
        environment: str = "production",
    ) -> PromptDefinition:
        if not self._file_path.exists():
            raise FileNotFoundError(
                f"Prompt file does not exist: {self._file_path}"
            )

        with self._file_path.open(
            mode="r",
            encoding="utf-8",
        ) as file:
            data: Mapping[str, Any] = json.load(file)

        try:
            raw_prompt = data[environment][prompt_key]
        except KeyError as exc:
            raise KeyError(
                f"Prompt '{prompt_key}' was not found for environment "
                f"'{environment}'."
            ) from exc

        return PromptDefinition(
            prompt_key=prompt_key,
            description=str(raw_prompt["description"]),
            display_name=str(raw_prompt["display_name"]),
            system_prompt=str(raw_prompt["system_prompt"]),
            rules=tuple(
                str(rule)
                for rule in raw_prompt.get("rules", ())
            ),
            version=str(
                raw_prompt.get("version", "1")
            ),
            enabled=bool(
                raw_prompt.get("enabled", True)
            ),
            metadata=raw_prompt.get("metadata", {}),
        )


class DatabasePromptSource(ExternalPromptSource):
    """
    Database adapter placeholder.

    Replace the code inside `load_prompt()` with SQLAlchemy, Django ORM,
    asyncpg, psycopg, or another database implementation.
    """

    def __init__(self, database_url: str) -> None:
        self._database_url = database_url

    def load_prompt(
        self,
        *,
        prompt_key: str,
        environment: str,
    ) -> PromptDefinition:
        # Example production query:
        #
        # SELECT prompt_key, system_prompt, rules, version, enabled
        # FROM chatbot_prompts
        # WHERE prompt_key = :prompt_key
        #   AND environment = :environment
        #   AND enabled = TRUE
        # ORDER BY version DESC
        # LIMIT 1;
        #
        # The database connection and query should be implemented here.

        raise NotImplementedError(
            "Implement database prompt loading in DatabasePromptSource."
        )


class HttpPromptSource(ExternalPromptSource):
    """
    REST API adapter placeholder.

    The prompt service should authenticate the request and return a
    PromptDefinition-compatible JSON response.
    """

    def __init__(
        self,
        *,
        base_url: str,
        api_token: str,
        timeout_seconds: float = 5.0,
    ) -> None:
        self._base_url = base_url.rstrip("/")
        self._api_token = api_token
        self._timeout_seconds = timeout_seconds

    def load_prompt(
        self,
        *,
        prompt_key: str,
        environment: str,
    ) -> PromptDefinition:
        # Example implementation using httpx:
        #
        # import httpx
        #
        # response = httpx.get(
        #     f"{self._base_url}/prompts/{prompt_key}",
        #     params={"environment": environment},
        #     headers={
        #         "Authorization": f"Bearer {self._api_token}",
        #     },
        #     timeout=self._timeout_seconds,
        # )
        #
        # response.raise_for_status()
        # raw_prompt = response.json()
        #
        # return PromptDefinition(
        #     prompt_key=prompt_key,
        #     system_prompt=raw_prompt["system_prompt"],
        #     rules=tuple(raw_prompt.get("rules", ())),
        #     version=str(raw_prompt.get("version", "1")),
        #     enabled=bool(raw_prompt.get("enabled", True)),
        #     metadata=raw_prompt.get("metadata", {}),
        # )

        raise NotImplementedError(
            "Implement HTTP prompt loading in HttpPromptSource."
        )
class PromptRegistry:
    """
    Resolves the correct system-prompt provider for a feature.

    The registry allows prompt selection to remain independent from the
    feature handler and keyword router.
    """

    def __init__(
        self,
        prompts: tuple[ExternalPromptSource, ...],
    ) -> None:
        if not prompts:
            raise ValueError("At least one prompt provider is required.")

        self._prompts: dict[str, ExternalPromptSource] = {}

        for prompt in prompts:
            if prompt.prompt_key in self._prompts:
                raise ValueError(
                    f"Duplicate prompt name: {prompt.prompt_key}"
                )

            self._prompts[prompt.prompt_key] = prompt

    def get(self, prompt_name: str) -> ExternalPromptSource:
        """Return a prompt provider by name."""

        try:
            return self._prompts[prompt_name]
        except KeyError as exc:
            raise KeyError(
                f"Prompt provider is not registered: {prompt_name}"
            ) from exc

class SystemPromptProvider(ABC):
    """
    Abstract interface for feature-specific system prompts.

    A prompt provider can later load prompts from:
    - Python classes
    - YAML or JSON configuration
    - A database
    - A prompt-management platform
    - Environment-specific configuration
    """

    @property
    @abstractmethod
    def prompt_name(self) -> str:
        """Return the unique prompt name."""
        raise NotImplementedError

    @abstractmethod
    def get_system_prompt(
        self,
        *,
        user_query: str,
        metadata: Mapping[str, Any] | None = None,
    ) -> str:
        """
        Return the system prompt for the current request.

        The user query should not normally be inserted directly into the
        system prompt. It is passed separately to the AI client as the user
        message.
        """
        raise NotImplementedError


@dataclass(frozen=True)
class StaticSystemPrompt(SystemPromptProvider):
    """
    Reusable implementation for a fixed system prompt.

    This class is useful when prompts are loaded from configuration rather
    than implemented as individual Python subclasses.
    """

    name: str
    content: str

    @property
    def prompt_name(self) -> str:
        return self.name

    def get_system_prompt(
        self,
        *,
        user_query: str,
        metadata: Mapping[str, Any] | None = None,
    ) -> str:
        return self.content.strip()
