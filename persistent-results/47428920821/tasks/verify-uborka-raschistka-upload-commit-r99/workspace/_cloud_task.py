from __future__ import annotations
import os,sys,json,hashlib,re,subprocess
from pathlib import Path
from urllib.parse import urljoin
sys.path.insert(0,os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient
from playwright.sync_api import sync_playwright

OUT=Path(os.environ["CLOUD_TASK_ARTIFACTS"])
OUT.mkdir(parents=True,exist_ok=True)
BASE="https://stroy-garant1.ru"
api=SiteFilesApiClient.from_environment()
raw=api.read_bytes("site-page-router.php")
router_hash=hashlib.sha256(raw).hexdigest()
source=raw.decode("utf-8-sig")
candidate=OUT/"site-page-router-read-only-copy.php"
candidate.write_bytes(raw)
lint=subprocess.run(["php","-l",str(candidate)],capture_output=True,text=True,timeout=90)
report={
 "status":"running",
 "mode":"read_only_router_and_page_verification",
 "router_sha256":router_hash,
 "router_bytes":len(raw),
 "router_contains_category_slug": "uborka-i-raschistka" in source,
 "router_contains_category_exact_url": "/uslugi/uborka-i-raschistka/" in source,
 "router_contains_child_service_slug": "udalenie-derevev" in source,
 "php_lint":{"exit_code":lint.returncode,"stdout":lint.stdout.strip(),"stderr":lint.stderr.strip()},
 "pages":[],
 "site_files_modified":[],
 "database_modified":False,
 "sitemap_modified":False
}
with sync_playwright() as p:
 browser=p.chromium.launch(channel="chrome",headless=True)
 page=browser.new_page(viewport={"width":1365,"height":900})
 for url in [
   BASE+"/uslugi/uborka-i-raschistka/",
   BASE+"/uslugi/uborka-i-raschistka/udalenie-derevev/"
 ]:
  row={"url":url}
  try:
   response=page.goto(url,wait_until="domcontentloaded",timeout=60000)
   page.wait_for_load_state("networkidle",timeout=30000)
   data=page.evaluate("""() => {
     const main=document.querySelector('main')||document.body;
     const text=(main.innerText||'').trim();
     const lower=text.toLowerCase();
     return {
       title:document.title,
       canonical:document.querySelector('link[rel="canonical"]')?.href||null,
       robots:document.querySelector('meta[name="robots"]')?.content||null,
       h1:Array.from(main.querySelectorAll('h1')).map(e=>e.innerText.trim()),
       h2_count:main.querySelectorAll('h2').length,
       faq_count:main.querySelectorAll('details').length,
       image_count:main.querySelectorAll('img,picture,source,video,canvas').length,
       words:(text.match(/[\\p{L}\\p{N}]+/gu)||[]).length,
       placeholder_creation:lower.includes('страница создана и подготовлена для последующего наполнения'),
       placeholder_development:lower.includes('раздел готовится')||lower.includes('страница находится в разработке')||lower.includes('контент будет добавлен позже'),
       viewport_width:window.innerWidth,
       document_width:document.documentElement.scrollWidth
     };
   }""")
   row["http_status"]=response.status if response else None
   row.update(data)
   page.set_viewport_size({"width":390,"height":844})
   page.reload(wait_until="domcontentloaded",timeout=60000)
   page.wait_for_load_state("networkidle",timeout=30000)
   row["mobile"]=page.evaluate("""() => ({
     viewport_width:window.innerWidth,
     document_width:document.documentElement.scrollWidth,
     horizontal_overflow:document.documentElement.scrollWidth>window.innerWidth+1
   })""")
   page.set_viewport_size({"width":1365,"height":900})
  except Exception as e:
   row["error"]=type(e).__name__+": "+str(e)
  report["pages"].append(row)
 browser.close()
report["status"]="success" if lint.returncode==0 and all(x.get("http_status")==200 and len(x.get("h1",[]))==1 and x.get("canonical")==x["url"] and x.get("mobile",{}).get("horizontal_overflow") is False for x in report["pages"]) else "failed"
(OUT/"uborka-i-raschistka-router-state-verification.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
print(json.dumps(report,ensure_ascii=False,indent=2))
if report["status"]!="success":
 raise RuntimeError("Read-only verification found an issue; inspect report before further changes.")
