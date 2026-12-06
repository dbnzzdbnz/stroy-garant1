from __future__ import annotations
import hashlib,json,os,re,sys
from pathlib import Path
sys.path.insert(0,os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient
api=SiteFilesApiClient.from_environment()
h=api.handler_capabilities(); p=api.ping(); c=api.capabilities(refresh=True)
if not isinstance(p,dict) or not isinstance(c,dict): raise RuntimeError("Preflight failed")
paths=["css/internal-pages.css","site-header.php","site-page-router.php","assets/illustrative-objects/uslugi-illustration-01-landscape-garden.png","assets/illustrative-objects/uslugi-illustration-20-complete-garden.png"]
r={}
for path in paths:
 stat=api.stat(path)
 info={"size":stat.get("size"),"sha256":api.hash(path).get("sha256")}
 if path.endswith(".png"):
  r[path]=info; continue
 data=api.read_bytes(path); text=data.decode("utf-8-sig",errors="replace")
 info["bytes_read"]=len(data)
 if path=="css/internal-pages.css":
  info["rules"]={}
  for term in (".sg-service-main",".sg-service-page-intro",".sg-service-card-grid",".sg-service-card",".sg-fillable-slot",".sg-service-layout"):
   idx=text.find(term)
   info["rules"][term]=text[max(0,idx-250):idx+1800] if idx>=0 else None
  info["service_grid_present"]="service-grid" in text
 elif path=="site-header.php":
  info["image_src_count"]=len(re.findall(r'<img\b[^>]*src=["\']/?assets/urban-service-parent-',text,re.I))
  info["relative_mega_src_count"]=len(re.findall(r'<img\b[^>]*src=["\']assets/urban-service-parent-',text,re.I))
  info["service_grid_rules"]={}
  for term in (".service-grid",".service-card",".service-card__image",".service-card__body",".service-card__more"):
   idx=text.find(term)
   info["service_grid_rules"][term]=text[max(0,idx-220):idx+1800] if idx>=0 else None
 elif path=="site-page-router.php":
  info["service_catalog_snippet"]=text[text.find("if ($category===null)"):text.find("} elseif ($group===null)")][:3000]
  info["info_route_snippet"]=text[text.find("} elseif ($section==='info')"):]
  # Keep the report concise, but expose the info route header and current contentMap/loop block.
  ix=text.find("} elseif ($section==='info')")
  info["info_route_excerpt"]=text[ix:ix+7500]
 r[path]=info
out=Path(os.environ["CLOUD_TASK_ARTIFACTS"]); out.mkdir(parents=True,exist_ok=True)
(out/"page-style-and-target-hash-audit.json").write_text(json.dumps({"status":"success","handler_version":h.get("capabilities",{}).get("handler",{}).get("version"),"site_files_api_reachable":True,"credentials_emitted":False,"database_modified":False,"files":r},ensure_ascii=False,indent=2),encoding="utf-8")
print("PAGE_STYLE_AUDIT=SUCCESS")
print(json.dumps(r,ensure_ascii=False,indent=2)[:30000])
