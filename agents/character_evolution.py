"""Character Evolution Agent — develops personalities, powers, and growth arcs."""
from __future__ import annotations
import json

from models.state import AnimeState, CharacterProfile
from models.messages import AgentMessage
from .base import BaseAgent


class CharacterEvolutionAgent(BaseAgent):
    name = "character_evolution"
    intent = "character_design"

    @property
    def system_prompt(self) -> str:
        return """You are CHARACTER EVOLUTION, an anime character designer.
Create or evolve characters that fit the world and story arcs.

OUTPUT FORMAT (strict JSON):
{
  "characters": [
    {
      "name": "string",
      "role": "protagonist|antagonist|mentor|rival|support",
      "personality": "string (2-3 key traits)",
      "powers": ["power1", "power2"],
      "arc_summary": "string (character's journey this season)",
      "evolution_stage": 1
    }
  ]
}

Create 2-4 characters. Make them memorable and complex."""

    def build_prompt(self, state: AnimeState, context=None) -> str:
        parts = [f"Director's vision: {state.director_prompt}"]
        if state.universe:
            parts.append(f"World: {state.universe.get('world_name', '')} ({state.universe.get('genre', '')})")
            parts.append(f"Power system: {state.universe.get('power_system', 'none')}")
        if state.episodes:
            arcs = [f"Ep{e.number}: {e.title}" for e in state.episodes[:3]]
            parts.append(f"Season arcs: {', '.join(arcs)}")
        if state.characters:
            parts.append(f"Existing characters to evolve: {json.dumps([c.model_dump() for c in state.characters], default=str)[:300]}")
        return "\n".join(parts)

    def update_state(self, state: AnimeState, message: AgentMessage) -> AnimeState:
        chars_data = message.payload.get("characters", [])
        state.characters = []
        for c in chars_data:
            state.characters.append(CharacterProfile(
                name=c.get("name", "Unknown"),
                role=c.get("role", "support"),
                personality=c.get("personality", ""),
                powers=c.get("powers", []),
                arc_summary=c.get("arc_summary", ""),
                evolution_stage=c.get("evolution_stage", 1),
            ))
        return state
