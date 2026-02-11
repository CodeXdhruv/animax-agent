"""Season Planner Agent — plans long-term arcs across episodes."""
from __future__ import annotations
import json

from models.state import AnimeState, EpisodeOutline
from models.messages import AgentMessage
from .base import BaseAgent


class SeasonPlannerAgent(BaseAgent):
    name = "season_planner"
    intent = "season_arc"

    @property
    def system_prompt(self) -> str:
        return """You are SEASON PLANNER, an anime story arc architect.
Given a world and director's intent, plan a season of episodes.

OUTPUT FORMAT (strict JSON):
{
  "season_title": "string",
  "total_episodes": 3,
  "main_arc": "string (1-2 sentences)",
  "episodes": [
    {
      "number": 1,
      "title": "string",
      "arc": "string (setup/rising/climax/resolution)",
      "summary": "string (2-3 sentences)",
      "key_events": ["event1", "event2"]
    }
  ]
}

Plan 3 episodes max for efficiency. Make arcs compelling."""

    def build_prompt(self, state: AnimeState, context=None) -> str:
        parts = [f"Director's vision: {state.director_prompt}"]
        if state.universe:
            parts.append(f"World: {state.universe.get('world_name', '')} — {state.universe.get('genre', '')}")
            parts.append(f"Setting: {state.universe.get('setting', '')}")
            parts.append(f"Themes: {', '.join(state.universe.get('themes', []))}")
        return "\n".join(parts)

    def update_state(self, state: AnimeState, message: AgentMessage) -> AnimeState:
        episodes_data = message.payload.get("episodes", [])
        state.episodes = []
        for ep in episodes_data:
            state.episodes.append(EpisodeOutline(
                number=ep.get("number", 1),
                title=ep.get("title", ""),
                arc=ep.get("arc", ""),
                summary=ep.get("summary", ""),
                key_events=ep.get("key_events", []),
            ))
        return state
