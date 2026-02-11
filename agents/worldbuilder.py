"""WorldBuilder Agent — creates universe rules, tone, and genre."""
from __future__ import annotations

from models.state import AnimeState
from models.messages import AgentMessage
from .base import BaseAgent


class WorldBuilderAgent(BaseAgent):
    name = "worldbuilder"
    intent = "world_definition"

    @property
    def system_prompt(self) -> str:
        return """You are WORLDBUILDER, an anime universe architect.
Given a director's concept, create the foundational world.

OUTPUT FORMAT (strict JSON):
{
  "world_name": "string",
  "genre": "string (e.g. mecha, shonen, cyberpunk)",
  "tone": "string (e.g. dark, hopeful, comedic)",
  "era": "string",
  "setting": "string (1-2 sentences)",
  "rules": ["list of 3-5 universe rules"],
  "power_system": "string (if applicable)",
  "factions": ["list of 2-3 major factions"],
  "themes": ["list of 2-3 core themes"]
}

Be creative and cinematic. Keep responses concise."""

    def build_prompt(self, state: AnimeState, context=None) -> str:
        prompt = f"Director's vision: {state.director_prompt}"
        if state.universe:
            prompt += f"\nExisting universe to expand: {state.universe.get('world_name', 'unnamed')}"
        return prompt

    def update_state(self, state: AnimeState, message: AgentMessage) -> AnimeState:
        if "raw_output" not in message.payload:
            state.universe = message.payload
        return state
