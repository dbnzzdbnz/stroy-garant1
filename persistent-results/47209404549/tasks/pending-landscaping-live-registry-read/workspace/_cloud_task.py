from __future__ import annotations
import os,sys,json,hashlib
from pathlib import Path
sys.path.insert(0,os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient

out=Path(os.environ["CLOUD_TASK_ARTIFACTS"]);out.mkdir(parents=True,exist_ok=True)
api=SiteFilesApiClient.from_environment()
registry_raw=api.read_bytes("service-pages.json")
router_raw=api.read_bytes("site-page-router.php")
registry=json.loads(registry_raw.decode("utf-8-sig"))
targets=["avtomaticheskiy-poliv","obustroystvo-gazona","vspashka-zemli-na-dachnom-uchastke","posadka-rasteniy"]
rows=[]
def walk(node,trail=None):
 trail=trail or []
 if isinstance(node,dict):
  slug=node.get("slug")
  if slug in targets:
   rows.append({"slug":slug,"path":trail,"record":node})
  for k,v in node.items():
   walk(v,trail+[k])
 elif isinstance(node,list):
  for i,v in enumerate(node):walk(v,trail+[i])
walk(registry)
result={
 "status":"success",
 "service_registry_sha256":hashlib.sha256(registry_raw).hexdigest(),
 "router_sha256":hashlib.sha256(router_raw).hexdigest(),
 "registry_top_keys":list(registry.keys()) if isinstance(registry,dict) else None,
 "matches":rows,
 "matched_count":len(rows),
 "site_files_modified":[],
 "database_modified":False,
 "sitemap_modified":False
}
(out/"live-service-registry-targets.json").write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf-8")
print("REGISTRY_READ=SUCCESS")
print(json.dumps(result,ensure_ascii=False,indent=2))
