from __future__ import annotations
import os,sys,json,re,hashlib
from pathlib import Path
sys.path.insert(0,os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient
from playwright.sync_api import sync_playwright
api=SiteFilesApiClient.from_environment()
inventory=api.walk_all("",limit=500,max_depth=8,max_entries=30000,include_hidden=False)
files=sorted(str(x.get("path","")) for x in inventory if isinstance(x,dict) and str(x.get("type",x.get("kind",""))).lower() in {"file","f"})
css_files=[p for p in files if p.lower().endswith(".css")]
php_files=[p for p in files if p.lower().endswith(".php") and "site-page-router.php" in p.lower()]
targets=["sg-service-sidebar","sg-service-sidebar__nav","sg-service-side-category__children","sg-service-side-group__title","sg-service-side-service-list","sg-service-side-service-list a","sg-service-side-category__summary","sg-service-side-category__accordion","sg-service-sidebar__extra"]
source_results=[]
errors=[]
for path in css_files[:120]+php_files:
    try:
        raw=api.read_bytes(path)
        text=raw.decode("utf-8-sig",errors="replace")
        matches=[]
        for target in targets:
            for m in list(re.finditer(re.escape(target),text,re.IGNORECASE))[:8]:
                start=max(0,m.start()-650)
                end=min(len(text),m.start()+1500)
                matches.append({"target":target,"offset":m.start(),"line":text.count("\n",0,m.start())+1,"context":text[start:end]})
        if matches:
            source_results.append({"path":path,"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest(),"matches":matches})
    except Exception as e:
        errors.append({"path":path,"error":repr(e)[:200]})
browser={}
with sync_playwright() as p:
    b=p.chromium.launch(channel="msedge",headless=True)
    page=b.new_page(viewport={"width":1440,"height":1100})
    page.goto("https://stroy-garant1.ru/uslugi/landshaftnyy-dizayn/proektirovanie-landshafta/topograficheskaya-syomka/?sidebar-css-audit=20261206",wait_until="domcontentloaded",timeout=60000)
    page.wait_for_timeout(500)
    browser=page.evaluate("""() => ({
      stylesheets:Array.from(document.styleSheets).map(s=>s.href||'inline'),
      inlineStyleCount:document.querySelectorAll('style').length,
      links:Array.from(document.querySelectorAll('link[rel=stylesheet]')).map(x=>x.href),
      sidebar: (()=>{const s=document.querySelector('.sg-service-sidebar');if(!s)return null;return {
       className:s.className, parent:s.parentElement?.className,
       parentBox:(()=>{const r=s.parentElement.getBoundingClientRect();return {x:r.x,width:r.width}})(),
       rules:Array.from(s.querySelectorAll('.sg-service-side-service-list')).slice(0,2).map(u=>({class:u.className,style:getComputedStyle(u).cssText,margin:getComputedStyle(u).margin,padding:getComputedStyle(u).padding,grid:getComputedStyle(u).gridTemplateColumns,box:(()=>{const r=u.getBoundingClientRect();return {x:r.x,width:r.width}})()}))
      }})()
    })""")
    b.close()
report={"status":"source_audit","file_count":len(files),"css_file_count":len(css_files),"css_files":css_files,
        "php_router_files":php_files,"source_results":source_results,"errors":errors,"browser":browser}
out=Path(os.environ["CLOUD_TASK_ARTIFACTS"]);out.mkdir(parents=True,exist_ok=True)
(out/"sidebar-css-source-audit.json").write_text(json.dumps(report,ensure_ascii=True,indent=2),encoding="utf-8")
print(json.dumps({"status":report["status"],"file_count":len(files),"css_file_count":len(css_files),"css_files":css_files,
 "sources":[{"path":x["path"],"bytes":x["bytes"],"targets":sorted(set(m["target"] for m in x["matches"])),
 "matches":[{"target":m["target"],"line":m["line"],"context":m["context"]} for m in x["matches"][:24]]} for x in source_results],
 "errors":errors,"browser":browser},ensure_ascii=True,indent=2))
