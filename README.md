# 🎬 Anime Director Studio V3 - Backend

> **Where Creativity Meets Code.** Powered by LangGraph, Gemini 2.5, and Fast Global Infrastructure.

The **Anime Director Backend** is the intelligent core of the studio. It orchestrates a team of AI agents to write scripts, design shots, and generate high-fidelity manga panels in real-time.

---

## ✨ Key Features

- **🧠 Multi-Agent Orchestration**: Powered by **LangGraph**, coordinating specialized agents (Script Writer, Storyboard Artist, Art Director).
- **⚡ SVG Manga Generation**: Uses **Gemini 2.5 Flash** (Text Model) to generate scalable SVG line art, bypassing image generation rate limits.
- **☁️ Cloudinary Integration**: Automatically uploads generated panels to a global CDN for lightning-fast delivery.
- **🔄 Real-Time Streaming**: WebSocket server streams generation progress and progressive panel updates to the frontend.
- **🎨 Dynamic Styles**: Supports Shonen, Shojo, Seinen, Mecha, Horror, and Isekai artistic directives.

---

## 🛠️ Tech Stack

| Component | Technology | Role |
| :--- | :--- | :--- |
| **Framework** | FastAPI | High-performance async API & WebSocket server |
| **Workflow** | LangGraph | Agentic workflow orchestration |
| **LLM** | Gemini 2.5 Flash | SVG Art Generation & Creative Writing |
| **Storage** | Cloudinary | optimized image hosting & CDN |
| **Vector DB** | ChromaDB | Contextual memory for characters & lore |

---

## 🚀 Quick Start

### 1. Installation

```bash
cd backend
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

### 2. Configuration (`.env`)

Create a `.env` file with your keys:

```ini
GEMINI_API_KEY=your_gemini_key
GROQ_API_KEY=your_groq_key
CLOUDINARY_CLOUD_NAME=your_cloud_name
CLOUDINARY_API_KEY=your_api_key
CLOUDINARY_API_SECRET=your_api_secret
```

### 3. Run Server

```bash
uvicorn main:app --reload
```

Server runs at `http://localhost:8000`. WebSocket at `ws://localhost:8000/ws`.

---

## 📂 Project Structure

- `agents/`: Specialized AI agents (MangaWriter, Storyboarder, etc.)
- `orchestrator/`: LangGraph workflow definition (`graph.py`)
- `services/`: External integrations (`art_generator.py` for SVG/Cloudinary)
- `models/`: Pydantic data models
- `generated_panels/`: Local cache for generated art

---

Made by Dhruv
