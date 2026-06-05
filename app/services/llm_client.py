from __future__ import annotations

from typing import Any, Dict, List, Optional

import httpx

from app.core.config import settings


class LLMClient:
    def __init__(
        self,
        provider: Optional[str] = None,
        model: Optional[str] = None,
        api_key: Optional[str] = None,
    ):
        self.provider = (provider or settings.LLM_PROVIDER or "mock").lower()
        self.model = model or settings.LLM_MODEL or "mock-farm-assistant"
        self.api_key = (
            api_key
            or settings.LLM_API_KEY
            or settings.OPENAI_API_KEY
            or settings.ANTHROPIC_API_KEY
        )

    async def generate_response(
        self,
        messages: List[Dict[str, str]],
        context: Dict[str, Any],
    ) -> Dict[str, Any]:
        if not self.api_key or self.provider == "mock":
            return self._mock_response(messages, context)

        try:
            if self.provider == "openai":
                return await self._generate_openai_response(messages)
            if self.provider == "anthropic":
                return await self._generate_anthropic_response(messages)
        except Exception as exc:
            return self._mock_response(messages, context, fallback_reason=str(exc))

        return self._mock_response(messages, context, fallback_reason="Unsupported provider")

    async def _generate_openai_response(self, messages: List[Dict[str, str]]) -> Dict[str, Any]:
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(
                "https://api.openai.com/v1/chat/completions",
                headers={
                    "Authorization": f"Bearer {self.api_key}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": self.model,
                    "messages": messages,
                    "temperature": 0.2,
                },
            )
            response.raise_for_status()
            payload = response.json()
            return {
                "text": payload["choices"][0]["message"]["content"].strip(),
                "provider": "openai",
                "model": self.model,
                "mocked": False,
            }

    async def _generate_anthropic_response(self, messages: List[Dict[str, str]]) -> Dict[str, Any]:
        system_message = ""
        anthropic_messages = []
        for message in messages:
            if message["role"] == "system":
                system_message = message["content"]
                continue
            anthropic_messages.append(
                {
                    "role": "assistant" if message["role"] == "assistant" else "user",
                    "content": message["content"],
                }
            )

        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(
                "https://api.anthropic.com/v1/messages",
                headers={
                    "x-api-key": self.api_key,
                    "anthropic-version": "2023-06-01",
                    "Content-Type": "application/json",
                },
                json={
                    "model": self.model,
                    "system": system_message,
                    "messages": anthropic_messages,
                    "max_tokens": 400,
                    "temperature": 0.2,
                },
            )
            response.raise_for_status()
            payload = response.json()
            content = payload["content"][0]["text"].strip() if payload.get("content") else ""
            return {
                "text": content,
                "provider": "anthropic",
                "model": self.model,
                "mocked": False,
            }

    def _mock_response(
        self,
        messages: List[Dict[str, str]],
        context: Dict[str, Any],
        fallback_reason: Optional[str] = None,
    ) -> Dict[str, Any]:
        user_message = next(
            (message["content"] for message in reversed(messages) if message["role"] == "user"),
            "",
        )
        available_fields = context.get("available_fields", [])
        farms = context.get("farms", [])
        plots_count = sum(len(farm.get("plots", [])) for farm in farms)
        summary = (
            f"Mock farm assistant response. I can see {len(farms)} farm(s), "
            f"{plots_count} plot(s), and {len(available_fields)} available field reference(s)."
        )
        if user_message:
            summary += f" Your question was: {user_message}"
        if fallback_reason:
            summary += f" Fallback reason: {fallback_reason}"
        return {
            "text": summary,
            "provider": "mock",
            "model": self.model,
            "mocked": True,
        }
