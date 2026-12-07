from __future__ import annotations
import hashlib, json, os, re, sys, zipfile
from pathlib import Path
sys.path.insert(0, os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient

api = SiteFilesApiClient.from_environment()
handler = api.handler_capabilities()
ping = api.ping()
caps = api.capabilities(refresh=True)
page_bytes = api.read_bytes("site-page-router.php")
page_text = page_bytes.decode("utf-8", errors="replace")
referenced_names = sorted(set(re.findall(r"raboty-\d{2,}\.webp", page_text)))
artifacts = Path(os.environ["CLOUD_TASK_ARTIFACTS"])
photo_dir = artifacts / "photos"
photo_dir.mkdir(parents=True, exist_ok=True)
inventory = []
for number in range(1, 28):
    name = f"raboty-{number:02d}.webp"
    path = "assets/portfolio/" + name
    raw = api.read_bytes(path)
    (photo_dir / name).write_bytes(raw)
    inventory.append({
        "number": number,
        "filename": name,
        "site_path": path,
        "bytes": len(raw),
        "sha256": hashlib.sha256(raw).hexdigest()
    })
report = {
    "status": "success",
    "site": "https://stroy-garant1.ru/raboty/",
    "read_only": True,
    "database_modified": False,
    "site_files_modified": False,
    "handler_ping": ping,
    "gallery_photo_count": len(inventory),
    "directory": "assets/portfolio/",
    "page_referenced_names_found": referenced_names,
    "photos": inventory
}
(artifacts / "gallery-photo-inventory.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
with zipfile.ZipFile(artifacts / "gallery-original-photos.zip", "w", compression=zipfile.ZIP_DEFLATED) as zf:
    for file in sorted(photo_dir.glob("*.webp")):
        zf.write(file, file.name)
print(json.dumps({
    "status": "success",
    "photos": len(inventory),
    "total_bytes": sum(item["bytes"] for item in inventory),
    "referenced_in_router": len(referenced_names),
    "site_files_modified": False,
    "database_modified": False
}, ensure_ascii=False))
print("TASK_FINISHED")