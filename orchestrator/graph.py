"""LangGraph workflow — the anime production pipeline."""
from __future__ import annotations
import logging
import uuid
from typing import Any, Callable, Awaitable

from langchain_core.runnables import RunnableConfig
from langgraph.graph import StateGraph, END

from models.state import AnimeState
from agents import (
    WorldBuilderAgent,
    SeasonPlannerAgent,
    CharacterEvolutionAgent,
    ScriptWriterAgent,
    ArtStyleDirectorAgent,
    StoryboardPlannerAgent,
    CameraDesignerAgent,
    MangaWriterAgent,
    CriticAgent,
    SyncEngine,
)
from orchestrator.router import should_rewrite
from memory.engine import memory_engine

logger = logging.getLogger("anime_director.orchestrator")

# ── Instantiate agents ──
worldbuilder = WorldBuilderAgent()
season_planner = SeasonPlannerAgent()
character_evolution = CharacterEvolutionAgent()
script_writer = ScriptWriterAgent()
art_style_director = ArtStyleDirectorAgent()
storyboard_planner = StoryboardPlannerAgent()
camera_designer = CameraDesignerAgent()
critic = CriticAgent()
manga_writer = MangaWriterAgent()
sync_engine = SyncEngine()


def _make_node(agent, agent_name: str):
    """Create a LangGraph node function from an agent."""
    async def node_fn(state: dict, config: RunnableConfig | None = None) -> dict:
        # Reconstruct AnimeState from dict
        anime_state = AnimeState(**state)
        anime_state.current_agent = agent_name
        anime_state.status = "running"

        # Get callback from config
        on_stream = None
        if config and "configurable" in config:
            on_stream = config["configurable"].get("on_stream")

        try:
            # Execute the agent
            message = await agent.execute(anime_state, on_stream=on_stream)

            # Update state with agent's output
            anime_state = agent.update_state(anime_state, message)

            # Add to stream buffer
            anime_state.stream_buffer.append(message.to_stream_event())
        except Exception as e:
            logger.error(f"[{agent_name}] Agent failed: {e}")
            # Notify UI of error but continue pipeline
            if on_stream:
                await on_stream({
                    "type": "ERROR",
                    "agent": agent_name,
                    "payload": {"message": str(e)},
                })
            # Mark agent as complete even on error so pipeline continues
            if on_stream:
                await on_stream({
                    "type": "AGENT_STATUS",
                    "agent": agent_name,
                    "status": "complete",
                })

        return anime_state.model_dump()
    
    return node_fn


def _make_decision_node():
    """Create the decision router node."""
    async def decision_fn(state: dict, config: RunnableConfig | None = None) -> dict:
        anime_state = AnimeState(**state)
        decision = should_rewrite(anime_state)

        on_stream = None
        if config and "configurable" in config:
            on_stream = config["configurable"].get("on_stream")

        if on_stream:
            await on_stream({
                "type": "AGENT_STATUS",
                "agent": "decision_router",
                "status": "active",
                "decision": decision,
                "score": anime_state.score,
            })

        if decision == "rewrite":
            anime_state.rewrite_count += 1

        anime_state.current_agent = "decision_router"
        return anime_state.model_dump()

    return decision_fn


def _decision_edge(state: dict) -> str:
    """Conditional edge: rewrite or finalize."""
    anime_state = AnimeState(**state)
    return should_rewrite(anime_state)


def _finalize_node():
    """Final node: mark state as complete and store memory."""
    async def finalize_fn(state: dict, config: RunnableConfig | None = None) -> dict:
        anime_state = AnimeState(**state)
        anime_state.status = "complete"
        anime_state.current_agent = "finalized"

        # Save to memory
        try:
            memory_engine.store_state_snapshot(anime_state)
        except Exception as e:
            logger.error(f"Memory storage failed: {e}")

        on_stream = None
        if config and "configurable" in config:
            on_stream = config["configurable"].get("on_stream")

        if on_stream:
            await on_stream({
                "type": "STATE_UPDATE",
                "status": "complete",
                "score": anime_state.score,
                "feedback": anime_state.critic_feedback,
            })

        return anime_state.model_dump()

    return finalize_fn


def build_workflow() -> StateGraph:
    """Build the LangGraph anime production workflow."""
    workflow = StateGraph(dict)

    # Add nodes
    workflow.add_node("worldbuilder", _make_node(worldbuilder, "worldbuilder"))
    workflow.add_node("season_planner", _make_node(season_planner, "season_planner"))
    workflow.add_node("character_evolution", _make_node(character_evolution, "character_evolution"))
    workflow.add_node("script_writer", _make_node(script_writer, "script_writer"))
    workflow.add_node("art_style_director", _make_node(art_style_director, "art_style_director"))
    workflow.add_node("storyboard_planner", _make_node(storyboard_planner, "storyboard_planner"))
    workflow.add_node("camera_designer", _make_node(camera_designer, "camera_designer"))
    workflow.add_node("manga_writer", _make_node(manga_writer, "manga_writer"))
    workflow.add_node("sync_engine", _make_node(sync_engine, "sync_engine"))
    workflow.add_node("critic", _make_node(critic, "critic"))
    workflow.add_node("decision_router", _make_decision_node())
    workflow.add_node("finalize", _finalize_node())

    # Sequential edges: the production pipeline
    workflow.set_entry_point("worldbuilder")
    workflow.add_edge("worldbuilder", "season_planner")
    workflow.add_edge("season_planner", "character_evolution")
    workflow.add_edge("character_evolution", "script_writer")
    workflow.add_edge("script_writer", "art_style_director")
    workflow.add_edge("art_style_director", "storyboard_planner")
    workflow.add_edge("storyboard_planner", "camera_designer")
    workflow.add_edge("camera_designer", "manga_writer")
    workflow.add_edge("manga_writer", "sync_engine")
    workflow.add_edge("sync_engine", "critic")
    workflow.add_edge("critic", "decision_router")

    # Conditional edge from decision_router
    workflow.add_conditional_edges(
        "decision_router",
        _decision_edge,
        {
            "rewrite": "storyboard_planner",  # Loop back
            "finalize": "finalize",
        },
    )

    workflow.add_edge("finalize", END)

    return workflow


async def run_workflow(
    director_prompt: str,
    on_stream: Callable[[dict], Awaitable[None]] | None = None,
    existing_state: dict | None = None,
    manga_style: str = "shonen",
) -> dict:
    """Run the full anime production pipeline."""
    # Build initial state
    if existing_state:
        state = existing_state
        state["director_prompt"] = director_prompt
        state["status"] = "running"
        state["rewrite_count"] = 0
        state["stream_buffer"] = []
        if manga_style:
            state["manga_style"] = manga_style
    else:
        state = AnimeState(
            session_id=str(uuid.uuid4())[:8],
            director_prompt=director_prompt,
            status="running",
            manga_style=manga_style,
        ).model_dump()

    # Enrich with memory context
    try:
        memory_context = memory_engine.get_context_for_prompt(director_prompt)
        if memory_context:
            state["director_prompt"] += f"\n\n[MEMORY CONTEXT]\n{memory_context}"
    except Exception as e:
        logger.warning(f"Memory retrieval failed: {e}")

    # Build and compile workflow
    workflow = build_workflow()
    app = workflow.compile()

    # Run
    config = {"configurable": {"on_stream": on_stream}}

    logger.info(f"Starting workflow for: {director_prompt[:80]}...")

    final_state = None
    async for event in app.astream(state, config=config):
        # Each event is a dict with one key (the node name) mapping to the state
        for node_name, node_state in event.items():
            final_state = node_state
            logger.info(f"Completed node: {node_name}")

    return final_state or state

