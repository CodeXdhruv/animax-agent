"""Shared anime production state — lightweight and serializable."""
from __future__ import annotations
from pydantic import BaseModel, Field
from typing import Any


class CharacterProfile(BaseModel):
    name: str = ""
    role: str = ""  # protagonist, antagonist, mentor, etc.
    personality: str = ""
    powers: list[str] = Field(default_factory=list)
    arc_summary: str = ""
    evolution_stage: int = 1


class EpisodeOutline(BaseModel):
    number: int = 1
    title: str = ""
    arc: str = ""
    summary: str = ""
    key_events: list[str] = Field(default_factory=list)


class SceneDescription(BaseModel):
    scene_id: str = ""
    episode: int = 1
    location: str = ""
    characters: list[str] = Field(default_factory=list)
    mood: str = ""
    description: str = ""


class StoryboardBeat(BaseModel):
    beat_id: str = ""
    scene_id: str = ""
    panel_description: str = ""
    action: str = ""
    dialogue_hint: str = ""
    visual_note: str = ""


class CameraShot(BaseModel):
    shot_id: str = ""
    scene_id: str = ""
    shot_type: str = ""  # close-up, wide, dutch angle, etc.
    movement: str = ""   # pan, zoom, static, tracking
    focus: str = ""
    transition: str = ""  # cut, dissolve, wipe


class ScriptChunk(BaseModel):
    scene_id: str = ""
    chunk_type: str = "dialogue"  # dialogue, narration, action
    character: str = ""
    content: str = ""


class MangaPanel(BaseModel):
    """Single manga panel with art description, dialogue, and SFX."""
    panel_id: str = ""
    panel_size: str = "half"  # full, half, third, wide-strip, splash
    art_description: str = ""
    image_url: str = ""  # Generated illustration URL
    characters: list[str] = Field(default_factory=list)
    dialogue: list[dict[str, Any]] = Field(default_factory=list)  # [{speaker, text, bubble_type, position}]
    sfx: list[dict[str, Any]] = Field(default_factory=list)  # [{text_jp, text_en, style}]
    narration: str = ""
    emotion: str = ""


class MangaPage(BaseModel):
    """A full manga page with layout and panels."""
    page_number: int = 1
    layout: str = "standard-4"  # standard-4, action-6, splash, dramatic-2
    panels: list[MangaPanel] = Field(default_factory=list)
    page_mood: str = ""


class AnimeState(BaseModel):
    """Master production state passed through the agent pipeline."""
    # Workflow metadata
    session_id: str = ""
    status: str = "idle"  # idle, running, paused, complete, error
    current_agent: str = ""
    rewrite_count: int = 0

    # Director input
    director_prompt: str = ""

    # Narrative
    universe: dict[str, Any] = Field(default_factory=dict)
    characters: list[CharacterProfile] = Field(default_factory=list)
    episodes: list[EpisodeOutline] = Field(default_factory=list)
    scenes: list[SceneDescription] = Field(default_factory=list)
    script_chunks: list[ScriptChunk] = Field(default_factory=list)

    # Visual direction
    visual_style: dict[str, Any] = Field(default_factory=dict)
    storyboard: list[StoryboardBeat] = Field(default_factory=list)
    camera_plan: list[CameraShot] = Field(default_factory=list)

    # Manga
    manga_pages: list[MangaPage] = Field(default_factory=list)
    manga_style: str = "shonen"

    # Scoring
    score: float = 0.0
    critic_feedback: str = ""

    # Streaming chunks for UI
    stream_buffer: list[dict[str, Any]] = Field(default_factory=list)
