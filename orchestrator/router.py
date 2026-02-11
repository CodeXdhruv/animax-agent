"""Decision router — score-based rewrite loop."""
from __future__ import annotations
import logging

from models.state import AnimeState
import config

logger = logging.getLogger("anime_director.orchestrator.router")


def should_rewrite(state: AnimeState) -> str:
    """Decision router: if score < threshold and rewrites left, loop back to storyboard.
    
    Returns:
        "rewrite" — go back to storyboard_planner
        "finalize" — accept and finalize
    """
    if state.score < config.CRITIC_THRESHOLD and state.rewrite_count < config.MAX_REWRITE_LOOPS:
        logger.info(
            f"Score {state.score} < {config.CRITIC_THRESHOLD}, "
            f"rewrite #{state.rewrite_count + 1}/{config.MAX_REWRITE_LOOPS}"
        )
        return "rewrite"
    
    if state.score >= config.CRITIC_THRESHOLD:
        logger.info(f"Score {state.score} >= {config.CRITIC_THRESHOLD} — PASS")
    else:
        logger.info(f"Max rewrites reached ({state.rewrite_count}) — forcing finalize")
    
    return "finalize"
