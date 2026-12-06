from __future__ import annotations
import json, os, re, sys
from pathlib import Path
sys.path.insert(0,os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient
api=SiteFilesApiClient.from_environment()
handler=api.handler_capabilities(); ping=api.ping(); caps=api.capabilities(refresh=True)
if not isinstance(ping,dict) or not isinstance(caps,dict): raise RuntimeError("Preflight failed")
all_items=api.walk_all("",limit=500,max_depth=40,max_entries=180000,include_hidden=False)
files=[]
for it in all_items:
 if isinstance(it,dict) and it.get("type")=="file":
  path=it.get("path") or ""; size=it.get("size",0)
  if path.lower().endswith((".php",".html",".htm",".inc",".tpl",".phtml",".json")) and not path.startswith("private-backups/"):
   files.append({"path":path,"size":size})
outfiles=[]
targets=["index.php","uslugi","about","company","o-kompanii","review","otzy","routes","page","content","site-header.php","company-information.html"]
for f in files:
 p=f["path"]
 if p in ("index.php","site-header.php","company-information.html") or any(t in p.lower() for t in targets[1:]):
  entry=dict(f)
  if f["size"]<=1500000:
   try:
    content=api.read_bytes(p).decode("utf-8-sig",errors="replace")
    matches=[]
    for term in ("/uslugi/","/o-kompanii/","sg-fillable-slot","service-grid","Отзывы клиентов","Каталог услуг","О компании","<h1"):
     if term.lower() in content.lower(): matches.append(term)
    entry["matches"]=matches
    entry["beginning"]=content[:2500]
    entry["tail"]=content[-1800:] if len(content)>2500 else ""
    if p.lower().endswith(".php"):
     entry["route_refs"]=re.findall(r"(?:REQUEST_URI|SCRIPT_NAME|REQUEST_METHOD|PATH_INFO|parse_url|include|require)[^\n;]{0,180}",content,re.I)[:30]
   except Exception as e: entry["read_error"]=type(e).__name__+":"+str(e)[:160]
  outfiles.append(entry)
root=api.list_dir("",limit=1000,cursor=0)
root_entries=[{"name":it.get("name"),"type":it.get("type"),"size":it.get("size")} for it in root.get("items",[]) if isinstance(it,dict)]
report={"status":"success","total_inventory":len(all_items),"php_html_files":files,"selected_files":outfiles,"root":root_entries}
out=Path(os.environ["CLOUD_TASK_ARTIFACTS"]); out.mkdir(parents=True,exist_ok=True)
(out/"page-template-inventory.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
print("PAGE_TEMPLATE_INVENTORY=SUCCESS")
print(json.dumps(report,ensure_ascii=False,indent=2)[:50000])
