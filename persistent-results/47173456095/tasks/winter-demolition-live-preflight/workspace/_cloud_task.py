from __future__ import annotations
import os, sys, json, hashlib
from pathlib import Path
sys.path.insert(0, os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient

out = Path(os.environ["CLOUD_TASK_ARTIFACTS"])
out.mkdir(parents=True, exist_ok=True)
api = SiteFilesApiClient.from_environment()
result = {"status":"running","database_modified":False,"site_files_modified":False,"credentials_emitted":False}
try:
    result["ping"] = api.ping()
    caps = api.capabilities(refresh=True)
    result["capabilities"] = caps
    try:
        result["router"] = api.hash("site-page-router.php")
    except Exception as exc:
        result["router_error"] = type(exc).__name__ + ": " + str(exc)
    assets = [
        "assets/winter-demolition-site-overview.webp",
        "assets/winter-demolition-cleared-access.webp",
        "assets/winter-demolition-disassembly.webp",
        "assets/winter-demolition-debris-removal.webp"
    ]
    result["assets"] = []
    for path in assets:
        try:
            meta = api.hash(path)
            result["assets"].append({"path":path,"exists":True,"meta":meta})
        except Exception as exc:
            result["assets"].append({"path":path,"exists":False,"error_type":type(exc).__name__})
    try:
        status = api.upload_status("759c6d4e053b5d41fda663e08b26aae9")
        result["previous_upload"] = {k:status.get(k) for k in ("upload_id","path","received_bytes","total_bytes","sha256","complete","expires_at")}
    except Exception as exc:
        result["previous_upload_error"] = type(exc).__name__ + ": " + str(exc)
    result["status"] = "success"
except Exception as exc:
    result["status"] = "failed"
    result["error"] = type(exc).__name__ + ": " + str(exc)
(out/"winter-demolition-live-preflight.json").write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf-8")
print(json.dumps(result,ensure_ascii=False,indent=2))
if result["status"] != "success":
    raise RuntimeError("Read-only Site Handler preflight failed.")
