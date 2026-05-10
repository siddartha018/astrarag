"""
Unified LLM client interface for AstraRAG.

Supports Google Gemini and Groq providers with:
1. Standard content generation.
2. Token-by-token streaming.
3. Structured JSON outputs matching Pydantic schemas.
4. Automatic fallback/failover to alternative provider when quota limits (like 429) are hit.
"""

import logging
import json
import httpx
from typing import Optional, List, Dict, Any, AsyncIterator
import asyncio

from google import genai
from google.genai import types
from pydantic import BaseModel

from app.core.config import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()


class LLMClient:
    """Master LLM client abstraction layer supporting Gemini and Groq."""

    def __init__(self):
        self._gemini_client = None
        self._httpx_client = None

    def _get_gemini_client(self) -> genai.Client:
        """Lazy-initialize the Gemini client."""
        if not self._gemini_client:
            if not settings.GEMINI_API_KEY:
                raise ValueError("GEMINI_API_KEY is not configured in settings.")
            self._gemini_client = genai.Client(api_key=settings.GEMINI_API_KEY)
        return self._gemini_client

    def _get_httpx_client(self) -> httpx.AsyncClient:
        """Lazy-initialize the shared Async HTTPX client."""
        if not self._httpx_client:
            self._httpx_client = httpx.AsyncClient(timeout=60.0)
        return self._httpx_client

    async def close(self) -> None:
        """Close external HTTP connections."""
        if self._httpx_client:
            await self._httpx_client.aclose()
            self._httpx_client = None

    async def generate_content(
        self,
        prompt: str,
        system_instruction: Optional[str] = None,
        response_schema: Optional[type] = None,
        temperature: float = 0.2,
        provider: Optional[str] = None,
    ) -> str:
        """
        Generate standard text content from a prompt.
        Forced to Groq only for chat per user request.
        """
        # active_provider = (provider or settings.LLM_PROVIDER).lower()
        active_provider = "groq"

        try:
            return await self._generate_with_provider(
                provider=active_provider,
                prompt=prompt,
                system_instruction=system_instruction,
                response_schema=response_schema,
                temperature=temperature,
            )
        except Exception as e:
            # Fallback to gemini is commented out per user request.
            # fallback_provider = "groq" if active_provider == "gemini" else "gemini"
            # logger.warning(
            #     f"LLM generation failed on primary provider '{active_provider}' with: {e}. "
            #     f"Attempting automatic fallback to '{fallback_provider}'..."
            # )
            # try:
            #     return await self._generate_with_provider(
            #         provider=fallback_provider,
            #         prompt=prompt,
            #         system_instruction=system_instruction,
            #         response_schema=response_schema,
            #         temperature=temperature,
            #     )
            # except Exception as fe:
            #     logger.error(f"LLM fallback failed on '{fallback_provider}': {fe}")
            #     raise e
            raise e

    async def generate_structured_output(
        self,
        prompt: str,
        response_schema: type,
        system_instruction: Optional[str] = None,
        temperature: float = 0.0,
        provider: Optional[str] = None,
    ) -> BaseModel:
        """
        Generate and validate a structured JSON object matching a Pydantic schema.
        Handles both Gemini native schemas and Groq/Llama schema prompt-injections.
        """
        content_str = await self.generate_content(
            prompt=prompt,
            system_instruction=system_instruction,
            response_schema=response_schema,
            temperature=temperature,
            provider=provider,
        )

        try:
            # Clean up the output string from potential markdown wrappers
            cleaned = content_str.strip()
            if cleaned.startswith("```json"):
                cleaned = cleaned[7:]
            if cleaned.startswith("```"):
                cleaned = cleaned[3:]
            if cleaned.endswith("```"):
                cleaned = cleaned[:-3]
            cleaned = cleaned.strip()

            return response_schema.model_validate_json(cleaned)
        except Exception as e:
            logger.error(
                f"Failed to parse or validate structured output against schema "
                f"'{response_schema.__name__}': {e}. Content: {content_str}"
            )
            raise ValueError(f"Invalid structured LLM output schema: {e}")

    async def generate_content_stream(
        self,
        prompt: str,
        system_instruction: Optional[str] = None,
        temperature: float = 0.2,
        provider: Optional[str] = None,
    ) -> AsyncIterator[str]:
        """
        Stream tokens from LLM chunk-by-chunk using async generator.
        Forced to Groq only for chat per user request.
        """
        # active_provider = (provider or settings.LLM_PROVIDER).lower()
        active_provider = "groq"

        try:
            async for token in self._generate_stream_with_provider(
                provider=active_provider,
                prompt=prompt,
                system_instruction=system_instruction,
                temperature=temperature,
            ):
                yield token
        except Exception as e:
            # Fallback to gemini is commented out per user request.
            # fallback_provider = "groq" if active_provider == "gemini" else "gemini"
            # logger.warning(
            #     f"LLM streaming setup failed on '{active_provider}' with: {e}. "
            #     f"Attempting fallback stream on '{fallback_provider}'..."
            # )
            # try:
            #     async for token in self._generate_stream_with_provider(
            #         provider=fallback_provider,
            #         prompt=prompt,
            #         system_instruction=system_instruction,
            #         temperature=temperature,
            #     ):
            #         yield token
            # except Exception as fe:
            #     logger.error(f"LLM streaming fallback failed: {fe}")
            #     raise e
            raise e

    async def _generate_with_provider(
        self,
        provider: str,
        prompt: str,
        system_instruction: Optional[str] = None,
        response_schema: Optional[type] = None,
        temperature: float = 0.2,
    ) -> str:
        """Low-level execution of non-streaming LLM queries."""
        if provider == "gemini":
            client = self._get_gemini_client()
            config_kwargs = {"temperature": temperature}

            if system_instruction:
                config_kwargs["system_instruction"] = system_instruction
            if response_schema:
                config_kwargs["response_mime_type"] = "application/json"
                config_kwargs["response_schema"] = response_schema

            # Wrap blocking GenAI call in sync executor
            loop = asyncio.get_running_loop()

            def _call_gemini():
                return client.models.generate_content(
                    model=settings.LLM_MODEL,
                    contents=prompt,
                    config=types.GenerateContentConfig(**config_kwargs),
                )

            response = await loop.run_in_executor(None, _call_gemini)
            return response.text

        elif provider == "groq":
            if not settings.GROQ_API_KEY:
                raise ValueError("GROQ_API_KEY is not configured in settings.")

            url = "https://api.groq.com/openai/v1/chat/completions"
            headers = {
                "Authorization": f"Bearer {settings.GROQ_API_KEY}",
                "Content-Type": "application/json",
            }

            messages = []
            if system_instruction:
                messages.append({"role": "system", "content": system_instruction})

            if response_schema:
                # Enhance prompt with JSON-schema formatting specifications for Groq/Llama stability
                schema_json = json.dumps(response_schema.model_json_schema(), indent=2)
                enriched_prompt = (
                    f"{prompt}\n\n"
                    f"You MUST return a JSON object that strictly conforms to this JSON Schema:\n"
                    f"```json\n{schema_json}\n```\n"
                    f"Do not include any preambles, greetings, explaining text, or markdown code blocks (like ```json). "
                    f"Return ONLY the raw JSON object string."
                )
                messages.append({"role": "user", "content": enriched_prompt})
            else:
                messages.append({"role": "user", "content": prompt})

            payload = {
                "model": settings.GROQ_MODEL,
                "messages": messages,
                "temperature": temperature,
            }

            if response_schema:
                payload["response_format"] = {"type": "json_object"}

            client = self._get_httpx_client()
            response = await client.post(url, headers=headers, json=payload)
            response.raise_for_status()

            res_json = response.json()
            return res_json["choices"][0]["message"]["content"]

        else:
            raise ValueError(f"Unsupported LLM provider: {provider}")

    async def _generate_stream_with_provider(
        self,
        provider: str,
        prompt: str,
        system_instruction: Optional[str] = None,
        temperature: float = 0.2,
    ) -> AsyncIterator[str]:
        """Low-level execution of streaming LLM queries."""
        if provider == "gemini":
            client = self._get_gemini_client()
            config_kwargs = {"temperature": temperature}

            if system_instruction:
                config_kwargs["system_instruction"] = system_instruction

            loop = asyncio.get_running_loop()

            def _call_gemini_stream():
                return client.models.generate_content_stream(
                    model=settings.LLM_MODEL,
                    contents=prompt,
                    config=types.GenerateContentConfig(**config_kwargs),
                )

            # Retrieve stream generator in an executor
            response_stream = await loop.run_in_executor(None, _call_gemini_stream)
            for chunk in response_stream:
                if chunk.text:
                    yield chunk.text

        elif provider == "groq":
            if not settings.GROQ_API_KEY:
                raise ValueError("GROQ_API_KEY is not configured in settings.")

            url = "https://api.groq.com/openai/v1/chat/completions"
            headers = {
                "Authorization": f"Bearer {settings.GROQ_API_KEY}",
                "Content-Type": "application/json",
            }

            messages = []
            if system_instruction:
                messages.append({"role": "system", "content": system_instruction})
            messages.append({"role": "user", "content": prompt})

            payload = {
                "model": settings.GROQ_MODEL,
                "messages": messages,
                "temperature": temperature,
                "stream": True,
            }

            client = self._get_httpx_client()
            async with client.stream("POST", url, headers=headers, json=payload) as response:
                response.raise_for_status()
                async for line in response.aiter_lines():
                    if line.startswith("data:"):
                        data_str = line[5:].strip()
                        if data_str == "[DONE]":
                            break
                        if not data_str:
                            continue
                        try:
                            data_json = json.loads(data_str)
                            choice = data_json["choices"][0]
                            delta = choice.get("delta", {})
                            content = delta.get("content", "")
                            if content:
                                yield content
                                await asyncio.sleep(0.01)
                        except Exception:
                            continue
        else:
            raise ValueError(f"Unsupported LLM provider: {provider}")


# Global Singleton Client Instance
llm_client = LLMClient()
