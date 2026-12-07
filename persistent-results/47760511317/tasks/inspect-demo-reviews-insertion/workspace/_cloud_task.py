from __future__ import annotations
import hashlib, json, os, re, sys
from pathlib import Path
sys.path.insert(0, os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient

api = SiteFilesApiClient.from_environment()
handler = api.handler_capabilities()
ping = api.ping()
caps = api.capabilities(refresh=True)
if not isinstance(ping, dict) or not isinstance(caps, dict):
    raise RuntimeError("Site Handler preflight failed.")
hm = handler.get("capabilities", {}).get("handler", {}) if isinstance(handler, dict) else {}
features = caps.get("features", {}) if isinstance(caps, dict) else {}
db = {"configured": isinstance(features, dict) and features.get("database") is True, "checked": False, "connected": None}
if db["configured"]:
    dp = api.db_ping()
    db.update({"checked": True, "connected": dp.get("connected") is True})

targets = ["site-page-router.php", "css/internal-pages.css"]
report = {
    "status": "success",
    "preflight": {
        "handler_version": hm.get("version"),
        "site_files_api_reachable": True,
        "credentials_emitted": False,
        "database": db,
        "site_files_modified": False,
        "database_modified": False
    },
    "files": {}
}
for path in targets:
    raw = api.read_bytes(path)
    text = raw.decode("utf-8-sig", errors="replace")
    f = {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
    if path == "site-page-router.php":
        for term in ("$objectVisuals = [", "$visualGallery = ", "$reviewNote = ", "$main = '<div class=\"sg-service-page-intro\"", "sg-object-gallery"):
            idx = text.find(term)
            f[term] = {"count": text.count(term), "offset": idx, "context": text[max(0, idx-500):min(len(text), idx+900)] if idx >= 0 else None}
        f["visuals_tail"] = text[text.find("$objectVisuals = ["):text.find("$reviewNote = ")][:18000]
        f["review_note_context"] = text[max(0, text.find("$reviewNote = ")-200):text.find("$reviewNote = ")+1800]
    else:
        f["demo_css_present"] = "sg-demo-reviews" in text
        f["object_css_context"] = text[max(0, text.find(".sg-object-gallery")-200):text.find(".sg-object-gallery")+2400] if ".sg-object-gallery" in text else None
    report["files"][path] = f

out = Path(os.environ["CLOUD_TASK_ARTIFACTS"])
out.mkdir(parents=True, exist_ok=True)
(out / "demo-reviews-current-source-audit.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
print("DEMO_REVIEWS_SOURCE_AUDIT=SUCCESS")
print(json.dumps(report, ensure_ascii=False, indent=2)[:30000])
