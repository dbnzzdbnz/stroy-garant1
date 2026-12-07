from __future__ import annotations
import json, os, re, sys, hashlib, asyncio
from pathlib import Path
sys.path.insert(0, os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient
from playwright.async_api import async_playwright

api=SiteFilesApiClient.from_environment()
handler=api.handler_capabilities()
ping=api.ping()
caps=api.capabilities(refresh=True)
if not ping or not isinstance(caps.get("features"),dict):
    raise RuntimeError("Site Handler read-only ping/capabilities check failed")

def first_context(text, term, radius=2200):
    i=text.find(term)
    if i<0: return {"term":term,"found":False}
    return {"term":term,"found":True,"offset":i,"context":text[max(0,i-radius):min(len(text),i+radius)]}

php_bytes=api.read_bytes("site-page-router.php")
css_bytes=api.read_bytes("css/internal-pages.css")
php=php_bytes.decode("utf-8-sig")
css=css_bytes.decode("utf-8-sig")
root=api.list_dir("",limit=250)
data={
 "status":"success",
 "handler_version":(handler.get("capabilities",{}).get("handler",{}) or {}).get("version"),
 "files":{
  "site-page-router.php":{"bytes":len(php_bytes),"sha256":hashlib.sha256(php_bytes).hexdigest()},
  "css/internal-pages.css":{"bytes":len(css_bytes),"sha256":hashlib.sha256(css_bytes).hexdigest()}
 },
 "root_listing":root.get("items",[])[:120],
 "php_snippets":[first_context(php,t) for t in [
  "$objectVisuals = [","$demoReviewTexts = [","$visualGallery = '",
  "if ($section === 'info')","if ($slug !== 'o-kompanii')",
  "if ($slug === 'o-kompanii')","$contentMap=[","$pageBodyHtml='<div class=\"sg-service-layout\""
 ]],
 "css_snippets":[first_context(css,t,1000) for t in ["sg-demo-reviews","sg-demo-review__rating","sg-demo-review__stars"]],
 "routes":{}
}
async def main():
 async with async_playwright() as p:
  browser=await p.chromium.launch(headless=True,channel="chrome")
  page=await browser.new_page(viewport={"width":1440,"height":1200},device_scale_factor=1)
  for path in ["/uslugi/","/otzyvy/"]:
   response=await page.goto("https://stroy-garant1.ru"+path,wait_until="domcontentloaded",timeout=60000)
   await page.wait_for_timeout(1200)
   data["routes"][path]={
    "http":response.status if response else None,
    "title":await page.title(),
    "h1":await page.locator("h1").all_text_contents(),
    "body_text":(await page.locator("body").inner_text())[:5500],
    "review_nodes":await page.locator(".sg-demo-review").count(),
    "review_section_nodes":await page.locator(".sg-demo-reviews").count(),
    "images":await page.locator(".sg-demo-review img").count(),
    "horizontal_overflow":await page.evaluate("document.documentElement.scrollWidth > document.documentElement.clientWidth")
   }
  await browser.close()
asyncio.run(main())
out=Path(os.environ["CLOUD_TASK_ARTIFACTS"]); out.mkdir(parents=True,exist_ok=True)
(out/"reviews-move-inspection.json").write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding="utf-8")
print("REVIEWS_MOVE_INSPECTION=SUCCESS")
print(json.dumps({"files":data["files"],"root_listing_count":len(data["root_listing"]),"routes":{k:{kk:vv for kk,vv in v.items() if kk!="body_text"} for k,v in data["routes"].items()},"php_snippets":data["php_snippets"]},ensure_ascii=False,indent=2))
