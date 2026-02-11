"""Art Generator service — Gemini Text → SVG manga panel illustrations.

Uses Gemini 2.5 Flash TEXT model to generate SVG line art for manga panels.
This avoids the low rate limits of the image generation model (10 RPM)
while the text model supports ~1500 RPM.

Images are saved as .svg locally and served via FastAPI static files.
"""
import asyncio
import hashlib
import logging
import re
from pathlib import Path
from typing import Any

import httpx
import config
import cloudinary
import cloudinary.uploader

logger = logging.getLogger("anime_director.art_generator")

# ── Cloudinary Config ──
if config.CLOUDINARY_CLOUD_NAME:
    cloudinary.config(
        cloud_name=config.CLOUDINARY_CLOUD_NAME,
        api_key=config.CLOUDINARY_API_KEY,
        api_secret=config.CLOUDINARY_API_SECRET
    )

# ── Config ──
GEMINI_API_KEY = config.GEMINI_API_KEY
GEMINI_TEXT_MODEL = "gemini-2.5-flash"
GEMINI_TEXT_URL = (
    f"https://generativelanguage.googleapis.com/v1beta/models/"
    f"{GEMINI_TEXT_MODEL}:generateContent"
)

# Directory to save generated panel SVGs
PANELS_DIR = Path(__file__).parent.parent / "generated_panels"
PANELS_DIR.mkdir(exist_ok=True)

# Style-specific SVG art directives
STYLE_SVG_DIRECTIVES = {
    "shonen": "Bold dynamic lines, speed lines radiating from action, thick ink outlines, crosshatch shading, dramatic foreshortened angles, high contrast black/white, explosive energy effects",
    "seinen": "Fine detailed linework, realistic proportions, subtle crosshatching for depth, atmospheric perspective, cinematic composition, delicate shading gradients with line density",
    "shojo": "Elegant flowing lines, decorative floral elements, sparkle/star effects, soft thin linework, expressive eyes with detailed highlights, ethereal flowing hair strands",
    "mecha": "Technical precision lines, detailed mechanical joints and panels, cockpit HUD overlays, geometric explosion effects, blueprint-like detail callouts, rivets and panel lines",
    "horror": "Scratchy irregular lines, heavy shadows with dense crosshatching, distorted perspectives, spiral/vortex patterns, dripping ink effects, jagged panel-breaking elements",
    "isekai": "Clean line art with RPG UI elements (HP bars, level indicators), fantasy rune circles, magical particle effects, portal swirls, stat windows as decorative elements",
}

# Max retries for rate-limited requests
MAX_RETRIES = 3


def _build_svg_prompt(art_description: str, style: str, emotion: str = "") -> str:
    """Build a prompt that instructs Gemini to generate manga panel SVG art."""
    style_dir = STYLE_SVG_DIRECTIVES.get(style, STYLE_SVG_DIRECTIVES["shonen"])

    return f"""Generate a complete SVG illustration for a manga panel. Output ONLY the SVG code, no explanation.

SPECIFICATIONS:
- SVG dimensions: 512x384 pixels (viewBox="0 0 512 384")
- Style: {style.upper()} manga — {style_dir}
- Mood/Emotion: {emotion or 'dynamic'}
- Scene: {art_description}

ARTISTIC REQUIREMENTS:
- Use ONLY black (#000000) lines on white (#FFFFFF) background — true manga ink style
- Create detailed CHARACTER FIGURES with faces, hair, clothing, poses (not just silhouettes)
- Draw expressive EYES, HAIR DETAILS, and CLOTHING FOLDS
- Add CROSSHATCHING and SCREENTONE PATTERNS using line groups for shading
- Include SPEED LINES or MOTION LINES for dynamic scenes
- Add BACKGROUND DETAILS (buildings, sky, environment)
- Use varying stroke-widths: 3-4px for main outlines, 1-2px for details, 0.5px for hatching
- Create DEPTH with line density (denser = darker/closer, sparser = lighter/farther)
- NO text, NO speech bubbles, NO labels — pure visual art
- Fill the entire 512x384 canvas — no empty space
- Make it look like a professional manga artist drew it with ink

OUTPUT: Only the complete <svg>...</svg> code. Nothing else."""


def _panel_filename(art_description: str, style: str) -> str:
    """Generate a deterministic filename for a panel."""
    key = f"{style}:{art_description}"
    digest = hashlib.sha256(key.encode()).hexdigest()[:16]
    return f"panel_{digest}.svg"


def _extract_svg(text: str) -> str:
    """Extract SVG code from Gemini response text."""
    # Try to find SVG within code blocks
    code_block = re.search(r'```(?:svg|xml|html)?\s*\n?(.*?)```', text, re.DOTALL)
    if code_block:
        text = code_block.group(1).strip()

    # Find the actual SVG element
    svg_match = re.search(r'(<svg[\s\S]*?</svg>)', text, re.DOTALL)
    if svg_match:
        return svg_match.group(1)

    return ""


async def generate_panel_svg(
    art_description: str,
    style: str,
    emotion: str = "",
) -> str:
    """Generate a manga panel SVG using Gemini text model.

    Returns:
        URL path like /panels/panel_abc123.svg (served by FastAPI)
    """
    if not art_description:
        return ""

    filename = _panel_filename(art_description, style)
    filepath = PANELS_DIR / filename

    # Return cached SVG if it exists
    if filepath.exists() and filepath.stat().st_size > 100:
        logger.info(f"Panel cache hit: {filename}")
        return f"/panels/{filename}"

    prompt = _build_svg_prompt(art_description, style, emotion)

    payload = {
        "contents": [
            {
                "parts": [{"text": prompt}]
            }
        ],
        "generationConfig": {
            "temperature": 0.9,
            "maxOutputTokens": 65536,
        },
    }

    for attempt in range(MAX_RETRIES):
        try:
            # verify=False to bypass local SSL certificate issues (common in some envs)
            async with httpx.AsyncClient(timeout=120.0, verify=False) as client:
                resp = await client.post(
                    f"{GEMINI_TEXT_URL}?key={GEMINI_API_KEY}",
                    json=payload,
                    headers={"Content-Type": "application/json"},
                )

                if resp.status_code == 429:
                    wait_time = min(10 * (attempt + 1), 60)
                    logger.warning(
                        f"Gemini rate limited, retrying in {wait_time}s "
                        f"(attempt {attempt + 1}/{MAX_RETRIES})"
                    )
                    await asyncio.sleep(wait_time)
                    continue

                if resp.status_code != 200:
                    logger.error(f"Gemini API error {resp.status_code}: {resp.text[:300]}")
                    return _generate_fallback_svg(art_description, style, emotion)

                data = resp.json()

                # Extract text response
                candidates = data.get("candidates", [])
                for candidate in candidates:
                    parts = candidate.get("content", {}).get("parts", [])
                    for part in parts:
                        text = part.get("text", "")
                        if text:
                            svg_code = _extract_svg(text)
                            if svg_code:
                                filepath.write_text(svg_code, encoding="utf-8")
                                logger.info(
                                    f"Panel SVG generated: {filename} "
                                    f"({len(svg_code)} chars)"
                                )
                                
                                # Upload to Cloudinary if configured
                                if config.CLOUDINARY_CLOUD_NAME:
                                    try:
                                        upload_result = await asyncio.to_thread(
                                            cloudinary.uploader.upload,
                                            str(filepath),
                                            folder="manga_panels",
                                            public_id=filepath.stem,
                                            resource_type="image",
                                            overwrite=True
                                        )
                                        secure_url = upload_result.get("secure_url")
                                        if secure_url:
                                            logger.info(f"Cloudinary upload success: {secure_url}")
                                            return secure_url
                                    except Exception as e:
                                        logger.error(f"Cloudinary upload failed: {e}")
                                        # Fallback to local
                                
                                return f"/panels/{filename}"

                logger.warning("Gemini returned no usable SVG")
                return _generate_fallback_svg(art_description, style, emotion)

        except Exception as e:
            logger.error(f"Gemini SVG generation failed (attempt {attempt + 1}): {e}")
            if attempt < MAX_RETRIES - 1:
                await asyncio.sleep(3)
                continue
            return _generate_fallback_svg(art_description, style, emotion)

    return _generate_fallback_svg(art_description, style, emotion)


def _generate_fallback_svg(
    art_description: str, style: str, emotion: str = ""
) -> str:
    """Generate a styled fallback SVG when Gemini is unavailable."""
    filename = _panel_filename(art_description, style)
    filepath = PANELS_DIR / filename

    # Create a manga-styled placeholder with the scene description
    desc_lines = art_description[:120]
    style_upper = style.upper()

    svg = f"""<svg width="512" height="384" viewBox="0 0 512 384" xmlns="http://www.w3.org/2000/svg">
  <rect width="512" height="384" fill="#fafafa" stroke="#000" stroke-width="3"/>
  <!-- Screentone background -->
  <defs>
    <pattern id="dots" width="6" height="6" patternUnits="userSpaceOnUse">
      <circle cx="3" cy="3" r="0.8" fill="#ccc"/>
    </pattern>
    <pattern id="lines" width="4" height="4" patternUnits="userSpaceOnUse">
      <line x1="0" y1="4" x2="4" y2="0" stroke="#ddd" stroke-width="0.5"/>
    </pattern>
  </defs>
  <rect width="512" height="384" fill="url(#dots)"/>
  <!-- Speed lines -->
  <g stroke="#000" stroke-width="0.5" opacity="0.15">
    <line x1="256" y1="192" x2="0" y2="0"/>
    <line x1="256" y1="192" x2="512" y2="0"/>
    <line x1="256" y1="192" x2="0" y2="384"/>
    <line x1="256" y1="192" x2="512" y2="384"/>
    <line x1="256" y1="192" x2="0" y2="192"/>
    <line x1="256" y1="192" x2="512" y2="192"/>
    <line x1="256" y1="192" x2="256" y2="0"/>
    <line x1="256" y1="192" x2="256" y2="384"/>
  </g>
  <!-- Panel label -->
  <rect x="156" y="152" width="200" height="80" rx="4" fill="white" stroke="#000" stroke-width="2"/>
  <text x="256" y="182" text-anchor="middle" font-family="sans-serif" font-size="11" font-weight="bold" fill="#333">[{style_upper}]</text>
  <text x="256" y="200" text-anchor="middle" font-family="sans-serif" font-size="9" fill="#666">{desc_lines[:50]}</text>
  <text x="256" y="216" text-anchor="middle" font-family="sans-serif" font-size="9" fill="#666">{desc_lines[50:100]}</text>
  <!-- Border frame -->
  <rect x="2" y="2" width="508" height="380" fill="none" stroke="#000" stroke-width="4"/>
</svg>"""

    filepath.write_text(svg, encoding="utf-8")
    return f"/panels/{filename}"


def get_panel_url(art_description: str, style: str, emotion: str = "") -> str:
    """Synchronous URL builder — returns expected panel path.

    The actual SVG generation happens asynchronously in generate_page_art().
    """
    if not art_description:
        return ""
    if not GEMINI_API_KEY:
        return _generate_fallback_svg(art_description, style, emotion)

    filename = _panel_filename(art_description, style)
    filepath = PANELS_DIR / filename
    if filepath.exists() and filepath.stat().st_size > 100:
        return f"/panels/{filename}"
    
    # File doesn't exist yet — return empty so frontend shows placeholder
    # The actual URL will be sent via PANEL_ART_READY event later
    return ""


async def generate_page_art(
    panels: list[dict[str, Any]],
    style: str,
    on_panel_ready=None,
) -> list[str]:
    """Generate SVG art for all panels sequentially with small delays.

    Args:
        panels: List of panel dicts with art_description and emotion
        style: Manga style category
        on_panel_ready: Optional callback(panel_id, url) for progressive loading

    Returns:
        List of panel SVG URL paths
    """
    urls = []

    for i, panel in enumerate(panels):
        art_desc = panel.get("art_description", "")
        if not art_desc:
            urls.append("")
            continue

        url = await generate_panel_svg(
            art_description=art_desc,
            style=style,
            emotion=panel.get("emotion", ""),
        )
        urls.append(url)
        logger.info(f"Panel {i + 1}/{len(panels)} done: {url}")

        # Notify frontend of ready panel
        if on_panel_ready:
            try:
                await on_panel_ready(
                    panel.get("panel_id", f"P{i + 1}"), url
                )
            except Exception:
                pass

        # Small delay between panels to be polite to the API
        if i < len(panels) - 1:
            await asyncio.sleep(1)

    return urls
