"""Configuration for Anime Director Studio V3."""
import os
from dotenv import load_dotenv

load_dotenv()

# --- LLM Provider Keys ---
GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")
POLLINATIONS_API_KEY = os.getenv("POLLINATIONS_API_KEY", "")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")

# --- Cloudinary ---
CLOUDINARY_CLOUD_NAME = os.getenv("CLOUDINARY_CLOUD_NAME", "")
CLOUDINARY_API_KEY = os.getenv("CLOUDINARY_API_KEY", "")
CLOUDINARY_API_SECRET = os.getenv("CLOUDINARY_API_SECRET", "")

# --- LLM Model Mappings ---
GROQ_MODEL = "llama-3.3-70b-versatile"

# --- Token Limits (free-tier optimization) ---
MAX_TOKENS = 1024
TEMPERATURE = 0.8

# --- Agent → Provider Routing (all Groq) ---
AGENT_PROVIDER_MAP = {
    "worldbuilder": "groq",
    "season_planner": "groq",
    "character_evolution": "groq",
    "script_writer": "groq",
    "art_style_director": "groq",
    "storyboard_planner": "groq",
    "camera_designer": "groq",
    "critic": "groq",
    "memory_summarizer": "groq",
}

# --- Orchestrator Settings ---
MAX_REWRITE_LOOPS = 2
CRITIC_THRESHOLD = 70  # Score out of 100

# --- CORS ---
ALLOWED_ORIGINS = [
    "http://localhost:3000",
    "https://*.vercel.app",
]

# --- Memory ---
CHROMA_PERSIST_DIR = os.getenv("CHROMA_PERSIST_DIR", "./chroma_data")
