from __future__ import annotations
import os, sys, json, re, html
from pathlib import Path
from urllib.parse import urljoin
sys.path.insert(0, os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient
from playwright.sync_api import sync_playwright

OUT=Path(os.environ["CLOUD_TASK_ARTIFACTS"])
OUT.mkdir(parents=True,exist_ok=True)
BASE="https://stroy-garant1.ru"
api=SiteFilesApiClient.from_environment()
registry=json.loads(api.read_bytes("service-pages.json").decode("utf-8-sig"))
router=api.read_bytes("site-page-router.php").decode("utf-8-sig",errors="replace")
target_category="snos-i-demontazh"
pages=[]
for category in registry.get("categories",[]):
    if category.get("slug") != target_category:
        continue
    for group in category.get("groups",[]):
        for service in group.get("services",[]):
            if isinstance(service.get("url"),str) and service["url"].startswith("/"):
                pages.append({
                    "slug":service.get("slug"),
                    "title_registry":service.get("title"),
                    "url":service["url"],
                    "dedicated_router_branch":("=== '"+str(service.get("slug"))+"'") in router
                })
results=[]
with sync_playwright() as p:
    browser=p.chromium.launch(channel="chrome",headless=True)
    page=browser.new_page(viewport={"width":1365,"height":900})
    for item in pages:
        entry=dict(item)
        try:
            response=page.goto(urljoin(BASE,item["url"]),wait_until="domcontentloaded",timeout=30000)
            entry["http"]=response.status if response else None
            data=page.evaluate("""() => {
              const main=document.querySelector('main') || document.body;
              const txt=(main.innerText||'').trim();
              const meta=n=>document.querySelector('meta[name="'+n+'"]')?.content||null;
              return {
                title:document.title,
                description:meta('description'),
                robots:meta('robots'),
                canonical:document.querySelector('link[rel="canonical"]')?.href||null,
                h1:Array.from(main.querySelectorAll('h1')).map(x=>x.innerText.trim()),
                h2:Array.from(main.querySelectorAll('h2')).map(x=>x.innerText.trim()),
                words:txt.split(/\\s+/).filter(Boolean).length,
                placeholder:txt.includes('Страница создана и подготовлена для последующего наполнения') || txt.includes('РАЗДЕЛ ГОТОВИТСЯ'),
                images:main.querySelectorAll('img').length,
                excerpt:txt.slice(0,220)
              };
            }""")
            entry.update(data)
        except Exception as exc:
            entry["error"]=type(exc).__name__+": "+str(exc)
        results.append(entry)
    browser.close()
report={
 "status":"success",
 "category":target_category,
 "pages_total":len(results),
 "pages_placeholder":sum(1 for x in results if x.get("placeholder")),
 "pages_contentful":sum(1 for x in results if not x.get("placeholder") and x.get("http")==200 and x.get("words",0)>100),
 "pages_http_error":sum(1 for x in results if x.get("http")!=200),
 "pages":results,
 "database_modified":False,
 "site_files_modified":False,
 "credentials_emitted":False
}
(OUT/"demolition-services-live-audit.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
print(json.dumps({k:v for k,v in report.items() if k!="pages"},ensure_ascii=False,indent=2))
for item in results:
    status="PLACEHOLDER" if item.get("placeholder") else ("CONTENT" if item.get("http")==200 and item.get("words",0)>100 else "CHECK")
    print(status+" | "+str(item.get("slug"))+" | "+str(item.get("words"))+" words | "+str(item.get("url")))
