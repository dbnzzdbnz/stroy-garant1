from __future__ import annotations
import json,os,sys,hashlib
from pathlib import Path
sys.path.insert(0,os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient
api=SiteFilesApiClient.from_environment()
h=api.handler_capabilities();p=api.ping();c=api.capabilities(refresh=True);f=c.get("features",{})
db={"configured":f.get("database") is True,"checked":False,"connected":None}
if db["configured"]:
 x=api.db_ping();db.update({"checked":True,"connected":x.get("connected") is True})
def listing(path):
 try:
  r=api.list_dir(path,limit=500)
  return {"ok":True,"items":r.get("items",[])}
 except Exception as e:
  return {"ok":False,"error_type":type(e).__name__,"message":str(e),"error_code":getattr(e,"error_code",None),"http_status":getattr(e,"http_status",None)}
data={"preflight":{"handler_version":(h.get("capabilities",{}).get("handler",{}) or {}).get("version"),"ping":bool(p),"database":db,"credentials_emitted":False,"database_modified":False,"site_files_modified":False},
 "root":listing(""),"js":listing("js"),"assets":listing("assets"),"assets_portfolio":listing("assets/portfolio")}
for path in ["site-page-router.php","css/internal-pages.css"]:
 try:
  b=api.read_bytes(path);data[path]={"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
 except Exception as e:data[path]={"error":str(e)}
out=Path(os.environ["CLOUD_TASK_ARTIFACTS"]);out.mkdir(parents=True,exist_ok=True)
(out/"portfolio-destination-path-diagnostic.json").write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding="utf-8")
print("PORTFOLIO_PATH_DIAGNOSTIC=SUCCESS")
print(json.dumps(data,ensure_ascii=False,indent=2))
