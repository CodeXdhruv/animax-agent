"""Script Writer Agent — writes dialogue and narration."""
from __future__ import annotations
import json

from models.state import AnimeState, SceneDescription, ScriptChunk
from models.messages import AgentMessage
from .base import BaseAgent


class ScriptWriterAgent(BaseAgent):
    name = "script_writer"
    intent = "script_writing"

    @property
    def system_prompt(self) -> str:
        return """You are SCRIPT WRITER, an anime screenplay author.
Write vivid dialogue and narration for the first key scene.

OUTPUT FORMAT (strict JSON):
{
  "scene": {
    "scene_id": "S01E01_001",
    "episode": 1,
    "location": "string",
    "characters": ["char1", "char2"],
    "mood": "string",
    "description": "string (scene setting, 1-2 sentences)"
  },
  "script": [
    {
      "chunk_type": "narration|dialogue|action",
      "character": "string (empty for narration)",
      "content": "string"
    }
  ]
}

Write 3-5 script chunks. Make dialogue feel like premium anime."""

    def build_prompt(self, state: AnimeState, context=None) -> str:
        parts = [f"Director's vision: {state.director_prompt}"]
        if state.universe:
            parts.append(f"World: {state.universe.get('world_name', '')} — tone: {state.universe.get('tone', '')}")
        if state.characters:
            chars = [f"{c.name} ({c.role}): {c.personality}" for c in state.characters[:4]]
            parts.append(f"Characters:\n" + "\n".join(chars))
        if state.episodes:
            ep = state.episodes[0]
            parts.append(f"Episode {ep.number}: {ep.title} — {ep.summary}")
        return "\n".join(parts)

    def update_state(self, state: AnimeState, message: AgentMessage) -> AnimeState:
        # Parse scene
        scene_data = message.payload.get("scene", {})
        if scene_data:
            state.scenes = [SceneDescription(
                scene_id=scene_data.get("scene_id", "S01E01_001"),
                episode=scene_data.get("episode", 1),
                location=scene_data.get("location", ""),
                characters=scene_data.get("characters", []),
                mood=scene_data.get("mood", ""),
                description=scene_data.get("description", ""),
            )]

        # Parse script chunks
        script_data = message.payload.get("script", [])
        state.script_chunks = []
        for chunk in script_data:
            state.script_chunks.append(ScriptChunk(
                scene_id=scene_data.get("scene_id", "S01E01_001"),
                chunk_type=chunk.get("chunk_type", "dialogue"),
                character=chunk.get("character", ""),
                content=chunk.get("content", ""),
            ))
        return state
