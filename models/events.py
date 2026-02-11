"""WebSocket event types for real-time director mode."""
from __future__ import annotations
from enum import Enum
from pydantic import BaseModel, Field
from typing import Any


class EventType(str, Enum):
    START_GENERATION = "START_GENERATION"
    STREAM_CHUNK = "STREAM_CHUNK"
    USER_INTERRUPT = "USER_INTERRUPT"
    REPLAN = "REPLAN"
    PAUSE = "PAUSE"
    RESUME = "RESUME"
    FINALIZE = "FINALIZE"
    AGENT_STATUS = "AGENT_STATUS"
    AGENT_OUTPUT = "AGENT_OUTPUT"
    STATE_UPDATE = "STATE_UPDATE"
    PANEL_ART_READY = "PANEL_ART_READY"
    ERROR = "ERROR"
    CONNECTED = "CONNECTED"


class WebSocketEvent(BaseModel):
    """Event envelope sent over WebSocket in both directions."""
    type: EventType
    payload: dict[str, Any] = Field(default_factory=dict)
    timestamp: str = ""


class DirectorCommand(BaseModel):
    """Parsed director command from the frontend."""
    prompt: str = ""
    action: str = ""  # new_episode, add_character, change_style, custom
    parameters: dict[str, Any] = Field(default_factory=dict)
