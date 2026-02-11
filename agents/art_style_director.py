"""Art Style Director Agent — defines anime palette, lighting, and visual themes."""
from __future__ import annotations

from models.state import AnimeState
from models.messages import AgentMessage
from .base import BaseAgent


class ArtStyleDirectorAgent(BaseAgent):
    name = "art_style_director"
    intent = "visual_style"

    @property
    def system_prompt(self) -> str:
        return """You are ART STYLE DIRECTOR, an anime visual designer.
Define the visual identity for the anime production.

OUTPUT FORMAT (strict JSON):
{
  "art_style": "string (e.g. cel-shaded, watercolor, high-contrast)",
  "color_palette": {
    "primary": "string (hex or description)",
    "secondary": "string",
    "accent": "string",
    "shadows": "string",
    "highlights": "string"
  },
  "lighting": "string (e.g. dramatic chiaroscuro, soft ambient, neon-lit)",
  "linework": "string (e.g. thick bold, fine detailed, sketchy)",
  "influences": ["anime/art reference 1", "reference 2"],
  "mood_visual": "string (how the visuals convey the story's mood)",
  "special_effects": ["effect1", "effect2"]
}

Think like Makoto Shinkai meets the story's genre."""

    def build_prompt(self, state: AnimeState, context=None) -> str:
        parts = [f"Director's vision: {state.director_prompt}"]
        if state.universe:
            parts.append(f"Genre: {state.universe.get('genre', '')}")
            parts.append(f"Tone: {state.universe.get('tone', '')}")
            parts.append(f"Setting: {state.universe.get('setting', '')}")
        if state.scenes:
            s = state.scenes[0]
            parts.append(f"Key scene mood: {s.mood} at {s.location}")
        return "\n".join(parts)

    def update_state(self, state: AnimeState, message: AgentMessage) -> AnimeState:
        if "raw_output" not in message.payload:
            state.visual_style = message.payload
        return state
