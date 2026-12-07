from __future__ import annotations
import hashlib, json, os, re, zipfile
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageOps
import sys
sys.path.insert(0, os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient

api = SiteFilesApiClient.from_environment()
handler = api.handler_capabilities()
ping = api.ping()
caps = api.capabilities(refresh=True)
features = caps.get("features", {}) if isinstance(caps, dict) else {}
if features.get("site_files") is not True:
    raise RuntimeError("Site Files API is not advertised; stopped without reading site files.")

page_bytes = api.read_bytes("site-page-router.php")
page_text = page_bytes.decode("utf-8", errors="replace")
referenced_names = sorted(set(re.findall(r"raboty-\d{2,}\.webp", page_text)))
listing = api.list_dir("assets/portfolio", limit=1000)
entries = listing.get("items", [])
asset_names = []
for item in entries:
    name = item.get("name") or str(item.get("path", "")).split("/")[-1]
    if re.fullmatch(r"raboty-\d{2,}\.webp", name):
        asset_names.append(name)
asset_names = sorted(set(asset_names), key=lambda s: int(re.search(r"(\d+)", s).group(1)))
if not asset_names:
    raise RuntimeError("No raboty-*.webp images were found in assets/portfolio.")
if referenced_names:
    missing = sorted(set(referenced_names) - set(asset_names))
    if missing:
        raise RuntimeError("Gallery page references missing image files: " + ", ".join(missing))

artifacts = Path(os.environ["CLOUD_TASK_ARTIFACTS"])
photo_dir = artifacts / "photos"
sheet_dir = artifacts / "contact-sheets"
photo_dir.mkdir(parents=True, exist_ok=True)
sheet_dir.mkdir(parents=True, exist_ok=True)
inventory = []
images = []
for index, name in enumerate(asset_names, start=1):
    path = "assets/portfolio/" + name
    raw = api.read_bytes(path)
    local = photo_dir / name
    local.write_bytes(raw)
    with Image.open(local) as im:
        im.load()
        width, height = im.size
        fmt = im.format
        rgb = im.convert("RGB")
    inventory.append({
        "number": index,
        "filename": name,
        "site_path": path,
        "bytes": len(raw),
        "sha256": hashlib.sha256(raw).hexdigest(),
        "width": width,
        "height": height,
        "format": fmt
    })
    images.append((index, name, rgb.copy()))
if len(images) != 27:
    raise RuntimeError(f"Expected 27 gallery photos based on current deployment; found {len(images)}.")

try:
    font = ImageFont.truetype(r"C:\Windows\Fonts\arialbd.ttf", 24)
    small_font = ImageFont.truetype(r"C:\Windows\Fonts\arial.ttf", 17)
except Exception:
    font = ImageFont.load_default()
    small_font = ImageFont.load_default()

cols, rows = 3, 3
tile_w, tile_h = 460, 560
thumb_w, thumb_h = 420, 470
for page_index in range(3):
    batch = images[page_index * 9:(page_index + 1) * 9]
    sheet = Image.new("RGB", (cols * tile_w, rows * tile_h), (238, 240, 243))
    draw = ImageDraw.Draw(sheet)
    for slot, (number, name, im) in enumerate(batch):
        x = (slot % cols) * tile_w
        y = (slot // cols) * tile_h
        draw.rounded_rectangle((x + 10, y + 10, x + tile_w - 10, y + tile_h - 10), radius=12, fill=(255, 255, 255))
        draw.text((x + 24, y + 18), f"Фото {number:02d}", fill=(20, 25, 32), font=font)
        draw.text((x + 24, y + 52), name, fill=(80, 85, 95), font=small_font)
        thumb = ImageOps.contain(im, (thumb_w, thumb_h), method=Image.Resampling.LANCZOS)
        px = x + (tile_w - thumb.width) // 2
        py = y + 85 + (thumb_h - thumb.height) // 2
        sheet.paste(thumb, (px, py))
    sheet.save(sheet_dir / f"gallery-contact-sheet-{page_index + 1}.jpg", quality=92, optimize=True)

report = {
    "status": "success",
    "site": "https://stroy-garant1.ru/raboty/",
    "read_only": True,
    "database_modified": False,
    "site_files_modified": False,
    "photo_count": len(images),
    "directory": "assets/portfolio/",
    "page_referenced_names_found": referenced_names,
    "photos": inventory,
    "contact_sheets": [
        "contact-sheets/gallery-contact-sheet-1.jpg",
        "contact-sheets/gallery-contact-sheet-2.jpg",
        "contact-sheets/gallery-contact-sheet-3.jpg"
    ]
}
(artifacts / "gallery-photo-inventory.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
with zipfile.ZipFile(artifacts / "gallery-photos-and-contact-sheets.zip", "w", compression=zipfile.ZIP_DEFLATED) as zf:
    for folder in (photo_dir, sheet_dir):
        for file in sorted(folder.glob("*")):
            zf.write(file, file.relative_to(artifacts))
print(json.dumps({
    "status": "success",
    "photos": len(images),
    "referenced_in_router": len(referenced_names),
    "site_files_modified": False,
    "database_modified": False,
    "contact_sheets": 3
}, ensure_ascii=False))
print("TASK_FINISHED")