from __future__ import annotations
import base64, json, os, sys
from pathlib import Path
from datetime import datetime, timezone
from urllib.parse import urljoin
sys.path.insert(0,str(Path(__file__).resolve().parents[4]/"sandbox"))
from site_handler import SiteFilesApiClient

ART=Path(os.environ["CLOUD_TASK_ARTIFACTS"]); ART.mkdir(parents=True,exist_ok=True)
EXPECTED={
 "index.php":"53fc037c5c4e6bcd2849b365783baa055712d7ad97b631c215bca0aa540fd3af",
 "site-header.php":"603f86da3ed9953349d7c90965ae65efd4d79bbf892a600345327e326acee6e0",
 "css/home-projects.css":"839bd6ff48ee27c008d24f2eb3c0d17542472d861989ce561d4564c8178858ab",
}
BACKUPS={
 "private-backups/homepage-projects-index.php-20261207_084236.bak":"7ce0c03a02044fc0f69715e3f11a27a4ac5972d0cfed751f1bbe3c88a36de0c8",
 "private-backups/homepage-projects-site-header.php-20261207_084236.bak":"d1fe44e6438a6e64799611d0451de73b07718508d3c4edcb871a460891654d43",
}
report={"started_utc":datetime.now(timezone.utc).isoformat(),"status":"running","database_accessed":False,"database_modified":False,"files":{},"backups":{},"browser":{}}
api=SiteFilesApiClient.from_environment(); api.capabilities(refresh=True)
for path,expect in EXPECTED.items():
 actual=api.hash(path).get("sha256")
 report["files"][path]={"expected":expect,"actual":actual,"verified":actual==expect}
 if actual!=expect: raise RuntimeError("Live file hash mismatch: "+path)
for path,expect in BACKUPS.items():
 actual=api.hash(path).get("sha256")
 report["backups"][path]={"expected":expect,"actual":actual,"verified":actual==expect}
 if actual!=expect: raise RuntimeError("Backup hash mismatch: "+path)

from playwright.sync_api import sync_playwright
errors=[]; resource_bad=[]
with sync_playwright() as pw:
 browser=pw.chromium.launch(channel="chrome",headless=True)
 context=browser.new_context(viewport={"width":1440,"height":1000},ignore_https_errors=False)
 page=context.new_page()
 page.on("pageerror",lambda e: errors.append(str(e)[:250]))
 page.on("response",lambda r: resource_bad.append({"url":r.url,"status":r.status}) if r.status>=400 and urljoin("https://stroy-garant1.ru/",r.url).startswith("https://stroy-garant1.ru/") else None)
 resp=page.goto("https://stroy-garant1.ru/",wait_until="domcontentloaded",timeout=35000)
 if resp is None or resp.status!=200: raise RuntimeError("Homepage HTTP status is not 200.")
 page.wait_for_selector(".sg-home-projects-grid .sg-home-project-card",timeout=15000)
 count=page.locator(".sg-home-project-card").count()
 if count!=4: raise RuntimeError(f"Expected 4 cards, got {count}.")
 cols=page.locator(".sg-home-projects-grid").evaluate("(e)=>getComputedStyle(e).gridTemplateColumns.split(' ').length")
 if cols!=2: raise RuntimeError("Desktop grid is not two columns.")
 if page.locator('.main-nav a[href="/proekty/"]').count()!=1: raise RuntimeError("Desktop Projects link missing.")
 if page.locator('.sg-mobile-nav-primary a[href="/proekty/"]').count()!=1: raise RuntimeError("Mobile Projects link missing.")
 imgs=[]
 for i in range(count):
  loc=page.locator(".sg-home-project-card img").nth(i)
  loc.scroll_into_view_if_needed(timeout=10000)
  try:
   decoded=loc.evaluate("""async img => { await img.decode(); return {src:img.currentSrc, naturalWidth:img.naturalWidth, naturalHeight:img.naturalHeight, complete:img.complete}; }""")
  except Exception as e:
   decoded={"decode_error":type(e).__name__+": "+str(e)[:250]}
  imgs.append(decoded)
 if any(not x.get("naturalWidth") for x in imgs):
  raise RuntimeError("One or more homepage project photos did not decode in the browser: "+json.dumps(imgs,ensure_ascii=False))
 page.screenshot(path=str(ART/"homepage-projects-desktop-verified.png"),full_page=True)
 # Check all project destinations return 200.
 links=[]
 for i in range(count):
  href=page.locator(".sg-home-project-card__button").nth(i).get_attribute("href")
  result=page.request.get(urljoin("https://stroy-garant1.ru/",href),timeout=20000)
  links.append({"href":href,"status":result.status})
  if result.status!=200: raise RuntimeError("Project destination returned non-200: "+href)
 # Anchor click resolves.
 contacts=page.locator("#contacts").count()
 if contacts!=1: raise RuntimeError("Expected unique #contacts target.")
 anchor=page.locator('#main a[href="#contacts"]').first
 if anchor.count():
  anchor.click(timeout=10000)
  if page.evaluate("location.hash")!="#contacts": raise RuntimeError("Contact anchor failed.")
 # Mobile render & nav
 page.set_viewport_size({"width":390,"height":844})
 page.goto("https://stroy-garant1.ru/",wait_until="domcontentloaded",timeout=30000)
 page.wait_for_selector(".sg-home-projects-grid .sg-home-project-card",timeout=10000)
 mobile_cols=page.locator(".sg-home-projects-grid").evaluate("(e)=>getComputedStyle(e).gridTemplateColumns.split(' ').length")
 if mobile_cols!=1: raise RuntimeError("Mobile grid is not one column.")
 # Trigger and decode lazy loaded images on mobile too.
 mobile_imgs=[]
 for i in range(4):
  loc=page.locator(".sg-home-project-card img").nth(i)
  loc.scroll_into_view_if_needed(timeout=10000)
  val=loc.evaluate("""async img => { await img.decode(); return {src:img.currentSrc,naturalWidth:img.naturalWidth,naturalHeight:img.naturalHeight}; }""")
  mobile_imgs.append(val)
 if any(not x.get("naturalWidth") for x in mobile_imgs): raise RuntimeError("Mobile photo decode failed.")
 page.screenshot(path=str(ART/"homepage-projects-mobile-verified.png"),full_page=True)
 page.locator("#sg-mobile-nav-toggle").click(timeout=10000)
 opened=page.locator("#sg-mobile-nav").get_attribute("aria-hidden")=="false"
 if not opened: raise RuntimeError("Mobile navigation did not open.")
 if page.locator('.sg-mobile-nav-primary a[href="/proekty/"]').count()!=1: raise RuntimeError("Mobile Projects link missing when menu is opened.")
 page.locator("#sg-mobile-nav-toggle").click(timeout=10000)
 report["browser"]={"homepage_status":resp.status,"cards":count,"desktop_columns":cols,"mobile_columns":mobile_cols,"desktop_images":imgs,"mobile_images":mobile_imgs,"project_links":links,"contacts_id_count":contacts,"mobile_menu_opened":opened,"page_errors":errors,"same_origin_http_errors":resource_bad}
 context.close();browser.close()
if errors or resource_bad: raise RuntimeError("Browser recorded page errors or same-origin resource errors.")
report["status"]="success"
report["completed_utc"]=datetime.now(timezone.utc).isoformat()
(ART/"homepage-projects-final-verification.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
print(json.dumps(report,ensure_ascii=False,indent=2))
print("FINAL_VERIFICATION_REPORT_WRITTEN")
