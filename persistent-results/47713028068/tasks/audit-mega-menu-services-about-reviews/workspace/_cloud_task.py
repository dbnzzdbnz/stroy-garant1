from __future__ import annotations
import json, os, re, sys, urllib.request
from pathlib import Path
sys.path.insert(0, os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient
from playwright.sync_api import sync_playwright

api = SiteFilesApiClient.from_environment()
handler = api.handler_capabilities()
ping = api.ping()
caps = api.capabilities(refresh=True)
features = caps.get("features", {}) if isinstance(caps,dict) else {}
if not isinstance(features,dict): features={}
hm = handler.get("capabilities",{}).get("handler",{}) if isinstance(handler,dict) else {}
db={"configured":features.get("database") is True,"checked":False,"connected":None}
if db["configured"]:
    dp=api.db_ping(); db.update({"checked":True,"connected":dp.get("connected") is True})
if not isinstance(ping,dict) or not isinstance(caps,dict):
    raise RuntimeError("Site Handler preflight failed")

items=api.walk_all("",limit=500,max_depth=40,max_entries=180000,include_hidden=False)
file_index=[]
for it in items:
    if isinstance(it,dict) and it.get("type")=="file":
        file_index.append({"path":it.get("path"),"size":it.get("size",0)})
interesting=[]
for x in file_index:
    path=x["path"] or ""
    if re.search(r"(mega|menu|header|service|review|otzy|about|company|feedback|testimonial|contact-ui)",path,re.I) or path.lower().endswith((".css",".js")):
        interesting.append(x)
source_matches=[]
source_context={}
read_errors=[]
for x in interesting:
    path=x["path"]; size=x["size"] if isinstance(x["size"],int) else 0
    if not path or size>5*1024*1024: continue
    try:
        data=api.read_bytes(path)
        content=data.decode("utf-8-sig",errors="replace")
        found=[]
        for term in ("mega-menu__photo-card","service-grid","testimonial","отзыв","отзывы","review","/o-kompanii/"):
            n=content.lower().count(term.lower())
            if n: found.append({"term":term,"count":n})
        if found:
            source_matches.append({"path":path,"bytes":len(data),"matches":found})
            ctx={}
            for term in ("mega-menu__photo-card","service-grid","testimonial","отзывы"):
                idx=content.lower().find(term.lower())
                if idx>=0: ctx[term]=content[max(0,idx-900):min(len(content),idx+2600)]
            source_context[path]=ctx
    except Exception as e:
        read_errors.append({"path":path,"error":type(e).__name__+": "+str(e)[:200]})

urls={
 "home":"https://stroy-garant1.ru/",
 "services":"https://stroy-garant1.ru/uslugi/",
 "about":"https://stroy-garant1.ru/o-kompanii/",
 "reviews":"https://stroy-garant1.ru/otzyvy/",
 "reviews_alt":"https://stroy-garant1.ru/reviews/"
}
browser_data={}
screenshots=[]
console_errors=[]
with sync_playwright() as p:
    browser=p.chromium.launch(channel="chrome",headless=True)
    context=browser.new_context(viewport={"width":1440,"height":1200},device_scale_factor=1)
    page=context.new_page()
    page.on("pageerror",lambda e: console_errors.append(str(e)[:300]))
    for key,url in urls.items():
        rec={"url":url,"http":None,"title":None,"h1":[],"h2":[],"body_text":"","service_grid":None,
             "mega_cards":[],"review_candidates":[],"sections":[],"images":[],"missing_image_resources":[]}
        try:
            resp=page.goto(url,wait_until="domcontentloaded",timeout=30000)
            rec["http"]=resp.status if resp else None
            page.wait_for_timeout(1200)
            rec["title"]=page.title()
            rec["h1"]=page.locator("h1").all_text_contents()
            rec["h2"]=page.locator("h2").all_text_contents()[:40]
            rec["body_text"]=page.locator("body").inner_text()[:10000]
            rec["sections"]=page.locator("main section, main article, main .section, main .container > section").evaluate_all(
              "(els)=>els.slice(0,40).map(e=>({tag:e.tagName,cls:e.className,id:e.id,text:(e.innerText||'').trim().slice(0,250)}))")
            if key=="home":
                sg=page.locator(".service-grid")
                rec["service_grid"]=sg.first.evaluate(
                  """e=>({outerHTML:e.outerHTML.slice(0,25000),display:getComputedStyle(e).display,
                  gridTemplateColumns:getComputedStyle(e).gridTemplateColumns,children:Array.from(e.children).map(c=>({tag:c.tagName,cls:c.className,text:(c.innerText||'').trim().slice(0,180),html:c.outerHTML.slice(0,1400)}))})"""
                ) if sg.count() else None
                # Mega menu image diagnostics, including hidden dropdown content.
                rec["mega_cards"]=page.locator(".mega-menu__photo-card").evaluate_all(
                  """els=>els.map(e=>{
                    const s=getComputedStyle(e), im=e.querySelector('img'), bg=getComputedStyle(e).backgroundImage;
                    return {cls:e.className,href:e.getAttribute('href'),text:(e.innerText||'').trim(),
                      cardBackground:bg,display:s.display,visibility:s.visibility,opacity:s.opacity,
                      width:e.getBoundingClientRect().width,height:e.getBoundingClientRect().height,
                      img:im?{src:im.getAttribute('src'),dataSrc:im.getAttribute('data-src'),srcset:im.getAttribute('srcset'),
                        loading:im.loading,currentSrc:im.currentSrc,naturalWidth:im.naturalWidth,naturalHeight:im.naturalHeight,
                        display:getComputedStyle(im).display,visibility:getComputedStyle(im).visibility,opacity:getComputedStyle(im).opacity}:null}
                  })"""
                )
                rec["images"]=page.locator("img").evaluate_all(
                  """els=>els.map(i=>({src:i.getAttribute('src'),dataSrc:i.getAttribute('data-src'),alt:i.alt,
                    currentSrc:i.currentSrc,naturalWidth:i.naturalWidth,naturalHeight:i.naturalHeight,
                    loading:i.loading,complete:i.complete})).filter(x=>/mega|menu/i.test((x.src||'')+' '+(x.dataSrc||'')))"""
                )
                # Hover top-level links with mega menus so lazy images can load.
                top_links=page.locator("nav a, header a").evaluate_all(
                  """els=>els.filter(e=>e.getAttribute('aria-haspopup')==='true'||e.closest('li')?.querySelector('.mega-menu')).slice(0,25).map(e=>({text:(e.innerText||'').trim(),cls:e.className}))"""
                )
                rec["mega_top_nav"]=top_links
                for i in range(min(12,page.locator("nav a, header a").count())):
                    el=page.locator("nav a, header a").nth(i)
                    try:
                        el.hover(timeout=600)
                        page.wait_for_timeout(120)
                    except Exception: pass
                rec["mega_cards_after_hover"]=page.locator(".mega-menu__photo-card").evaluate_all(
                  """els=>els.map(e=>{const im=e.querySelector('img');return {text:(e.innerText||'').trim().slice(0,120),href:e.getAttribute('href'),
                  display:getComputedStyle(e).display,visibility:getComputedStyle(e).visibility,
                  bg:getComputedStyle(e).backgroundImage,img:im?{src:im.getAttribute('src'),dataSrc:im.getAttribute('data-src'),
                  currentSrc:im.currentSrc,naturalWidth:im.naturalWidth,naturalHeight:im.naturalHeight,complete:im.complete}:null}})"""
                )
                path=Path(os.environ["CLOUD_TASK_ARTIFACTS"])/"home-mega-menu-audit.png"
                page.screenshot(path=str(path),full_page=False); screenshots.append(path.name)
            elif key=="services":
                grid=page.locator(".service-grid")
                rec["service_grid"]=grid.first.evaluate(
                  """e=>({outerHTML:e.outerHTML.slice(0,40000),display:getComputedStyle(e).display,
                  gridTemplateColumns:getComputedStyle(e).gridTemplateColumns,children:Array.from(e.children).map(c=>({tag:c.tagName,cls:c.className,text:(c.innerText||'').trim().slice(0,180)}))})"""
                ) if grid.count() else None
                rec["review_candidates"]=page.locator("[class*=review i],[class*=testimonial i],[class*=otzyv i],[itemtype*=Review]").evaluate_all(
                  "(els)=>els.map(e=>({tag:e.tagName,cls:e.className,text:(e.innerText||'').trim().slice(0,700),html:e.outerHTML.slice(0,1000)})).slice(0,30)")
                path=Path(os.environ["CLOUD_TASK_ARTIFACTS"])/"uslugi-page-audit.png"
                page.screenshot(path=str(path),full_page=True); screenshots.append(path.name)
            elif key=="about":
                rec["review_candidates"]=page.locator("[class*=review i],[class*=testimonial i],[class*=otzyv i],[itemtype*=Review]").evaluate_all(
                  "(els)=>els.map(e=>({tag:e.tagName,cls:e.className,text:(e.innerText||'').trim().slice(0,700),html:e.outerHTML.slice(0,1000)})).slice(0,30)")
                path=Path(os.environ["CLOUD_TASK_ARTIFACTS"])/"about-page-audit.png"
                page.screenshot(path=str(path),full_page=True); screenshots.append(path.name)
            else:
                rec["review_candidates"]=page.locator("main").inner_text()[:5000] if page.locator("main").count() else ""
        except Exception as e:
            rec["error"]=type(e).__name__+": "+str(e)[:400]
        browser_data[key]=rec
    browser.close()

# List image assets with likely mega-menu and portfolio/review purposes.
image_files=[]
for x in file_index:
    path=x["path"] or ""
    if re.search(r"\.(png|jpe?g|webp|avif|gif|svg)$",path,re.I):
        if re.search(r"(mega|menu|service|otzy|review|about|company|portfolio|object|project|category|icon|landscape|gaz|track|water|tree|garden)",path,re.I):
            image_files.append(x)

report={
 "status":"success",
 "preflight":{"handler_version":hm.get("version") if isinstance(hm,dict) else None,"site_files_api_reachable":True,
 "credentials_emitted":False,"database":db,"site_files_modified":False,"database_modified":False,
 "available_features":sorted(k for k,v in features.items() if v is True)},
 "inventory":{"total_items":len(items),"total_files":len(file_index),"image_files_relevant":image_files[:300],
  "interesting_text_files":interesting[:300],"read_errors":read_errors[:50]},
 "source_matches":source_matches,"source_context":source_context,
 "browser":browser_data,"console_errors":console_errors,"screenshots":screenshots
}
out=Path(os.environ["CLOUD_TASK_ARTIFACTS"]); out.mkdir(parents=True,exist_ok=True)
(out/"site-sections-comprehensive-audit.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
for k,v in browser_data.items():
    (out/f"{k}-body.txt").write_text(v.get("body_text",""),encoding="utf-8")
print("SITE_SECTIONS_AUDIT=SUCCESS")
print(json.dumps({
 "preflight":report["preflight"],"inventory_summary":{"total_items":len(items),"total_files":len(file_index),
 "relevant_images":len(image_files),"text_files":len(interesting),"read_errors":len(read_errors)},
 "source_matches":source_matches,"source_context":source_context,
 "browser":browser_data,"console_errors":console_errors,"screenshots":screenshots
},ensure_ascii=False,indent=2)[:50000])
