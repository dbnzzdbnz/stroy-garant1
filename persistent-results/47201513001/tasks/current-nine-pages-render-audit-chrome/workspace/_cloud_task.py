from __future__ import annotations
import os,sys,json,hashlib
from pathlib import Path
sys.path.insert(0,os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient
from playwright.sync_api import sync_playwright

out=Path(os.environ["CLOUD_TASK_ARTIFACTS"]);out.mkdir(parents=True,exist_ok=True)
pages=[
 ("otmostka-iz-trotuarnoy-plitki","https://stroy-garant1.ru/uslugi/blagoustroystvo/otmostka-vokrug-doma/otmostka-iz-trotuarnoy-plitki/"),
 ("otmostka-vokrug-lentochnogo-fundamenta","https://stroy-garant1.ru/uslugi/blagoustroystvo/otmostka-vokrug-doma/otmostka-vokrug-lentochnogo-fundamenta/"),
 ("otmostka-vokrug-plity-fundamenta","https://stroy-garant1.ru/uslugi/blagoustroystvo/otmostka-vokrug-doma/otmostka-vokrug-plity-fundamenta/"),
 ("otmostka-vokrug-svayno-vintovogo-fundamenta","https://stroy-garant1.ru/uslugi/blagoustroystvo/otmostka-vokrug-doma/otmostka-vokrug-svayno-vintovogo-fundamenta/"),
 ("otmostka-vokrug-tsokolnogo-etazha","https://stroy-garant1.ru/uslugi/blagoustroystvo/otmostka-vokrug-doma/otmostka-vokrug-tsokolnogo-etazha/"),
 ("parkovka-iz-bu-dorozhnykh-plit","https://stroy-garant1.ru/uslugi/blagoustroystvo/parkovki-i-zaezdy/parkovka-iz-bu-dorozhnykh-plit/"),
 ("parkovka-pod-mashinu","https://stroy-garant1.ru/uslugi/blagoustroystvo/parkovki-i-zaezdy/parkovka-pod-mashinu/"),
 ("stoyanka-iz-shchebnya","https://stroy-garant1.ru/uslugi/blagoustroystvo/parkovki-i-zaezdy/stoyanka-iz-shchebnya/"),
 ("inzhenernyy-zamer","https://stroy-garant1.ru/uslugi/inzhenernyy-zamer/geodeziya-i-izmereniya/inzhenernyy-zamer/"),
]
api=SiteFilesApiClient.from_environment()
router=api.read_bytes("site-page-router.php")
source=router.decode("utf-8-sig")
vars_report={}
for term in ["$pageBodyHtml","$main","pageBodyHtml","foundation-related","service-related"]:
 positions=[];pos=0
 while True:
  i=source.find(term,pos)
  if i<0:break
  positions.append(i);pos=i+len(term)
 vars_report[term]={
  "occurrences":len(positions),
  "contexts":[{"line":source.count("\n",0,i)+1,"text":source[max(0,i-180):min(len(source),i+260)].replace("\r","")} for i in positions[:30]]
 }
results=[]
with sync_playwright() as p:
 browser=p.chromium.launch(channel="chrome",headless=True)
 page=browser.new_page(viewport={"width":1440,"height":1000},ignore_https_errors=False)
 for slug,url in pages:
  item={"slug":slug,"url":url}
  try:
   response=page.goto(url,wait_until="domcontentloaded",timeout=60000)
   try:page.wait_for_load_state("networkidle",timeout=15000)
   except Exception:pass
   item["http_status"]=response.status if response else None
   item["dom"]=page.evaluate("""() => {
    const main=document.querySelector('main')||document.body;
    const tx=(main.innerText||'').trim();
    return {
     title:document.title,
     robots:document.querySelector('meta[name=robots]')?.content||null,
     canonical:document.querySelector('link[rel=canonical]')?.href||null,
     h1:Array.from(document.querySelectorAll('h1')).map(x=>x.innerText.trim()),
     h2:Array.from(main.querySelectorAll('h2')).map(x=>x.innerText.trim()),
     h3_count:main.querySelectorAll('h3').length,
     faq_count:main.querySelectorAll('details').length,
     word_count:tx.split(/\\s+/).filter(Boolean).length,
     image_count:main.querySelectorAll('img').length,
     images:Array.from(main.querySelectorAll('img')).slice(0,8).map(x=>({src:x.getAttribute('src'),alt:x.alt,width:x.naturalWidth,height:x.naturalHeight})),
     text_start:tx.slice(0,1200),
     viewport_width:window.innerWidth,document_width:document.documentElement.scrollWidth
    };
   }""")
  except Exception as e:
   item["error"]=type(e).__name__+": "+str(e)
  results.append(item)
 browser.close()
report={
 "status":"success",
 "mode":"read_only_page_render_and_router_variable_audit",
 "router_sha256":hashlib.sha256(router).hexdigest(),
 "router_bytes":len(router),
 "router_variable_occurrences":vars_report,
 "pages":results,
 "site_files_modified":[],
 "database_modified":False,
 "sitemap_modified":False,
 "credentials_emitted":False
}
(out/"current-nine-pages-render-audit.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
summary=["# Current render audit: nine remaining pages","",f"- Router SHA-256: {report['router_sha256']}","- No website files, database or sitemap were changed.","","## Router variable references",""]
for k,v in vars_report.items():
 summary.append(f"- {k}: {v['occurrences']} occurrences")
 for c in v["contexts"][:12]:summary.append(f"  - line {c['line']}: {c['text']}")
summary += ["","## Browser results",""]
for x in results:
 d=x.get("dom",{})
 summary += [f"### {x['slug']}",f"- URL: {x['url']}",f"- HTTP: {x.get('http_status')}",f"- Title: {d.get('title')}",f"- Robots: {d.get('robots')}",f"- Words: {d.get('word_count')}; H2: {len(d.get('h2',[]))}; FAQ: {d.get('faq_count')}; images: {d.get('image_count')}",f"- H2: {' | '.join(d.get('h2',[]))}",f"- Text start: {d.get('text_start','')}",f"- Error: {x.get('error')}",""]
(out/"current-nine-pages-render-audit-summary.md").write_text("\n".join(summary),encoding="utf-8")
print("RENDER_AUDIT=SUCCESS")
print(json.dumps({"router_sha256":report["router_sha256"],"pages":[{"slug":x["slug"],"http_status":x.get("http_status"),"word_count":x.get("dom",{}).get("word_count"),"h2_count":len(x.get("dom",{}).get("h2",[])),"faq_count":x.get("dom",{}).get("faq_count"),"image_count":x.get("dom",{}).get("image_count"),"error":x.get("error")} for x in results],"variable_occurrences":{k:v["occurrences"] for k,v in vars_report.items()},"site_files_modified":[],"database_modified":False,"sitemap_modified":False}))
