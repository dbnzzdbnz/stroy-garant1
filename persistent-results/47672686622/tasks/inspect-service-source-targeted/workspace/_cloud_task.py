from __future__ import annotations
import os,sys,json,re,hashlib
from pathlib import Path
sys.path.insert(0,os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient
api=SiteFilesApiClient.from_environment()
spec={
 "site-page-router.php":["Дорожки из щебня","Что входит в подраздел","M20 7 10 17l-5-5","sg-service-main","sg-service-page-intro","sg-service-sidebar--info","function sgp_"],
 "site-header.php":["<form class=\"sg-callback-form\"","data-sg-mail-form","service-pages.css","internal-pages.css"],
 "css/service-pages.css":["summary::after","summary:after","details","sg-service-main","sg-svg"],
 "css/internal-pages.css":[".sg-lead{",".sg-lead ","details summary","sg-callback-form"],
 "js/contact-ui.js":["data-sg-mail-form","page_url","FormData","sg-callback-form"],
 "form-handler.php":["personal_data_consent","form_name","page_url"]
}
out={}
for path,needles in spec.items():
 try:
  raw=api.read_bytes(path)
  txt=raw.decode("utf-8-sig",errors="replace")
  matches=[]
  for needle in needles:
   start=0; found=0
   while found<20:
    idx=txt.lower().find(needle.lower(),start)
    if idx<0:break
    a=max(0,idx-1800); b=min(len(txt),idx+3200)
    matches.append({"needle":needle,"offset":idx,"context":txt[a:b]})
    start=idx+max(1,len(needle));found+=1
  out[path]={"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest(),"matches":matches}
 except Exception as e: out[path]={"error":repr(e)[:400]}
result={"status":"targeted_service_source_audit","files":out}
p=Path(os.environ["CLOUD_TASK_ARTIFACTS"]);p.mkdir(parents=True,exist_ok=True)
(p/"targeted-service-source-audit.json").write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf-8")
print(json.dumps(result,ensure_ascii=False,indent=2))
if "error" in out.get("site-page-router.php",{}):
 raise SystemExit("Unable to read generic service page router.")
