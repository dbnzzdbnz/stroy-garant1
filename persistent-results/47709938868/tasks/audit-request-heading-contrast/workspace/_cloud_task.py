from __future__ import annotations
import os,sys,json,re,hashlib
from pathlib import Path
sys.path.insert(0,os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient
from playwright.sync_api import sync_playwright

SITE="https://stroy-garant1.ru"
URLS=[
 SITE+"/uslugi/landshaftnye-raboty/obustroystvo-gazona/ukhod-za-gazonom/",
 SITE+"/uslugi/landshaftnye-raboty/obustroystvo-gazona/ukladka-rulonnogo-gazona/",
 SITE+"/uslugi/landshaftnye-raboty/vspashka-zemli-na-dachnom-uchastke/vspashka-zemli-mini-traktorom/",
 SITE+"/uslugi/inzhenernye-kommunikatsii/avtomaticheskiy-poliv/montazh-sistemy-avtopoliva/"
]
api=SiteFilesApiClient.from_environment()
handler=api.handler_capabilities()
ping=api.ping()
cap=api.capabilities(refresh=True)
features=cap.get("features",{}) if isinstance(cap,dict) else {}
if not isinstance(features,dict):features={}
if not isinstance(ping,dict):
 raise RuntimeError("Read-only Site Handler ping did not return a valid response.")
css=api.read_bytes("css/service-pages.css")
css_text=css.decode("utf-8-sig")
rules=[]
for m in re.finditer(r"(?is)([^{}]*sg-service-request[^{}]*h2[^{}]*)\{([^{}]*)\}",css_text):
 rules.append({"selector":m.group(1).strip()[-400:],"declarations":m.group(2).strip()[:1500]})
for m in re.finditer(r"(?is)([^{}]*sg-service-request__visual-copy[^{}]*)\{([^{}]*)\}",css_text):
 rules.append({"selector":m.group(1).strip()[-400:],"declarations":m.group(2).strip()[:1500]})
handler_caps=handler.get("capabilities",{}) if isinstance(handler,dict) else {}
handler_meta=handler_caps.get("handler",{}) if isinstance(handler_caps,dict) else {}
report={
 "status":"running",
 "site":SITE,
 "preflight":{
  "handler_version":handler_meta.get("version") if isinstance(handler_meta,dict) else None,
  "site_files_api_reachable":True,
  "features":sorted(k for k,v in features.items() if v is True),
  "credentials_emitted":False,
  "database_modified":False,
  "site_files_modified":False
 },
 "css":{"path":"css/service-pages.css","bytes":len(css),"sha256":hashlib.sha256(css).hexdigest(),"matching_rules":rules},
 "pages":[],
 "errors":[]
}
with sync_playwright() as p:
 browser=p.chromium.launch(channel="msedge",headless=True)
 for name,url,width,height,mobile in [
  ("target_desktop",URLS[0],1440,1000,False),
  ("target_mobile",URLS[0],390,844,True),
  ("roll_lawn",URLS[1],1440,1000,False),
  ("mini_tractor",URLS[2],1440,1000,False),
  ("auto_irrigation",URLS[3],1440,1000,False)
 ]:
  try:
   page=browser.new_page(viewport={"width":width,"height":height},is_mobile=mobile,has_touch=mobile)
   response=page.goto(url,wait_until="domcontentloaded",timeout=45000)
   if response is None:raise RuntimeError("No navigation response")
   page.wait_for_timeout(900)
   values=page.evaluate("""() => {
    const h=document.querySelector('.sg-service-request__visual-copy h2');
    const req=document.querySelector('.sg-service-request');
    const box=e=>{if(!e)return null;const r=e.getBoundingClientRect();return {x:Math.round(r.x),y:Math.round(r.y+scrollY),width:Math.round(r.width),height:Math.round(r.height)}};
    if(!h)return {exists:false,requestCount:document.querySelectorAll('.sg-service-request').length};
    const s=getComputedStyle(h),p=h.parentElement,ps=getComputedStyle(p),bg=getComputedStyle(p.parentElement);
    const matching=[];
    for(const sheet of Array.from(document.styleSheets)){
      try{for(const rule of Array.from(sheet.cssRules||[])){
       if(rule.type===1 && /sg-service-request/.test(rule.selectorText) && /h2/.test(rule.selectorText))
        matching.push({sheet:sheet.href||"inline",selector:rule.selectorText,cssText:rule.style.cssText});
      }}catch(e){}
    }
    return {
     exists:true,text:(h.innerText||"").trim(),requestCount:document.querySelectorAll('.sg-service-request').length,
     request:box(req),heading:box(h),headingStyle:{color:s.color,textShadow:s.textShadow,fontSize:s.fontSize,fontWeight:s.fontWeight,lineHeight:s.lineHeight,opacity:s.opacity,webkitTextFillColor:s.webkitTextFillColor},
     headingParent:{className:p.className,color:ps.color,backgroundColor:ps.backgroundColor,backgroundImage:ps.backgroundImage},
     visualPanel:{className:p.parentElement.className,backgroundColor:bg.backgroundColor,backgroundImage:bg.backgroundImage},
     matchingRules:matching,
     horizontalOverflow:document.documentElement.scrollWidth>document.documentElement.clientWidth
    };
   }""")
   entry={"name":name,"url":url,"http":response.status,"metrics":values}
   if name.startswith("target_"):
    shot=Path(os.environ["CLOUD_TASK_ARTIFACTS"])/(name+".png")
    page.screenshot(path=str(shot),full_page=True)
    entry["screenshot"]=shot.name
   report["pages"].append(entry)
   page.close()
  except Exception as exc:
   report["errors"].append({"name":name,"url":url,"error":repr(exc)[:400]})
 browser.close()
report["status"]="success" if not report["errors"] and len(report["pages"])==5 and all(x["http"]==200 for x in report["pages"]) else "failed"
out=Path(os.environ["CLOUD_TASK_ARTIFACTS"]);out.mkdir(parents=True,exist_ok=True)
(out/"request-heading-contrast-audit.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
print(json.dumps(report,ensure_ascii=False,indent=2))
if report["status"]!="success":raise SystemExit(1)
