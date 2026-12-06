from __future__ import annotations
import json, os
from pathlib import Path
import sys
sys.path.insert(0, os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient

api=SiteFilesApiClient.from_environment()
inventory=api.walk_all("",limit=500,max_depth=1,max_entries=50000,include_hidden=True)
items=inventory if isinstance(inventory,list) else inventory.get("items",[])
root=[]
for x in items:
    path=x.get("path") or x.get("name") or ""
    if "/" not in path.strip("/"):
        root.append(x)
candidate_names=[
 "robots.txt","sitemap.xml","sitemap_index.xml","sitemap-index.xml",
 ".htaccess","404.html","404.php","403.html","500.html",
 "favicon.ico","favicon.svg","site.webmanifest","manifest.json",
 "browserconfig.xml","humans.txt","security.txt","ads.txt","llms.txt",
 "feed.xml","rss.xml","atom.xml","crossdomain.xml",
 "index.html","index.php"
]
checks={}
for name in candidate_names:
    try:
        s=api.stat(name)
        checks[name]={"exists":True,"type":s.get("type"),"size":s.get("size"),"modified_at":s.get("modified_at")}
    except Exception as e:
        msg=str(e)
        if "NOT_FOUND" in msg or "not found" in msg.lower() or "404" in msg:
            checks[name]={"exists":False}
        else:
            checks[name]={"exists":"unknown","error":type(e).__name__+":"+msg[:160]}
report={
 "status":"success",
 "mode":"read_only_host_root_inventory",
 "root_entries":[{"path":x.get("path") or x.get("name"),"type":x.get("type"),"size":x.get("size")} for x in root if not any(k in (x.get("path") or x.get("name") or "").lower() for k in ["config","backup","secret","key","credential","db"])][:300],
 "special_file_checks":checks,
 "modified":False,"database_modified":False
}
out=Path(os.environ["CLOUD_TASK_ARTIFACTS"]);out.mkdir(parents=True,exist_ok=True)
(out/"host-root-special-files.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
print(json.dumps(report,ensure_ascii=False,indent=2))
