"""Manga Writer Agent — converts storyboard + script into manga pages with panels.

Supports 6 manga style categories. Generates panel art descriptions
that are then illustrated by the art_generator service.
"""
from __future__ import annotations
import asyncio
import logging
from typing import Any

from models.state import AnimeState, MangaPage, MangaPanel
from models.messages import AgentMessage
from services.art_generator import generate_page_art, get_panel_url
from .base import BaseAgent

logger = logging.getLogger("anime_director.manga_writer")

# Style-specific system prompt instructions
STYLE_INSTRUCTIONS = {
    "shonen": """SHONEN style:
- Dynamic angled panels with speed lines and motion blur
- Bold character poses, dramatic power-up moments
- Use diagonal panel gutters for action sequences
- SFX: ドドド (menacing), バキ (impact), ゴゴゴ (rumbling), ズドン (explosion), ガッ (clash)
- Emphasize friendship, willpower, and dramatic reveals""",

    "seinen": """SEINEN style:
- Wide cinematic panels with ample whitespace
- Detailed, realistic character expressions
- Atmospheric shading and environmental detail
- SFX: ザァ (rain), シーン (silence), ドクン (heartbeat), ヒュウ (wind)
- Focus on psychological depth, moral ambiguity""",

    "shojo": """SHOJO style:
- Flowing, borderless panels with soft transitions
- Sparkle effects and flower motifs around emotional moments
- Close-ups on eyes and expressions
- SFX: ドキドキ (heartbeat), キラキラ (sparkle), フワッ (flutter), ギュッ (embrace)
- Emphasize romance, inner monologue, emotional resonance""",

    "mecha": """MECHA style:
- Technical panels with cockpit POV perspectives
- Detailed mechanical designs with component callouts
- Explosion double-page spreads
- SFX: ガシャン (mechanical), ズガガガ (beam fire), ドゴォォ (massive explosion), ウィーン (engine)
- Focus on scale, technology, tactical warfare""",

    "horror": """HORROR style:
- Irregular, claustrophobic panel shapes
- Heavy black shadows, stark contrast
- Unsettling close-ups and distorted perspectives
- SFX: ゾクッ (shiver), ギシ (creak), ドロッ (ooze), ヒタヒタ (footsteps), ジィー (stare)
- Build dread through pacing, reveal horror gradually""",

    "isekai": """ISEKAI style:
- Split-world panels showing both worlds
- Game UI overlay elements (HP bars, level-up notifications)
- Detailed fantasy backgrounds, magical effects
- SFX: ピコーン (level up), キィン (magic), ドーン (entrance), シュン (teleport)
- Contrast modern character reactions with fantasy settings""",
}


class MangaWriterAgent(BaseAgent):
    name = "manga_writer"
    intent = "manga_creation"

    @property
    def system_prompt(self) -> str:
        return """You are MANGA WRITER, a professional manga page compositor and writer.
Convert the storyboard and script into structured manga pages with panels.

OUTPUT FORMAT (strict JSON):
{
  "pages": [
    {
      "page_number": 1,
      "layout": "standard-4",
      "page_mood": "tense",
      "panels": [
        {
          "panel_id": "P001",
          "panel_size": "half",
          "art_description": "Detailed visual description of what should be drawn in this panel",
          "characters": ["character_name"],
          "dialogue": [
            {"speaker": "character_name", "text": "dialogue line", "bubble_type": "speech", "position": "top-right"}
          ],
          "sfx": [
            {"text_jp": "ドドド", "text_en": "DOOM", "style": "large"}
          ],
          "narration": "Optional narration text for this panel",
          "emotion": "intense"
        }
      ]
    }
  ]
}

RULES:
- Create 2-3 pages with 3-6 panels each
- panel_size: "full" (entire page), "half" (50%), "third" (33%), "wide-strip" (full width, half height), "splash" (dramatic full page)
- layout: "standard-4" (2x2), "action-6" (dynamic 3-row), "splash" (one big panel), "dramatic-2" (top/bottom split)
- bubble_type: "speech" (normal), "thought" (cloud), "shout" (spiked), "whisper" (small dashed)
- position: "top-left", "top-right", "center", "bottom-left", "bottom-right"
- sfx style: "large" (big dramatic), "medium" (action), "small" (ambient), "huge" (page-dominating)
- Art descriptions must be vivid and specific — describe composition, angles, lighting, character poses
- Include Japanese SFX appropriate to the manga style"""

    def build_prompt(self, state: AnimeState, context=None) -> str:
        parts = [f"Director's vision: {state.director_prompt}"]

        style = state.manga_style or "shonen"
        style_inst = STYLE_INSTRUCTIONS.get(style, STYLE_INSTRUCTIONS["shonen"])
        parts.append(f"\nMANGA STYLE: {style.upper()}\n{style_inst}")

        # Feed storyboard beats
        if state.storyboard:
            beats = []
            for b in state.storyboard:
                beats.append(
                    f"  [{b.beat_id}] {b.panel_description} | Action: {b.action} | "
                    f"Dialogue: {b.dialogue_hint} | Visual: {b.visual_note}"
                )
            parts.append(f"\nStoryboard beats:\n" + "\n".join(beats))

        # Feed script
        if state.script_chunks:
            script_lines = [
                f"  [{c.chunk_type}] {c.character}: {c.content[:80]}"
                for c in state.script_chunks[:8]
            ]
            parts.append(f"\nScript:\n" + "\n".join(script_lines))

        # Feed visual style
        if state.visual_style:
            parts.append(f"\nVisual style: {state.visual_style.get('art_style', '')}")
            if state.visual_style.get("color_palette"):
                parts.append(f"Color palette: {', '.join(state.visual_style['color_palette'])}")

        # Feed camera plan
        if state.camera_plan:
            camera_info = [
                f"  [{s.shot_id}] {s.shot_type} — {s.movement} — Focus: {s.focus}"
                for s in state.camera_plan[:6]
            ]
            parts.append(f"\nCamera plan:\n" + "\n".join(camera_info))

        # Characters
        if state.characters:
            chars = [f"  {c.name} ({c.role}): {c.personality[:60]}" for c in state.characters[:6]]
            parts.append(f"\nCharacters:\n" + "\n".join(chars))

        return "\n".join(parts)

    def update_state(self, state: AnimeState, message: AgentMessage) -> AnimeState:
        pages_data = message.payload.get("pages", [])
        style = state.manga_style or "shonen"

        state.manga_pages = []
        for page_data in pages_data:
            panels = []
            for p in page_data.get("panels", []):
                art_desc = p.get("art_description", "")
                emotion = p.get("emotion", "")
                # Placeholder URL — actual generation in run_workflow post-processing
                image_url = get_panel_url(art_desc, style, emotion) if art_desc else ""

                panels.append(MangaPanel(
                    panel_id=p.get("panel_id", ""),
                    panel_size=p.get("panel_size", "half"),
                    art_description=art_desc,
                    image_url=image_url,
                    characters=p.get("characters", []),
                    dialogue=p.get("dialogue", []),
                    sfx=p.get("sfx", []),
                    narration=p.get("narration", ""),
                    emotion=emotion,
                ))

            state.manga_pages.append(MangaPage(
                page_number=page_data.get("page_number", 1),
                layout=page_data.get("layout", "standard-4"),
                panels=panels,
                page_mood=page_data.get("page_mood", ""),
            ))

        logger.info(f"Manga: {len(state.manga_pages)} pages, style={style}")
        return state

