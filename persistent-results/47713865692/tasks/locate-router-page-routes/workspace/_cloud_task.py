from __future__ import annotations
import json, os, re, sys
from pathlib import Path
sys.path.insert(0,os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient
api=SiteFilesApiClient.from_environment()
h=api.handler_capabilities(); ping=api.ping(); caps=api.capabilities(refresh=True)
if not isinstance(ping,dict) or not isinstance(caps,dict): raise RuntimeError("Preflight failed")
path="site-page-router.php"
raw=api.read_bytes(path)
text=raw.decode("utf-8-sig",errors="replace")
terms=["/uslugi/","/o-kompanii/","Каталог услуг","О компании","sg-fillable-slot","$pageBodyHtml","pageBodyHtml","Выберите направление"]
results={}
for term in terms:
  hits=[]; start=0
  while len(hits)<40:
    idx=text.find(term,start)
    if idx<0: break
    hits.append(idx); start=idx+len(term)
  snippets=[]
  for idx in hits[:18]:
    snippets.append({"offset":idx,"context":text[max(0,idx-900):min(len(text),idx+3000)]})
  results[term]={"count":len(hits),"snippets":snippets}
# Also summarize PHP route dispatch declarations with likely keys/functions.
lines=text.splitlines()
matches=[]
for n,line in enumerate(lines):
 if re.search(r"(?:REQUEST_URI|parse_url|route|pageBodyHtml|pageTitle|услуги|о-компании)",line,re.I):
  if len(matches)<220: matches.append({"line":n+1,"text":line[:500]})
report={"status":"success","path":path,"bytes":len(raw),"sha256":api.hash(path).get("sha256"),"matches":results,"route_lines":matches}
out=Path(os.environ["CLOUD_TASK_ARTIFACTS"]); out.mkdir(parents=True,exist_ok=True)
(out/"router-route-locations.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
print("ROUTER_ROUTE_SCAN=SUCCESS")
print(json.dumps(report,ensure_ascii=False,indent=2)[:50000])
