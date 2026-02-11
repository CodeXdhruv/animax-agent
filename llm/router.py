"""LLM Router — routes all agent calls to Groq free tier with JSON mode."""
from __future__ import annotations
import json
import logging
import re
from langchain_core.messages import SystemMessage, HumanMessage
from langchain_groq import ChatGroq
import config

logger = logging.getLogger("anime_director.llm")


class LLMRouter:
    """Routes LLM calls to Groq's free tier with forced JSON output."""

    def __init__(self):
        self._groq = None
        self._groq_json = None

    @property
    def groq(self) -> ChatGroq:
        if self._groq is None:
            self._groq = ChatGroq(
                api_key=config.GROQ_API_KEY,
                model=config.GROQ_MODEL,
                max_tokens=config.MAX_TOKENS,
                temperature=config.TEMPERATURE,
            )
        return self._groq

    @property
    def groq_json(self) -> ChatGroq:
        """Groq with JSON mode forced — guarantees valid JSON output."""
        if self._groq_json is None:
            self._groq_json = ChatGroq(
                api_key=config.GROQ_API_KEY,
                model=config.GROQ_MODEL,
                max_tokens=config.MAX_TOKENS,
                temperature=config.TEMPERATURE,
                model_kwargs={"response_format": {"type": "json_object"}},
            )
        return self._groq_json

    async def call(
        self,
        agent_name: str,
        system_prompt: str,
        user_prompt: str,
    ) -> str:
        """Call Groq LLM with JSON mode and return the text response."""
        logger.info(f"[{agent_name}] → groq (json_mode) | prompt length: {len(user_prompt)}")

        try:
            # Ensure system prompt tells the LLM to output JSON
            json_system = system_prompt
            if "json" not in system_prompt.lower():
                json_system += "\n\nYou MUST respond with valid JSON only. No markdown, no explanation."

            messages = [
                SystemMessage(content=json_system),
                HumanMessage(content=user_prompt),
            ]
            response = await self.groq_json.ainvoke(messages)
            result = response.content.strip()
            
            # Validate it's actually JSON
            try:
                json.loads(result)
                logger.info(f"[{agent_name}] ← {len(result)} chars (valid JSON)")
            except json.JSONDecodeError:
                logger.warning(f"[{agent_name}] Response not valid JSON despite json_mode, attempting extraction")
                result = self._extract_json(result)

            return result

        except Exception as e:
            logger.error(f"[{agent_name}] Groq call failed: {e}")
            # Fallback: try without JSON mode
            try:
                messages = [
                    SystemMessage(content=system_prompt),
                    HumanMessage(content=user_prompt),
                ]
                response = await self.groq.ainvoke(messages)
                return response.content.strip()
            except Exception as e2:
                logger.error(f"[{agent_name}] Fallback also failed: {e2}")
                return f'{{"error": "Agent {agent_name} could not get LLM response: {e2}"}}'

    def _extract_json(self, raw: str) -> str:
        """Last resort: try to extract JSON from a messy response."""
        # Try to find {...} block
        brace_start = raw.find("{")
        brace_end = raw.rfind("}")
        if brace_start != -1 and brace_end > brace_start:
            candidate = raw[brace_start:brace_end + 1]
            try:
                json.loads(candidate)
                return candidate
            except json.JSONDecodeError:
                pass
        return raw


# Singleton
llm_router = LLMRouter()
