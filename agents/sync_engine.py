"""Sync Engine — deterministic (non-LLM) agent aligning narrative ↔ visuals."""
from __future__ import annotations
import logging
from typing import Any, Callable, Awaitable

from models.state import AnimeState
from models.messages import AgentMessage

logger = logging.getLogger("anime_director.agents.sync")


class SyncEngine:
    """Co-Director Sync Engine — deterministic cross-referencing of narrative and visual outputs.
    This is NOT an LLM agent; it uses logic to ensure consistency."""

    name = "sync_engine"
    intent = "narrative_visual_sync"

    async def execute(
        self,
        state: AnimeState,
        context: dict[str, Any] | None = None,
        on_stream: Callable[[dict], Awaitable[None]] | None = None,
    ) -> AgentMessage:
        """Cross-reference script ↔ storyboard ↔ camera for consistency."""
        if on_stream:
            await on_stream({
                "type": "AGENT_STATUS",
                "agent": self.name,
                "status": "active",
            })

        issues = []
        sync_report = {}

        # Check: storyboard beats should roughly match script chunks
        n_beats = len(state.storyboard)
        n_chunks = len(state.script_chunks)
        if n_beats > 0 and n_chunks > 0:
            ratio = n_beats / n_chunks
            if ratio > 3 or ratio < 0.3:
                issues.append(f"Beat/script ratio imbalanced: {n_beats} beats vs {n_chunks} script chunks")
            sync_report["beat_script_ratio"] = round(ratio, 2)

        # Check: camera shots should match storyboard beats
        n_shots = len(state.camera_plan)
        if n_beats > 0 and n_shots > 0:
            if abs(n_shots - n_beats) > 2:
                issues.append(f"Camera shots ({n_shots}) don't align with storyboard beats ({n_beats})")
            sync_report["shot_beat_alignment"] = n_shots == n_beats

        # Check: characters in script should exist in character list
        char_names = {c.name.lower() for c in state.characters}
        script_chars = set()
        for chunk in state.script_chunks:
            if chunk.character:
                script_chars.add(chunk.character.lower())
        unknown_chars = script_chars - char_names
        if unknown_chars:
            issues.append(f"Unknown characters in script: {unknown_chars}")
        sync_report["character_consistency"] = len(unknown_chars) == 0

        # Check: scenes have characters in the scene list
        if state.scenes:
            scene_chars = {c.lower() for c in state.scenes[0].characters}
            missing = scene_chars - char_names
            if missing:
                issues.append(f"Scene references undefined characters: {missing}")

        # Check: visual style exists
        if not state.visual_style:
            issues.append("No visual style defined")
        sync_report["has_visual_style"] = bool(state.visual_style)

        sync_report["issues"] = issues
        sync_report["sync_pass"] = len(issues) == 0

        message = AgentMessage(
            sender=self.name,
            intent=self.intent,
            payload=sync_report,
        )

        if on_stream:
            await on_stream(message.to_stream_event())
            await on_stream({
                "type": "AGENT_STATUS",
                "agent": self.name,
                "status": "complete",
            })

        logger.info(f"[sync_engine] Issues found: {len(issues)}")
        return message

    def update_state(self, state: AnimeState, message: AgentMessage) -> AnimeState:
        return state
