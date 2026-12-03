from __future__ import annotations
import os,sys,json,re,hashlib
from pathlib import Path
sys.path.insert(0,os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient
from playwright.sync_api import sync_playwright

out=Path(os.environ["CLOUD_TASK_ARTIFACTS"]);out.mkdir(parents=True,exist_ok=True)
api=SiteFilesApiClient.from_environment()
raw=api.read_bytes("service-pages.json")
registry=json.loads(raw.decode("utf-8-sig"))
groups_wanted={"vspashka-zemli-na-dachnom-uchastke","posadka-rasteniy"}
targets=[]
for cat in registry.get("categories",[]):
 for group in cat.get("groups",[]):
  if group.get("slug") in groups_wanted:
   if group.get("url"):targets.append({"kind":"group","slug":group["slug"],"title":group.get("title"),"url":"https://stroy-garant1.ru"+group["url"]})
   for svc in group.get("services",[]):
    if svc.get("url"):targets.append({"kind":"service","slug":svc["slug"],"title":svc.get("title"),"url":"https://stroy-garant1.ru"+svc["url"]})
rows=[]
with sync_playwright() as p:
 browser=p.chromium.launch(channel="chrome",headless=True)
 page=browser.new_page(viewport={"width":1440,"height":1000})
 for item in targets:
  r=dict(item)
  try:
   response=page.goto(item["url"],wait_until="domcontentloaded",timeout=60000)
   try:page.wait_for_load_state("networkidle",timeout=12000)
   except Exception:pass
   dom=page.evaluate("""() => {
    const main=document.querySelector('main')||document.body;
    const tx=(main.innerText||'').trim();
    return {
     title:document.title,
     robots:document.querySelector('meta[name=robots]')?.content||null,
     canonical:document.querySelector('link[rel=canonical]')?.href||null,
     h1:Array.from(main.querySelectorAll('h1')).map(x=>x.innerText.trim()),
     h2:Array.from(main.querySelectorAll('h2')).map(x=>x.innerText.trim()),
     h3_count:main.querySelectorAll('h3').length,
     faq_count:main.querySelectorAll('details').length,
     image_count:main.querySelectorAll('img').length,
     image_alts:Array.from(main.querySelectorAll('img')).map(x=>x.alt),
     text:tx,
     document_width:document.documentElement.scrollWidth,
     viewport_width:window.innerWidth
    };
   }""")
   tx=dom.pop("text")
   wc=len(re.findall(r"[\wЁё-]+",tx,re.UNICODE))
   low=tx.lower()
   dom.update({"word_count":wc,"main_chars":len(tx),"has_creation_placeholder":"страница создана и подготовлена для последующего наполнения" in low,"has_content_later_marker":"контент будет добавлен позже" in low,"has_section_preparing_marker":"раздел готовится" in low,"text_start":tx[:1000]})
   r.update({"http_status":response.status if response else None,"dom":dom})
  except Exception as e:r["error"]=type(e).__name__+":"+str(e)[:200]
  rows.append(r)
 browser.close()
report={"status":"success","mode":"read_only_chrome_main_dom_audit","registry_sha256":hashlib.sha256(raw).hexdigest(),"targets":rows,"site_files_modified":[],"database_modified":False,"sitemap_modified":False}
(out/"remaining-landscaping-main-dom-audit.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
lines=["# Read-only Chrome DOM audit: remaining tillage and planting pages",""]
for r in rows:
 d=r.get("dom",{})
 lines += [f"## {r['kind']} — {r.get('title')}",f"- URL: {r['url']}",f"- HTTP: {r.get('http_status')}",f"- Words in main: {d.get('word_count')}; H2: {len(d.get('h2',[]))}; FAQ: {d.get('faq_count')}; images: {d.get('image_count')}",f"- Creation placeholder: {d.get('has_creation_placeholder')}",f"- Robots: {d.get('robots')}",f"- H2: {' | '.join(d.get('h2',[]))}",""]
(out/"remaining-landscaping-main-dom-audit-summary.md").write_text("\n".join(lines),encoding="utf-8")
print("MAIN_DOM_AUDIT=SUCCESS")
print(json.dumps({"count":len(rows),"rows":[{"kind":r["kind"],"slug":r["slug"],"title":r.get("title"),"url":r["url"],"http":r.get("http_status"),"words":r.get("dom",{}).get("word_count"),"h2":len(r.get("dom",{}).get("h2",[])),"faq":r.get("dom",{}).get("faq_count"),"images":r.get("dom",{}).get("image_count"),"placeholder":r.get("dom",{}).get("has_creation_placeholder"),"error":r.get("error")} for r in rows],"site_files_modified":[],"database_modified":False,"sitemap_modified":False},ensure_ascii=False,indent=2))
