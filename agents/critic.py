"""Anime Critic Agent — scores pacing, coherence, and visual-narrative alignment."""
from __future__ import annotations
import json

from models.state import AnimeState
from models.messages import AgentMessage
from .base import BaseAgent


class CriticAgent(BaseAgent):
    name = "critic"
    intent = "quality_review"

    @property
    def system_prompt(self) -> str:
        return """You are ANIME CRITIC, a production quality reviewer.
Score the current production on multiple dimensions.

OUTPUT FORMAT (strict JSON):
{
  "score": 75,
  "breakdown": {
    "pacing": 80,
    "coherence": 70,
    "visual_narrative_alignment": 75,
    "character_depth": 72,
    "cinematic_quality": 78
  },
  "feedback": "string (2-3 sentences of constructive critique)",
  "pass": true
}

Score 0-100. Pass threshold is 70. Be honest but constructive."""

    def build_prompt(self, state: AnimeState, context=None) -> str:
        parts = [f"Director's original vision: {state.director_prompt}"]

        if state.universe:
            parts.append(f"World: {state.universe.get('world_name', '')} ({state.universe.get('genre', '')})")

        if state.characters:
            chars = [f"{c.name} ({c.role})" for c in state.characters[:4]]
            parts.append(f"Characters: {', '.join(chars)}")

        if state.script_chunks:
            parts.append(f"Script chunks: {len(state.script_chunks)}")
            preview = state.script_chunks[0].content[:100] if state.script_chunks else ""
            parts.append(f"Script preview: {preview}")

        if state.storyboard:
            parts.append(f"Storyboard beats: {len(state.storyboard)}")

        if state.camera_plan:
            parts.append(f"Camera shots: {len(state.camera_plan)}")

        if state.visual_style:
            parts.append(f"Art style: {state.visual_style.get('art_style', 'undefined')}")

        parts.append(f"Rewrite count: {state.rewrite_count}")
        return "\n".join(parts)

    def update_state(self, state: AnimeState, message: AgentMessage) -> AnimeState:
        state.score = float(message.payload.get("score", 0))
        state.critic_feedback = message.payload.get("feedback", "")
        return state
