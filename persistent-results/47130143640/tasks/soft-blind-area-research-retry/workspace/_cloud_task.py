from __future__ import annotations
import json, os, sys, traceback
from pathlib import Path
helpers = os.environ.get("CLOUD_SANDBOX_HELPERS")
if not helpers:
    raise RuntimeError("CLOUD_SANDBOX_HELPERS is not configured by the sandbox worker.")
sys.path.insert(0, helpers)
from site_handler import SiteFilesApiClient

out = Path(os.environ["CLOUD_TASK_ARTIFACTS"])
out.mkdir(parents=True, exist_ok=True)
api = SiteFilesApiClient.from_environment()
result = {
    "status": "started",
    "repository": os.environ.get("GITHUB_REPOSITORY"),
    "target_page_url": "https://stroy-garant1.ru/uslugi/blagoustroystvo/otmostka-vokrug-doma/myagkaya-otmostka-vokrug-doma/",
    "read_only": True,
    "site_files_modified": False,
    "database_modified": False,
    "credentials_emitted": False,
}
try:
    handler = api.handler_capabilities()
    ping = api.ping()
    caps = api.capabilities(refresh=True)
    features = caps.get("features", {}) if isinstance(caps, dict) else {}
    db = {"configured": features.get("database") is True, "checked": False, "connected": None}
    if db["configured"]:
        dp = api.db_ping()
        db.update({"checked": True, "connected": dp.get("connected") is True, "driver": dp.get("driver")})
    hcaps = handler.get("capabilities", {}) if isinstance(handler, dict) else {}
    hmeta = hcaps.get("handler", {}) if isinstance(hcaps, dict) else {}
    result["preflight"] = {
        "status": "success",
        "handler_version": hmeta.get("version") if isinstance(hmeta, dict) else None,
        "site_files_api_reachable": isinstance(ping, dict),
        "database": db,
        "available_features": sorted(k for k,v in features.items() if v is True),
    }
    inventory = api.walk_all("", limit=500, max_depth=32, max_entries=50000, include_hidden=True)
    paths = [item.get("path") for item in inventory if isinstance(item, dict) and isinstance(item.get("path"), str)]
    slug = "myagkaya-otmostka-vokrug-doma"
    matches = sorted(p for p in paths if slug in p.lower())
    result["inventory"] = {"entries": len(inventory), "matching_page_paths": matches[:100]}
    wanted = ["seo_standard_stroy_garant.md", "page-checklist.html", "page-template.php", "service-pages.json"]
    docs = {}
    for p in wanted:
        if p in paths:
            raw = api.read_bytes(p)
            docs[p] = {"bytes": len(raw), "text": raw.decode("utf-8-sig", errors="replace")}
        else:
            docs[p] = {"missing": True}
    page_candidates = [p for p in matches if p.lower().endswith((".html", ".htm", ".php"))]
    for p in page_candidates[:5]:
        raw = api.read_bytes(p)
        docs[p] = {"bytes": len(raw), "text": raw.decode("utf-8-sig", errors="replace")}
    result["documents"] = docs
    result["status"] = "success"
except Exception as exc:
    result["status"] = "failed"
    result["error"] = {"type": type(exc).__name__, "message": str(exc)}
    result["traceback"] = traceback.format_exc()
(out / "page-research.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
print(json.dumps({k:v for k,v in result.items() if k != "documents"}, ensure_ascii=False, indent=2))
if result["status"] != "success":
    raise SystemExit(1)
