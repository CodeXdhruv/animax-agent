import os
import asyncio
import cloudinary
import cloudinary.uploader
from pathlib import Path
from dotenv import load_dotenv

# Load env directly to be sure
load_dotenv()

# Cloudinary Config
CLOUD_NAME = os.getenv("CLOUDINARY_CLOUD_NAME")
API_KEY = os.getenv("CLOUDINARY_API_KEY")
API_SECRET = os.getenv("CLOUDINARY_API_SECRET")

print(f"Testing Cloudinary Upload...")
print(f"Cloud Name: {CLOUD_NAME}")
print(f"API Key: {API_KEY[:4]}****")

if not CLOUD_NAME or not API_KEY or not API_SECRET:
    print("❌ Missing credentials!")
    exit(1)

cloudinary.config(
    cloud_name=CLOUD_NAME,
    api_key=API_KEY,
    api_secret=API_SECRET
)

# Check for real panels
panels_dir = Path("generated_panels")
real_panel = next(panels_dir.glob("*.svg"), None)

if real_panel:
    print(f"Found real panel: {real_panel.name}")
    filepath = real_panel
    public_id = real_panel.stem
else:
    # Create a dummy SVG
    svg_content = """<svg width="200" height="200" xmlns="http://www.w3.org/2000/svg">
      <rect width="200" height="200" fill="#4285F4"/>
      <circle cx="100" cy="100" r="80" fill="#EA4335"/>
      <text x="100" y="100" font-family="Arial" font-size="24" fill="white" text-anchor="middle" dy=".3em">Cloudinary Test</text>
    </svg>"""

    filename = "cloudinary_test_image.svg"
    filepath = Path(filename)
    filepath.write_text(svg_content)
    public_id = "test_upload_verify"
    print(f"Created dummy SVG: {filename}")

try:
    print("Uploading to Cloudinary...")
    upload_result = cloudinary.uploader.upload(
        str(filepath),
        folder="manga_panels_test",
        public_id=public_id,
        resource_type="image",
        overwrite=True
    )
    
    url = upload_result.get("secure_url")
    print(f"\n✅ Upload Successful!")
    print(f"URL: {url}")
    
    # Cleanup only if dummy file
    if not real_panel:
        filepath.unlink()
    
except Exception as e:
    print(f"\n❌ Upload Failed: {e}")
    exit(1)
