from __future__ import annotations
import os,sys,json,hashlib,datetime,re,traceback
from pathlib import Path
sys.path.insert(0,os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient
from playwright.sync_api import sync_playwright

SITE="https://stroy-garant1.ru"
TARGET=SITE+"/uslugi/landshaftnye-raboty/obustroystvo-gazona/ukhod-za-gazonom/"
PAGES=[
 ("target_desktop",TARGET,1440,1000,False),
 ("target_mobile",TARGET,390,844,True),
 ("roll_lawn",SITE+"/uslugi/landshaftnye-raboty/obustroystvo-gazona/ukladka-rulonnogo-gazona/",1440,1000,False),
 ("mini_tractor",SITE+"/uslugi/landshaftnye-raboty/vspashka-zemli-na-dachnom-uchastke/vspashka-zemli-mini-traktorom/",1440,1000,False),
 ("auto_irrigation",SITE+"/uslugi/inzhenernye-kommunikatsii/avtomaticheskiy-poliv/montazh-sistemy-avtopoliva/",1440,1000,False),
]
CSS_PATH="css/service-pages.css"
HEADER_PATH="site-header.php"
EXPECTED_CSS_SHA="0c032d8dfd20c060dabbdf5117ad4d40202ff636eab6d9268c6d50e6e6ebec34"
MARKER="SG_REQUEST_VISUAL_HEADING_CONTRAST_20261207"
NEW_CACHE="20261207-request-heading-contrast1"

def sha(raw:bytes)->str:
 return hashlib.sha256(raw).hexdigest()

api=SiteFilesApiClient.from_environment()
# Read-only site connection preflight; stop before any writes when unavailable.
handler=api.handler_capabilities()
ping=api.ping()
cap=api.capabilities(refresh=True)
features=cap.get("features",{}) if isinstance(cap,dict) else {}
if not isinstance(features,dict):features={}
if not isinstance(ping,dict):
 raise RuntimeError("Read-only Site Handler preflight failed: ping was not successful.")
handler_caps=handler.get("capabilities",{}) if isinstance(handler,dict) else {}
handler_meta=handler_caps.get("handler",{}) if isinstance(handler_caps,dict) else {}
preflight={
 "handler_version":handler_meta.get("version") if isinstance(handler_meta,dict) else None,
 "site_files_api_reachable":True,
 "available_features":sorted(k for k,v in features.items() if v is True),
 "credentials_emitted":False,
 "database_modified":False,
 "site_files_modified_before_task":False,
}

css_old=api.read_bytes(CSS_PATH)
header_old=api.read_bytes(HEADER_PATH)
if sha(css_old)!=EXPECTED_CSS_SHA:
 raise RuntimeError("Live CSS changed since the audit; refusing to overwrite the changed file.")
header_text=header_old.decode("utf-8-sig")
if MARKER.encode("ascii") in css_old:
 raise RuntimeError("Contrast marker already exists; refusing to duplicate the global rule.")
refs=re.findall(r"service-pages\.css\?v=[A-Za-z0-9._-]+",header_text)
if len(refs)!=1:
 raise RuntimeError("Expected exactly one stylesheet cache-busting reference in site-header.php; found "+str(len(refs)))
old_ref=refs[0]
if "20261207-gallery1" not in old_ref:
 raise RuntimeError("Unexpected stylesheet cache version; refusing to update an unrecognized header.")
new_ref="service-pages.css?v="+NEW_CACHE
header_new=header_text.replace(old_ref,new_ref,1).encode("utf-8")

css_rule=r"""
/* SG_REQUEST_VISUAL_HEADING_CONTRAST_20261207 */
/* Keep the request-panel hero heading legible on every service-page template. */
.sg-service-main .sg-service-request .sg-service-request__visual-copy h2 {
  color: #fff !important;
  -webkit-text-fill-color: #fff !important;
  text-shadow: 0 2px 8px rgba(0, 0, 0, .38) !important;
}
"""
css_new=css_old.rstrip()+b"\n\n"+css_rule.strip().encode("utf-8")+b"\n"
report={
 "status":"preparing",
 "site":SITE,
 "preflight":preflight,
 "selector":".sg-service-main .sg-service-request .sg-service-request__visual-copy h2",
 "style":{"color":"#fff !important","-webkit-text-fill-color":"#fff !important","text-shadow":"0 2px 8px rgba(0, 0, 0, .38) !important"},
 "old_css_sha256":sha(css_old),
 "old_header_sha256":sha(header_old),
 "new_css_sha256":sha(css_new),
 "new_header_sha256":sha(header_new),
 "old_cache_reference":old_ref,
 "new_cache_reference":new_ref,
 "backups":{},
 "changed_files":[],
 "browser":[],
 "browser_errors":[],
 "database_modified":False,
 "sitemap_modified":False,
 "failures":[],
}
stamp=datetime.datetime.utcnow().strftime("%Y%m%d_%H%M%S")
backups={
 CSS_PATH:f"private-backups/css_service-pages.css.{stamp}.{sha(css_old)[:10]}.bak",
 HEADER_PATH:f"private-backups/site-header.php.{stamp}.{sha(header_old)[:10]}.bak",
}
changed=[]

def rollback():
 out=[]
 for path,old in [(HEADER_PATH,header_old),(CSS_PATH,css_old)]:
  if path not in changed:continue
  try:
   api.write_bytes(path,old,create_parents=True)
   rb=api.read_bytes(path)
   out.append({"path":path,"restored":rb==old,"sha256":sha(rb)})
  except Exception as exc:
   out.append({"path":path,"restored":False,"error":repr(exc)[:300]})
 return out

try:
 # Save and read-verify each pre-change backup before writing.
 for path,backup_path in backups.items():
  copy_result=api.copy(path,backup_path,create_parents=True)
  backup_bytes=api.read_bytes(backup_path)
  expected=css_old if path==CSS_PATH else header_old
  if backup_bytes!=expected:
   raise RuntimeError("Backup read-back verification failed for "+path)
  report["backups"][path]={"path":backup_path,"sha256":sha(backup_bytes),"copy_result":copy_result}

 # Check sources again immediately before write.
 if api.read_bytes(CSS_PATH)!=css_old or api.read_bytes(HEADER_PATH)!=header_old:
  raise RuntimeError("A live source file changed after backup; refusing to write.")
 for path,data in [(CSS_PATH,css_new),(HEADER_PATH,header_new)]:
  changed.append(path)
  wr=api.write_bytes(path,data,create_parents=True)
  rb=api.read_bytes(path)
  if rb!=data:
   raise RuntimeError("Read-after-write verification failed for "+path)
  report["changed_files"].append({
   "path":path,"bytes_before":len(css_old if path==CSS_PATH else header_old),
   "bytes_after":len(rb),"sha256_after":sha(rb),"write_result":wr
  })

 # Verify final computed style on the affected page and a representative cross-section of service pages.
 js_errors=[]
 with sync_playwright() as p:
  browser=p.chromium.launch(channel="msedge",headless=True)
  for name,url,width,height,mobile in PAGES:
   page=browser.new_page(viewport={"width":width,"height":height},is_mobile=mobile,has_touch=mobile)
   page.on("pageerror",lambda e:js_errors.append(str(e)[:250]))
   response=page.goto(url,wait_until="domcontentloaded",timeout=45000)
   if response is None:raise RuntimeError(name+" returned no HTTP response.")
   page.wait_for_timeout(500)
   metrics=page.evaluate("""() => {
    const h=document.querySelector('.sg-service-request__visual-copy h2');
    const req=document.querySelectorAll('.sg-service-request');
    const box=e=>{if(!e)return null;const r=e.getBoundingClientRect();return {x:Math.round(r.x),y:Math.round(r.y+scrollY),width:Math.round(r.width),height:Math.round(r.height)}};
    if(!h)return {exists:false,requestCount:req.length};
    const s=getComputedStyle(h);
    const link=Array.from(document.querySelectorAll('link[rel="stylesheet"]')).find(e=>e.href.includes('service-pages.css'));
    return {
     exists:true,text:(h.innerText||'').trim(),requestCount:req.length,heading:box(h),
     color:s.color,textFill:s.webkitTextFillColor,textShadow:s.textShadow,
     fontSize:s.fontSize,fontWeight:s.fontWeight,
     stylesheet:link?link.href:null,
     horizontalOverflow:document.documentElement.scrollWidth>document.documentElement.clientWidth
    };
   }""")
   issues=[]
   if response.status!=200:issues.append("http_"+str(response.status))
   if not metrics.get("exists"):issues.append("heading_missing")
   if metrics.get("requestCount")!=1:issues.append("request_count_"+str(metrics.get("requestCount")))
   if metrics.get("color")!="rgb(255, 255, 255)":issues.append("heading_not_white")
   if metrics.get("textFill")!="rgb(255, 255, 255)":issues.append("text_fill_not_white")
   if metrics.get("textShadow") in (None,"none"):issues.append("heading_shadow_missing")
   if metrics.get("stylesheet") is None or NEW_CACHE not in metrics.get("stylesheet",""):issues.append("stale_stylesheet")
   if metrics.get("horizontalOverflow"):issues.append("horizontal_overflow")
   entry={"name":name,"url":url,"http":response.status,"metrics":metrics,"issues":issues}
   report["browser"].append(entry)
   if issues:report["failures"].append(entry)
   if name in ("target_desktop","target_mobile"):
    shot=Path(os.environ["CLOUD_TASK_ARTIFACTS"])/(name+"_after.png")
    page.screenshot(path=str(shot),full_page=True)
    entry["screenshot"]=shot.name
   page.close()
  browser.close()
 report["browser_errors"]=js_errors
 if js_errors:report["failures"].append({"browser_errors":js_errors})
 if len(report["browser"])!=len(PAGES):
  raise RuntimeError("Browser QA did not finish all target pages.")
 if report["failures"]:
  raise RuntimeError("Computed style QA failed: "+json.dumps(report["failures"],ensure_ascii=False)[:2000])
 report["status"]="success"
except Exception as exc:
 report["status"]="failed"
 report["error"]=repr(exc)[:1500]
 report["rollback"]=rollback()
 report["final_hashes"]={}
 for path in (CSS_PATH,HEADER_PATH):
  try:report["final_hashes"][path]=sha(api.read_bytes(path))
  except Exception:pass
 out=Path(os.environ["CLOUD_TASK_ARTIFACTS"]);out.mkdir(parents=True,exist_ok=True)
 (out/"request-heading-contrast-fix-report.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
 print(json.dumps({"status":report["status"],"error":report.get("error"),"rollback":report.get("rollback"),"failures":report.get("failures")},ensure_ascii=False,indent=2))
 raise SystemExit(1)

out=Path(os.environ["CLOUD_TASK_ARTIFACTS"]);out.mkdir(parents=True,exist_ok=True)
(out/"request-heading-contrast-fix-report.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
print(json.dumps({
 "status":report["status"],
 "site":SITE,
 "tested_pages":len(report["browser"]),
 "all_headings_white_and_shadowed":True,
 "screenshots":[x.get("screenshot") for x in report["browser"] if x.get("screenshot")],
 "changed_files":report["changed_files"],
 "backups":report["backups"],
 "database_modified":False,
 "sitemap_modified":False
},ensure_ascii=False,indent=2))
