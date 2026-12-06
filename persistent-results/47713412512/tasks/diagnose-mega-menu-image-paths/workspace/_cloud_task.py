from __future__ import annotations
import json, os, re, sys
from pathlib import Path
sys.path.insert(0,os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient
from playwright.sync_api import sync_playwright

api=SiteFilesApiClient.from_environment()
h=api.handler_capabilities(); p=api.ping(); c=api.capabilities(refresh=True)
if not isinstance(p,dict) or not isinstance(c,dict): raise RuntimeError("Preflight failed")
features=c.get("features",{}) if isinstance(c,dict) else {}
db={"configured":isinstance(features,dict) and features.get("database") is True,"checked":False,"connected":None}
if db["configured"]:
 d=api.db_ping(); db.update({"checked":True,"connected":d.get("connected") is True})

header=api.read_bytes("site-header.php").decode("utf-8-sig",errors="replace")
srcs=re.findall(r'<img\b[^>]*class=["\'][^"\']*["\'][^>]*>',header,re.I)
menu_img_tags=re.findall(r'<img\b[^>]*>',header,re.I)
menu_img_tags=[t for t in menu_img_tags if "urban-service-parent-" in t]
header_occurrences=[]
for m in re.finditer(r'mega-menu__photo-card',header):
 start=max(0,m.start()-900); end=min(len(header),m.start()+1600)
 snippet=header[start:end]
 if snippet not in header_occurrences: header_occurrences.append(snippet)
asset_paths=sorted(set(re.findall(r'(?:src|href)=["\'](assets/[^"\']*urban-service-parent-[^"\']+)["\']',header,re.I)))
root_files=api.list_dir("",limit=500,cursor=0)
root_names=[x.get("name") for x in root_files.get("items",[]) if isinstance(x,dict)]
asset_checks=[]
for rel in asset_paths:
 pth=rel.replace("\\","/")
 try:
  st=api.stat(pth); asset_checks.append({"path":pth,"exists":True,"size":st.get("size")})
 except Exception as e:
  asset_checks.append({"path":pth,"exists":False,"error":type(e).__name__+":"+str(e)[:160]})

pages=["https://stroy-garant1.ru/","https://stroy-garant1.ru/uslugi/","https://stroy-garant1.ru/o-kompanii/",
       "https://stroy-garant1.ru/uslugi/landshaftnyy-dizayn/"]
browser_result={}
network_errors=[]
with sync_playwright() as pw:
 b=pw.chromium.launch(channel="chrome",headless=True)
 for url in pages:
  ctx=b.new_context(viewport={"width":1440,"height":1000})
  pg=ctx.new_page()
  responses={}
  pg.on("response",lambda r: responses.update({r.url:{"status":r.status,"ok":r.ok}}) if "urban-service-parent-" in r.url else None)
  rec={"url":url,"status":None,"mega_menus":[],"cards":[],"triggers":[],"tab_clicks":[],"errors":[]}
  try:
   res=pg.goto(url,wait_until="domcontentloaded",timeout=30000); rec["status"]=res.status if res else None
   pg.wait_for_timeout(1600)
   rec["triggers"]=pg.locator("header button, header a, nav button, nav a").evaluate_all(
    """els=>els.map(e=>({tag:e.tagName,text:(e.innerText||'').trim().slice(0,100),cls:typeof e.className==='string'?e.className:'',
       id:e.id,aria:e.getAttribute('aria-haspopup'),expanded:e.getAttribute('aria-expanded'),controls:e.getAttribute('aria-controls'),
       data:Object.fromEntries(Array.from(e.attributes).filter(a=>a.name.startsWith('data-')).map(a=>[a.name,a.value])),
       hasMenu:!!e.closest('li')?.querySelector('.mega-menu, .mega-menu__layout')})).filter(x=>x.text||x.data&&Object.keys(x.data).length).slice(0,100)"""
   )
   rec["mega_menus"]=pg.locator(".mega-menu__layout").evaluate_all(
    """els=>els.map(e=>({cls:e.className,display:getComputedStyle(e).display,visibility:getComputedStyle(e).visibility,
      opacity:getComputedStyle(e).opacity,width:e.getBoundingClientRect().width,height:e.getBoundingClientRect().height,
      parentCls:e.parentElement?.className,parentDisplay:e.parentElement?getComputedStyle(e.parentElement).display:null,
      activeTabs:e.querySelectorAll('[data-mega-tab][aria-selected=true]').length,
      tabs:Array.from(e.querySelectorAll('[data-mega-tab]')).map(t=>({text:(t.innerText||'').trim(),id:t.id,attr:t.getAttribute('data-mega-tab')})),
      activePanels:e.querySelectorAll('.mega-menu__panel.is-active').length}))"""
   )
   rec["cards"]=pg.locator(".mega-menu__photo-card").evaluate_all(
    """els=>els.map(e=>{let i=e.querySelector('img'),s=getComputedStyle(e),is=i?getComputedStyle(i):null;
      return {href:e.getAttribute('href'),cardCls:e.className,display:s.display,visibility:s.visibility,opacity:s.opacity,
       width:e.getBoundingClientRect().width,height:e.getBoundingClientRect().height,
       img:i?{attr:i.getAttribute('src'),currentSrc:i.currentSrc,naturalWidth:i.naturalWidth,naturalHeight:i.naturalHeight,
       complete:i.complete,loading:i.loading,visibility:is.visibility,display:is.display,opacity:is.opacity}:null}})"""
   )
   # Click the visible services menu trigger, then activate first category tab if the desktop nav offers one.
   try:
    # First try elements with an explicit mega-menu control.
    triggers=pg.locator("header [data-mega-open], header [data-menu-toggle], header [aria-controls*='mega'], header button")
    n=min(triggers.count(),40)
    for i in range(n):
     el=triggers.nth(i)
     try:
      txt=(el.inner_text(timeout=200) or "").strip().lower()
      if any(s in txt for s in ("услуги","каталог","направления")):
       el.hover(timeout=1000); pg.wait_for_timeout(300)
       rec["tab_clicks"].append({"trigger_text":txt,"action":"hover","count":pg.locator(".mega-menu__photo-card").count()})
       break
     except Exception: pass
   except Exception as e: rec["errors"].append("trigger scan "+str(e)[:150])
   try:
    first=pg.locator(".mega-menu__layout:not(.sg-mobile-mega-layout) [data-mega-tab]").first
    if first.count():
     first.click(timeout=1000,force=True); pg.wait_for_timeout(400)
     rec["tab_clicks"].append({"action":"click_first_tab","tab":first.inner_text(timeout=200)})
   except Exception as e: rec["errors"].append("tab click "+type(e).__name__+":"+str(e)[:150])
   rec["cards_after_interaction"]=pg.locator(".mega-menu__photo-card").evaluate_all(
    """els=>els.map(e=>{let i=e.querySelector('img'),s=getComputedStyle(e);return {href:e.getAttribute('href'),visibility:s.visibility,display:s.display,
    width:e.getBoundingClientRect().width,height:e.getBoundingClientRect().height,img:i?{src:i.currentSrc||i.src,naturalWidth:i.naturalWidth,
    naturalHeight:i.naturalHeight,complete:i.complete,visibility:getComputedStyle(i).visibility}:null}})"""
   )
  except Exception as e:
   rec["errors"].append(type(e).__name__+":"+str(e)[:250])
  rec["image_responses"]=responses
  browser_result[url]=rec
  ctx.close()
 b.close()
report={"status":"success","preflight":{"handler_version":h.get("capabilities",{}).get("handler",{}).get("version"),"site_files_api_reachable":True,
 "credentials_emitted":False,"database":db,"site_files_modified":False,"database_modified":False},
 "source":{"mega_menu_image_tags":menu_img_tags,"asset_paths":asset_paths,"asset_checks":asset_checks,
 "header_snippets":header_occurrences[:6],"mega_card_count_in_header":header.count("mega-menu__photo-card")},
 "root_listing":root_names,"browser":browser_result}
out=Path(os.environ["CLOUD_TASK_ARTIFACTS"]); out.mkdir(parents=True,exist_ok=True)
(out/"mega-menu-path-diagnostic.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
print("MEGA_MENU_DIAGNOSTIC=SUCCESS")
print(json.dumps(report,ensure_ascii=False,indent=2)[:50000])
