"""Anime Director Studio V3 — FastAPI Backend with WebSocket real-time director mode."""
from __future__ import annotations
import asyncio
import json
import logging
from datetime import datetime, timezone
from contextlib import asynccontextmanager

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

import config
from models.state import AnimeState
from models.events import EventType, WebSocketEvent
from orchestrator.graph import run_workflow

# ── Logging ──
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(name)s] %(levelname)s: %(message)s",
)
logger = logging.getLogger("anime_director")


# ── Global State ──
class StudioState:
    """Global studio state manager."""
    def __init__(self):
        self.current_state: dict | None = None
        self.is_running: bool = False
        self.is_paused: bool = False
        self.active_connections: list[WebSocket] = []
        self._cancel_event: asyncio.Event = asyncio.Event()

    def reset_cancel(self):
        self._cancel_event.clear()

    def cancel(self):
        self._cancel_event.set()

    @property
    def should_cancel(self) -> bool:
        return self._cancel_event.is_set()


studio = StudioState()


# ── Lifespan ──
@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("🎬 Anime Director Studio V3 — Starting up...")
    logger.info(f"   Groq API key: {'✅ set' if config.GROQ_API_KEY else '❌ missing'}")
    yield
    logger.info("🎬 Anime Director Studio V3 — Shutting down...")


# ── App ──
app = FastAPI(
    title="Anime Director Studio V3",
    description="Multi-agent AI anime production system",
    version="3.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Broad for development; tighten for production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Serve generated manga panel images
import os
panels_dir = os.path.join(os.path.dirname(__file__), "generated_panels")
os.makedirs(panels_dir, exist_ok=True)
app.mount("/panels", StaticFiles(directory=panels_dir), name="panels")


# ── REST Endpoints ──
@app.get("/health")
async def health():
    return {
        "status": "ok",
        "studio": "Anime Director V3",
        "groq_configured": bool(config.GROQ_API_KEY),
        "active_connections": len(studio.active_connections),
        "is_running": studio.is_running,
    }


@app.get("/api/state")
async def get_state():
    if studio.current_state:
        return {"state": studio.current_state}
    return {"state": AnimeState().model_dump()}


class GenerateRequest(BaseModel):
    prompt: str
    existing_state: dict | None = None


@app.post("/api/generate")
async def generate(req: GenerateRequest):
    """Synchronous generation (non-streaming). Use WebSocket for real-time."""
    if studio.is_running:
        return {"error": "Generation already in progress"}
    
    studio.is_running = True
    try:
        result = await run_workflow(req.prompt, existing_state=req.existing_state)
        studio.current_state = result
        return {"state": result}
    except Exception as e:
        logger.error(f"Generation failed: {e}")
        return {"error": str(e)}
    finally:
        studio.is_running = False


# ── WebSocket Manager ──
async def broadcast(event: dict):
    """Broadcast an event to all connected WebSocket clients."""
    message = json.dumps(event, default=str)
    disconnected = []
    for ws in studio.active_connections:
        try:
            await ws.send_text(message)
        except Exception:
            disconnected.append(ws)
    for ws in disconnected:
        if ws in studio.active_connections:
            studio.active_connections.remove(ws)


async def stream_callback(event: dict):
    """Callback passed to agents for real-time streaming."""
    event["timestamp"] = datetime.now(timezone.utc).isoformat()
    await broadcast(event)


@app.websocket("/ws")
async def websocket_endpoint(ws: WebSocket):
    await ws.accept()
    studio.active_connections.append(ws)
    logger.info(f"WebSocket connected — total: {len(studio.active_connections)}")

    # Send connection confirmation
    await ws.send_text(json.dumps({
        "type": EventType.CONNECTED.value,
        "payload": {
            "message": "Connected to Anime Director Studio V3",
            "has_state": studio.current_state is not None,
        },
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }))

    # If we have existing state, send it
    if studio.current_state:
        await ws.send_text(json.dumps({
            "type": EventType.STATE_UPDATE.value,
            "payload": studio.current_state,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }, default=str))

    try:
        while True:
            data = await ws.receive_text()
            try:
                event = json.loads(data)
            except json.JSONDecodeError:
                await ws.send_text(json.dumps({
                    "type": EventType.ERROR.value,
                    "payload": {"message": "Invalid JSON"},
                }))
                continue

            event_type = event.get("type", "")
            payload = event.get("payload", {})

            # ── Handle events ──
            if event_type == EventType.START_GENERATION.value:
                if studio.is_running:
                    await ws.send_text(json.dumps({
                        "type": EventType.ERROR.value,
                        "payload": {"message": "Generation already in progress"},
                    }))
                    continue

                prompt = payload.get("prompt", "")
                if not prompt:
                    await ws.send_text(json.dumps({
                        "type": EventType.ERROR.value,
                        "payload": {"message": "No prompt provided"},
                    }))
                    continue

                # Start generation in background
                studio.is_running = True
                studio.is_paused = False
                studio.reset_cancel()

                manga_style = payload.get("manga_style", "shonen")

                asyncio.create_task(_run_generation(prompt, payload.get("existing_state"), manga_style))

            elif event_type == EventType.USER_INTERRUPT.value:
                logger.info("USER_INTERRUPT received")
                studio.cancel()
                await broadcast({
                    "type": EventType.AGENT_STATUS.value,
                    "agent": "system",
                    "status": "interrupted",
                })

            elif event_type == EventType.PAUSE.value:
                studio.is_paused = True
                await broadcast({
                    "type": EventType.AGENT_STATUS.value,
                    "agent": "system",
                    "status": "paused",
                })

            elif event_type == EventType.RESUME.value:
                studio.is_paused = False
                await broadcast({
                    "type": EventType.AGENT_STATUS.value,
                    "agent": "system",
                    "status": "resumed",
                })

            elif event_type == EventType.REPLAN.value:
                logger.info("REPLAN received")
                new_prompt = payload.get("prompt", "")
                if new_prompt and not studio.is_running:
                    studio.is_running = True
                    studio.reset_cancel()
                    asyncio.create_task(
                        _run_generation(new_prompt, studio.current_state, studio.current_state.get("manga_style", "shonen"))
                    )

            elif event_type == EventType.FINALIZE.value:
                if studio.current_state:
                    studio.current_state["status"] = "finalized"
                    await broadcast({
                        "type": EventType.STATE_UPDATE.value,
                        "payload": studio.current_state,
                        "status": "finalized",
                    })

    except WebSocketDisconnect:
        if ws in studio.active_connections:
            studio.active_connections.remove(ws)
        logger.info(f"WebSocket disconnected — total: {len(studio.active_connections)}")


async def _run_generation(prompt: str, existing_state: dict | None = None, manga_style: str = "shonen"):
    """Background task for running the generation workflow."""
    result = None
    try:
        await broadcast({
            "type": EventType.AGENT_STATUS.value,
            "agent": "system",
            "status": "starting",
            "prompt": prompt,
        })

        result = await run_workflow(
            director_prompt=prompt,
            on_stream=stream_callback,
            existing_state=existing_state,
            manga_style=manga_style,
        )

        studio.current_state = result

        # Send state to frontend IMMEDIATELY (panels show placeholders)
        await broadcast({
            "type": EventType.STATE_UPDATE.value,
            "payload": result,
            "status": "complete",
        })

    except Exception as e:
        logger.error(f"Generation error: {e}")
        await broadcast({
            "type": EventType.ERROR.value,
            "payload": {"message": str(e)},
        })
    finally:
        studio.is_running = False

    # ── Background: Generate manga panel art progressively ──
    if not result:
        return
    manga_pages = result.get("manga_pages", [])
    if not manga_pages:
        return

    from services.art_generator import generate_panel_svg
    style = result.get("manga_style", "shonen")
    logger.info(f"Starting progressive manga art generation ({style})...")

    for page in manga_pages:
        page_dict = page if isinstance(page, dict) else (page.model_dump() if hasattr(page, 'model_dump') else vars(page))
        for panel in page_dict.get("panels", []):
            panel_dict = panel if isinstance(panel, dict) else (panel.model_dump() if hasattr(panel, 'model_dump') else vars(panel))
            art_desc = panel_dict.get("art_description", "")
            if not art_desc:
                continue

            try:
                url = await generate_panel_svg(
                    art_description=art_desc,
                    style=style,
                    emotion=panel_dict.get("emotion", ""),
                )

                # Update state
                if isinstance(panel, dict):
                    panel["image_url"] = url
                else:
                    panel.image_url = url

                # Broadcast panel ready event to frontend
                await broadcast({
                    "type": EventType.PANEL_ART_READY.value,
                    "payload": {
                        "panel_id": panel_dict.get("panel_id", ""),
                        "image_url": url,
                    },
                })
                logger.info(f"Panel art ready: {panel_dict.get('panel_id', '')} → {url}")

            except Exception as e:
                logger.error(f"Panel art generation failed for {panel_dict.get('panel_id', '')}: {e}")

            # Small delay between panels
            await asyncio.sleep(1)

    logger.info("All manga panel art generation complete")



# ── Entry point ──
if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
