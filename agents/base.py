"""Base agent class — all agents inherit from this."""
from __future__ import annotations
import json
import logging
from abc import ABC, abstractmethod
from typing import Any, Callable, Awaitable

from models.state import AnimeState
from models.messages import AgentMessage
from llm.router import llm_router

logger = logging.getLogger("anime_director.agents")


class BaseAgent(ABC):
    """Abstract base for all anime production agents."""

    name: str = "base"
    intent: str = "generic"

    @property
    @abstractmethod
    def system_prompt(self) -> str:
        """System prompt defining this agent's role and output format."""
        ...

    def build_prompt(self, state: AnimeState, context: dict[str, Any] | None = None) -> str:
        """Build the user prompt from current state. Override for custom logic."""
        parts = [f"Director's request: {state.director_prompt}"]
        if state.universe:
            parts.append(f"Universe: {json.dumps(state.universe, default=str)[:300]}")
        if state.characters:
            chars = [c.name for c in state.characters[:5]]
            parts.append(f"Characters: {', '.join(chars)}")
        if context:
            parts.append(f"Additional context: {json.dumps(context, default=str)[:200]}")
        return "\n".join(parts)

    async def execute(
        self,
        state: AnimeState,
        context: dict[str, Any] | None = None,
        on_stream: Callable[[dict], Awaitable[None]] | None = None,
    ) -> AgentMessage:
        """Run this agent: call LLM and return structured message."""
        logger.info(f"[{self.name}] executing...")

        # Notify UI that this agent is active
        if on_stream:
            await on_stream({
                "type": "AGENT_STATUS",
                "agent": self.name,
                "status": "active",
            })

        prompt = self.build_prompt(state, context)
        raw = await llm_router.call(self.name, self.system_prompt, prompt)

        # Try to parse JSON from the response
        payload = self._parse_payload(raw)

        message = AgentMessage(
            sender=self.name,
            intent=self.intent,
            payload=payload,
        )

        # Stream the result to UI
        if on_stream:
            await on_stream(message.to_stream_event())
            await on_stream({
                "type": "AGENT_STATUS",
                "agent": self.name,
                "status": "complete",
            })

        logger.info(f"[{self.name}] done — payload keys: {list(payload.keys())}")
        return message

    def _parse_payload(self, raw: str) -> dict[str, Any]:
        """Attempt to extract JSON from LLM response, fallback to raw text."""
        if not raw or not raw.strip():
            return {"raw_output": "(empty response)"}

        # Try direct JSON parse
        try:
            return json.loads(raw)
        except (json.JSONDecodeError, ValueError):
            pass

        # Try to find JSON block in markdown (```json ... ```)
        for marker in ["```json", "```JSON", "```"]:
            marker_pos = raw.find(marker)
            if marker_pos != -1:
                content_start = marker_pos + len(marker)
                # Find closing ``` after the opening marker
                closing_pos = raw.find("```", content_start)
                if closing_pos != -1:
                    block = raw[content_start:closing_pos].strip()
                else:
                    # No closing ``` — take everything after the marker
                    block = raw[content_start:].strip()
                try:
                    return json.loads(block)
                except (json.JSONDecodeError, ValueError):
                    pass
                break  # Don't try other markers if we found one

        # Try to find any {...} block (greedy)
        brace_start = raw.find("{")
        brace_end = raw.rfind("}")
        if brace_start != -1 and brace_end > brace_start:
            try:
                return json.loads(raw[brace_start:brace_end + 1])
            except (json.JSONDecodeError, ValueError):
                pass

        # Try to find [...] block for arrays
        bracket_start = raw.find("[")
        bracket_end = raw.rfind("]")
        if bracket_start != -1 and bracket_end > bracket_start:
            try:
                arr = json.loads(raw[bracket_start:bracket_end + 1])
                return {"items": arr}
            except (json.JSONDecodeError, ValueError):
                pass

        # Fallback: return as raw text
        logger.warning(f"[{self.name}] Could not parse JSON, using raw text fallback")
        return {"raw_output": raw}

    def update_state(self, state: AnimeState, message: AgentMessage) -> AnimeState:
        """Apply this agent's output to the shared state. Override per agent."""
        return state
