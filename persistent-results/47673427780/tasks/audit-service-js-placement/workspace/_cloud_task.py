from __future__ import annotations
import os,sys,json,re
from pathlib import Path
sys.path.insert(0,os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient
api=SiteFilesApiClient.from_environment()
result={}
checks={
 "site-header.php":[r"contact-ui\.js",r"service-pages\.css",r"internal-pages\.css",r"</body>",r"sg-callback-form",r"sg-modal-submit",r"sg-callback-form\s+label",r"sg-form-honeypot"],
 "site-page-router.php":[r"pageBodyHtml",r"echo\s+\$pageBodyHtml",r"require.*site-header",r"contact-ui\.js",r"pageStylesheetUrl"],
 "js/contact-ui.js":[r"input\[type.?tel",r"PhoneMask",r"applyPhoneMask",r"mailForms",r"data-sg-mail-form",r"const form = document.getElementById"],
 "css/service-pages.css":[r"sg-service-page-cta",r"sg-service-main",r"sg-text-service"]
}
for path,patterns in checks.items():
 try:
  raw=api.read_bytes(path);txt=raw.decode("utf-8-sig",errors="replace")
  found=[]
  for pat in patterns:
   for m in list(re.finditer(pat,txt,re.I))[:8]:
    a=max(0,m.start()-250);b=min(len(txt),m.end()+450)
    found.append({"pattern":pat,"offset":m.start(),"context":txt[a:b]})
  result[path]={"bytes":len(raw),"matches":found}
 except Exception as e:result[path]={"error":repr(e)[:250]}
p=Path(os.environ["CLOUD_TASK_ARTIFACTS"]);p.mkdir(parents=True,exist_ok=True)
(p/"script-placement-audit.json").write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf-8")
print(json.dumps(result,ensure_ascii=False,indent=2))
