import json, os, hashlib, sys
from pathlib import Path
from datetime import datetime, timezone
ART=Path(os.environ["CLOUD_TASK_ARTIFACTS"]); ART.mkdir(parents=True,exist_ok=True)
sys.path.insert(0,str(Path(__file__).resolve().parents[4]/"sandbox"))
from site_handler import SiteFilesApiClient
api=SiteFilesApiClient.from_environment()
result={"timestamp_utc":datetime.now(timezone.utc).isoformat(),"database_accessed":False,"database_modified":False,"site_files_modified":False,"connected":False,"files":{},"directories":{}}
caps=api.capabilities(refresh=True); result["connected"]=True; result["capabilities"]=caps
for d in ("css","js","assets/portfolio"):
 try:
  result["directories"][d]=api.list_dir(d,limit=500,cursor=0).get("items",[])
 except Exception as e: result["directories"][d]={"error":type(e).__name__,"message":str(e)[:250]}
paths=("index.php","site-header.php","site-footer.php","css/internal-pages.css","css/home.css","css/homepage.css","css/main.css")
for path in paths:
 try:
  st=api.stat(path); data=api.read_bytes(path); digest=hashlib.sha256(data).hexdigest()
  (ART/(path.replace("/","__")+".txt")).write_bytes(data)
  text=data.decode("utf-8-sig",errors="replace")
  selectors=["sg-project-grid","sg-project-card","project-grid","projects-grid","sg-internal-content","showcase-section","portfolio-card","sg-internal-page"]
  selector_hits={s:text.find(s) for s in selectors if s in text}
  result["files"][path]={"exists":True,"size":len(data),"stat":st,"sha256":digest,"selectors":selector_hits,"text_file":path.replace("/","__")+".txt"}
 except Exception as e:
  result["files"][path]={"exists":False,"error_type":type(e).__name__,"message":str(e)[:250]}
(ART/"inspection.json").write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf-8")
print(json.dumps(result,ensure_ascii=False,indent=2))
print("INSPECTION_FINISHED")
