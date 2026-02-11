"""Structured agent communication protocol — no free-form chatter."""
from __future__ import annotations
from pydantic import BaseModel, Field
from typing import Any


class AgentMessage(BaseModel):
    """Every agent must emit messages in this exact format."""
    sender: str                          # agent name
    intent: str                          # e.g. "world_definition", "scene_visualization"
    payload: dict[str, Any] = Field(default_factory=dict)
    meta: dict[str, Any] = Field(default_factory=lambda: {"protocol": "v3"})

    def to_stream_event(self) -> dict:
        """Convert to a lightweight dict for WebSocket streaming."""
        return {
            "type": "AGENT_OUTPUT",
            "agent": self.sender,
            "intent": self.intent,
            "data": self.payload,
        }
