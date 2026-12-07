from __future__ import annotations
import json, os, sys, traceback
from pathlib import Path
sys.path.insert(0, os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient

api = SiteFilesApiClient.from_environment()
result = {"status":"running","database_accessed":False,"database_modified":False,"site_files_modified_by_this_check":False,"files":{},"errors":[]}
paths = [
 "index.html",
 "site-page-router.php",
 "private-backups/production-review-cleanup-index-html-20261207.bak",
 "private-backups/production-review-cleanup-site-page-router-php-20261207.bak",
 "private-backups/production-review-cleanup-index-html-20261207-2.bak",
 "private-backups/production-review-cleanup-site-page-router-php-20261207-2.bak"
]
for path in paths:
    item = {}
    try:
        h = api.hash(path)
        item["hash"] = h
    except Exception as exc:
        item["hash_error"] = type(exc).__name__ + ": " + str(exc)[:300]
        result["errors"].append({"path":path,"operation":"hash","error":item["hash_error"]})
    try:
        s = api.stat(path)
        item["stat"] = s
    except Exception as exc:
        item["stat_error"] = type(exc).__name__ + ": " + str(exc)[:300]
        result["errors"].append({"path":path,"operation":"stat","error":item["stat_error"]})
    result["files"][path] = item
try:
    caps = api.capabilities(refresh=True)
    result["handler"]={"reachable":True,"version":caps.get("version"),"features":caps.get("features",{})}
except Exception as exc:
    result["handler"]={"reachable":False,"error":type(exc).__name__+": "+str(exc)[:300]}
result["status"]="success" if result["handler"].get("reachable") else "unavailable"
out=Path(os.environ["CLOUD_TASK_ARTIFACTS"])
out.mkdir(parents=True,exist_ok=True)
(out/"reviews-site-state-after-timeout.json").write_text(json.dumps(result,ensure_ascii=True,indent=2),encoding="utf-8")
print("REVIEWS_SITE_STATE_CHECK="+result["status"].upper())
print(json.dumps(result,ensure_ascii=True,indent=2))
if not result["handler"].get("reachable"):
    raise RuntimeError("Site Handler is still unreachable; no writes were performed by this verification.")
