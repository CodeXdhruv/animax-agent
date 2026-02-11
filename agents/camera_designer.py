"""Camera Designer Agent — plans anime cinematography."""
from __future__ import annotations

from models.state import AnimeState, CameraShot
from models.messages import AgentMessage
from .base import BaseAgent


class CameraDesignerAgent(BaseAgent):
    name = "camera_designer"
    intent = "camera_direction"

    @property
    def system_prompt(self) -> str:
        return """You are CAMERA DESIGNER, an anime cinematographer.
Design camera work for each storyboard beat.

OUTPUT FORMAT (strict JSON):
{
  "shots": [
    {
      "shot_id": "CAM001",
      "shot_type": "close-up|wide|medium|dutch-angle|bird-eye|low-angle",
      "movement": "static|pan-left|pan-right|zoom-in|zoom-out|tracking|crane-up",
      "focus": "string (what the camera focuses on)",
      "transition": "cut|dissolve|wipe|smash-cut|fade"
    }
  ]
}

Match each shot to a storyboard beat. Think like Satoshi Kon."""

    def build_prompt(self, state: AnimeState, context=None) -> str:
        parts = [f"Director's vision: {state.director_prompt}"]
        if state.storyboard:
            for i, b in enumerate(state.storyboard[:6]):
                parts.append(f"Beat {i+1}: {b.panel_description} | Action: {b.action}")
        if state.scenes:
            parts.append(f"Mood: {state.scenes[0].mood}")
        if state.visual_style:
            parts.append(f"Lighting: {state.visual_style.get('lighting', '')}")
        return "\n".join(parts)

    def update_state(self, state: AnimeState, message: AgentMessage) -> AnimeState:
        shots_data = message.payload.get("shots", [])
        scene_id = state.scenes[0].scene_id if state.scenes else "S01E01_001"
        state.camera_plan = []
        for s in shots_data:
            state.camera_plan.append(CameraShot(
                shot_id=s.get("shot_id", ""),
                scene_id=scene_id,
                shot_type=s.get("shot_type", "medium"),
                movement=s.get("movement", "static"),
                focus=s.get("focus", ""),
                transition=s.get("transition", "cut"),
            ))
        return state
