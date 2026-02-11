"""Storyboard Planner Agent — converts scenes into storyboard beats."""
from __future__ import annotations

from models.state import AnimeState, StoryboardBeat
from models.messages import AgentMessage
from .base import BaseAgent


class StoryboardPlannerAgent(BaseAgent):
    name = "storyboard_planner"
    intent = "storyboard_design"

    @property
    def system_prompt(self) -> str:
        return """You are STORYBOARD PLANNER, an anime storyboard artist.
Break the scene into cinematic storyboard panels/beats.

OUTPUT FORMAT (strict JSON):
{
  "beats": [
    {
      "beat_id": "B001",
      "panel_description": "string (what we SEE in this panel)",
      "action": "string (what is HAPPENING)",
      "dialogue_hint": "string (key dialogue line or empty)",
      "visual_note": "string (art direction for this panel)"
    }
  ]
}

Create 4-6 beats. Think cinematically — like Miyazaki's storyboards."""

    def build_prompt(self, state: AnimeState, context=None) -> str:
        parts = [f"Director's vision: {state.director_prompt}"]
        if state.scenes:
            s = state.scenes[0]
            parts.append(f"Scene: {s.description}")
            parts.append(f"Location: {s.location}, Mood: {s.mood}")
            parts.append(f"Characters present: {', '.join(s.characters)}")
        if state.script_chunks:
            script_preview = " | ".join([
                f"[{c.chunk_type}] {c.character}: {c.content[:60]}"
                for c in state.script_chunks[:4]
            ])
            parts.append(f"Script: {script_preview}")
        if state.visual_style:
            parts.append(f"Art style: {state.visual_style.get('art_style', '')}")
        return "\n".join(parts)

    def update_state(self, state: AnimeState, message: AgentMessage) -> AnimeState:
        beats_data = message.payload.get("beats", [])
        scene_id = state.scenes[0].scene_id if state.scenes else "S01E01_001"
        state.storyboard = []
        for b in beats_data:
            state.storyboard.append(StoryboardBeat(
                beat_id=b.get("beat_id", ""),
                scene_id=scene_id,
                panel_description=b.get("panel_description", ""),
                action=b.get("action", ""),
                dialogue_hint=b.get("dialogue_hint", ""),
                visual_note=b.get("visual_note", ""),
            ))
        return state
