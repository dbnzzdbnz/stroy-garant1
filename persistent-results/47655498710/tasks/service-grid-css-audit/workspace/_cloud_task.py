from __future__ import annotations
import hashlib, json, os, re, sys
from pathlib import Path
sys.path.insert(0, os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient
api=SiteFilesApiClient.from_environment()
def rule(src, sel):
    m=re.search(re.escape(sel)+r"\s*\{",src)
    if not m:return None
    start=m.start(); pos=m.end()-1; depth=0; quote=None; esc=False
    for i in range(pos,len(src)):
        c=src[i]
        if quote:
            if esc:esc=False
            elif ord(c)==92:esc=True
            elif c==quote:quote=None
            continue
        if c in ("'",'"'):quote=c
        elif c=="{":depth+=1
        elif c=="}":
            depth-=1
            if depth==0:return src[start:i+1]
    return src[start:start+600]
paths=["css/homepage-system.css","css/style.css","css/service-pages.css","css/site-enhancements.css","css/site-floating-ui.css","css/internal-pages.css"]
report={"files":{}}
home=api.read_bytes("index.php").decode("utf-8",errors="replace")
report["index_php"]={"sha256":api.hash("index.php").get("sha256"),
 "stylesheets":re.findall(r"<link\b[^>]*rel=['\"]stylesheet['\"][^>]*>",home,re.I),
 "style_tags":len(re.findall(r"</style\s*>",home,re.I)),
 "service_grid_markup_pos":home.find('class="service-grid')}
for path in paths:
 try:
  raw=api.read_bytes(path); src=raw.decode("utf-8",errors="replace")
  entry={"bytes":len(raw),"sha256":api.hash(path).get("sha256"),"service_related_selectors":{}}
  for sel in [".service-grid",".service-card",".service-card__image",".service-card__body",".service-card__number",".service-card h3",".service-card p",".round-link",".service-card__more"]:
   r=rule(src,sel)
   if r:entry["service_related_selectors"][sel]=r
  entry["service_tokens"]=len(re.findall(r"service-grid|service-card|round-link",src,re.I))
  report["files"][path]=entry
 except Exception as e:report["files"][path]={"error":str(e)}
out=Path(os.environ["CLOUD_TASK_ARTIFACTS"]);out.mkdir(parents=True,exist_ok=True)
(out/"service-grid-css-audit.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
print("SERVICE_GRID_CSS_AUDIT_COMPLETE",[(p,v.get("service_tokens",0)) for p,v in report["files"].items()])
