from __future__ import annotations
import os, sys, json, re, hashlib, urllib.request, xml.etree.ElementTree as ET
from pathlib import Path
sys.path.insert(0, os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient
from playwright.sync_api import sync_playwright

api=SiteFilesApiClient.from_environment()
targets={
 "site-page-router.php":["Дорожки из щебня","Что входит в подраздел","M20 7 10 17l-5-5","sg-lead","sg-service-main","sg-service-page-intro","sg-service-sidebar--info"],
 "site-header.php":["sg-callback-form","data-sg-mail-form","sg-lead","service-pages.css","internal-pages.css"],
 "css/service-pages.css":["details>summary","details summary","summary::after","sg-svg","sg-service-main","sg-lead"],
 "css/internal-pages.css":["sg-lead","details>summary","details summary","::after","sg-callback-form"],
 "js/contact-ui.js":["data-sg-mail-form","page_url","FormData","sg-callback-form","personal_data_consent"],
 "js/main.js":["data-sg-mail-form","page_url","sg-callback-form"],
 "form-handler.php":["form_name","personal_data_consent","page_url"]
}
source={}
for path,needles in targets.items():
 try:
  raw=api.read_bytes(path); txt=raw.decode("utf-8-sig",errors="replace")
  results=[]
  for needle in needles:
   start=0; count=0
   while count<10:
    ix=txt.lower().find(needle.lower(),start)
    if ix<0: break
    a=max(0,ix-900); b=min(len(txt),ix+2200)
    results.append({"needle":needle,"offset":ix,"context":txt[a:b]})
    start=ix+len(needle); count+=1
  source[path]={"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest(),"results":results}
 except Exception as e:
  source[path]={"error":repr(e)[:300]}

# Resolve the exact page mentioned by the user from sitemap URLs and inspect it.
sitemap_data={"urls":[],"pages":[],"errors":[]}
try:
 with urllib.request.urlopen("https://stroy-garant1.ru/sitemap.xml",timeout=30) as resp:
  xml=ET.fromstring(resp.read())
 locs=[x.text.strip() for x in xml.iter() if x.tag.lower().endswith("loc") and x.text]
 sitemap_data["urls"]=locs
 candidates=[u for u in locs if any(t in u.lower() for t in ("doroz","doro","pokryt","landshaft","blagoust"))]
 sitemap_data["candidates"]=candidates[:100]
 with sync_playwright() as p:
  browser=p.chromium.launch(channel="msedge",headless=True)
  for url in candidates[:50]:
   page=browser.new_page(viewport={"width":1365,"height":950})
   try:
    resp=page.goto(url,wait_until="domcontentloaded",timeout=25000)
    if not resp or resp.status!=200: continue
    body=page.locator("body").inner_text(timeout=5000)
    if "Дорожки из щебня" in body or "Дорожки и покрытия" in body:
     data={"url":url,"http":resp.status,"title":page.title(),
       "matched_texts":[s for s in ("Что входит в подраздел «Дорожки и покрытия»?","Дорожки из щебня","Дорожки из спилов дерева") if s in body],
       "details":page.locator("main details, .sg-service-main details").evaluate_all("""els=>els.map(e=>({html:e.outerHTML.slice(0,1800),classes:e.className,summary:e.querySelector('summary')?.innerText}))"""),
       "summary_svg":page.locator("main details summary, .sg-service-main details summary").evaluate_all("""els=>els.map(e=>({text:e.innerText,html:e.innerHTML.slice(0,1000),after:getComputedStyle(e,'::after').content,before:getComputedStyle(e,'::before').content,svg:e.querySelectorAll('svg').length}))"""),
       "content_outline":page.locator("main h1,main h2,main h3,.sg-service-main h1,.sg-service-main h2,.sg-service-main h3").evaluate_all("els=>els.map(e=>({tag:e.tagName,text:e.innerText.trim().slice(0,140)})).slice(0,35)")}
     sitemap_data["pages"].append(data)
   except Exception as e: sitemap_data["errors"].append({"url":url,"error":repr(e)[:140]})
   finally: page.close()
  browser.close()
except Exception as e:
 sitemap_data["errors"].append({"sitemap":"https://stroy-garant1.ru/sitemap.xml","error":repr(e)[:300]})

out={"status":"detailed_service_template_audit","site":"stroy-garant1.ru","source":source,"sitemap":sitemap_data}
adir=Path(os.environ["CLOUD_TASK_ARTIFACTS"]);adir.mkdir(parents=True,exist_ok=True)
(adir/"detailed-service-template-audit.json").write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding="utf-8")
print(json.dumps(out,ensure_ascii=False,indent=2))
if not any(k in source for k in ("site-page-router.php","css/service-pages.css")):
 raise SystemExit("Required service page sources were not read.")
