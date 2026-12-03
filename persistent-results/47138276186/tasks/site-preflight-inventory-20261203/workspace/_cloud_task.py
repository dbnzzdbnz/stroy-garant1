from __future__ import annotations
import json, os, sys
from pathlib import Path
sys.path.insert(0, os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient
api = SiteFilesApiClient.from_environment()
handler = api.handler_capabilities()
ping = api.ping()
caps = api.capabilities(refresh=True)
features = caps.get("features", {}) if isinstance(caps.get("features", {}), dict) else {}
db = {"configured": features.get("database") is True, "checked": False, "connected": None, "driver": None}
if db["configured"]:
    d = api.db_ping()
    db.update({"checked": True, "connected": d.get("connected") is True, "driver": d.get("driver")})
nested = handler.get("capabilities", {}) if isinstance(handler, dict) else {}
hm = nested.get("handler", {}) if isinstance(nested, dict) else {}
preflight = {"status":"success","handler_version":hm.get("version"),"site_files_api_reachable":isinstance(ping,dict),"database":db,"available_features":sorted(k for k,v in features.items() if v is True),"credentials_emitted":False,"database_modified":False,"site_files_modified":False}
items = api.walk_all("", limit=500, max_depth=12, max_entries=100000, include_hidden=False)
rows=[]
for x in items:
    if isinstance(x,dict):
        p=x.get("path") or x.get("relative_path") or x.get("name")
        if isinstance(p,str): rows.append({"path":p,"type":x.get("type"),"size":x.get("size")})
wanted=[]
for r in rows:
    p=r["path"].lower()
    if any(t in p for t in ["seo_standard","page-checklist","sitemap.xml","myagkaya-otmostka","otmostka-iz-trotuarnoy","parkovka-pod-mashinu","stoyanka-iz-shchebnya","parkovka-iz-bu"]):
        wanted.append(r["path"])
read_files={}
for p in wanted[:30]:
    try:
        raw=api.read_bytes(p)
        if len(raw)<=2_000_000:
            read_files[p]=raw.decode("utf-8-sig",errors="replace")
    except Exception as e:
        read_files[p]="READ_ERROR: "+type(e).__name__
out=Path(os.environ["CLOUD_TASK_ARTIFACTS"]); out.mkdir(parents=True,exist_ok=True)
(out/"site-preflight.json").write_text(json.dumps(preflight,ensure_ascii=False,indent=2),encoding="utf-8")
(out/"site-inventory.json").write_text(json.dumps(rows,ensure_ascii=False,indent=2),encoding="utf-8")
(out/"site-target-files.json").write_text(json.dumps(read_files,ensure_ascii=False,indent=2),encoding="utf-8")
print("PREFLIGHT="+json.dumps(preflight,ensure_ascii=False))
print("INVENTORY_ITEMS="+str(len(rows)))
print("MATCHING_FILES="+json.dumps(wanted[:30],ensure_ascii=False))
print("TASK_FINISHED")
