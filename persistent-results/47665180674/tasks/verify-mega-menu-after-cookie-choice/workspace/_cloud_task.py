from __future__ import annotations
import os,sys,json,hashlib,urllib.parse
from pathlib import Path
sys.path.insert(0,os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient
from playwright.sync_api import sync_playwright

SITE="https://stroy-garant1.ru/"
IMAGES=[
"assets/urban-service-parent-01-landscape-design-2026.png",
"assets/urban-service-parent-02-landscape-works-2026.png",
"assets/urban-service-parent-03-engineering-communications-2026.png",
"assets/urban-service-parent-04-greening-2026.png",
"assets/urban-service-parent-05-site-improvement-2026.png",
"assets/urban-service-parent-06-cleanup-clearing-2026.png",
"assets/urban-service-parent-07-demolition-2026.png",
"assets/urban-service-parent-08-engineering-survey-2026.png"]
PARENTS=[
"/uslugi/landshaftnyy-dizayn/","/uslugi/landshaftnye-raboty/",
"/uslugi/inzhenernye-kommunikatsii/","/uslugi/ozelenenie/",
"/uslugi/blagoustroystvo/","/uslugi/uborka-i-raschistka/",
"/uslugi/snos-i-demontazh/","/uslugi/inzhenernyy-zamer/"]
EXPECTED="6d13cd0a364977837a1872df375b815a88f57f414ff36cc1ce0c443108e5ec7f"
OLD="a09ef1eb8321b1d6eeb51e318ff6800d85fb616df73fde76dd79fa87175fec16"
api=SiteFilesApiClient.from_environment()
raw=api.read_bytes("site-header.php"); actual=hashlib.sha256(raw).hexdigest()
bk=api.backup_list(limit=100); items=bk.get("items",bk.get("backups",[]))
oldbacks=[x for x in items if isinstance(x,dict) and x.get("sha256")==OLD] if isinstance(items,list) else []
report={"site_header_sha256":actual,"site_header_matches_expected":actual==EXPECTED,
"previous_version_backup_present":bool(oldbacks),"backup_records":[{k:x[k] for k in ("backup_id","original_path","created_at","sha256") if k in x} for x in oldbacks],
"database_modified":False,"verification_site_mutation":False}
errors=[]
if actual!=EXPECTED:errors.append("Production site-header.php hash mismatch.")
if not oldbacks:errors.append("Site Handler backup of previous site-header.php not found.")

from playwright.sync_api import sync_playwright
with sync_playwright() as p:
 browser=p.chromium.launch(channel="msedge",headless=True)
 page_errors=[]
 desktop=browser.new_page(viewport={"width":1440,"height":1000})
 desktop.on("pageerror",lambda e:page_errors.append("desktop: "+str(e)[:200]))
 dresp=desktop.goto(SITE+"?mega-menu-desktop-final=20261206d",wait_until="domcontentloaded",timeout=60000)
 if dresp is None or dresp.status!=200:errors.append("Desktop homepage not HTTP 200.")
 desktop.locator("details.nav-services").evaluate("(e)=>{e.open=true}")
 dr=desktop.locator(".main-nav .mega-menu__layout[data-mega-menu]")
 dr.wait_for(state="visible",timeout=15000)
 d_tabs=dr.locator("[data-mega-tab]").count(); d_panels=dr.locator("[data-mega-panel]").count()
 d_links=dr.locator(".mega-menu__subcategory[href]").count()
 d_imgs=dr.locator(".mega-menu__photo-card img").evaluate_all("(xs)=>xs.map(x=>x.getAttribute('src'))")
 d_hrefs=dr.locator(".mega-menu__photo-card[href]").evaluate_all("(xs)=>xs.map(x=>x.getAttribute('href'))")
 dr.locator("[data-mega-tab='3']").hover(); desktop.wait_for_timeout(100)
 dtile=dr.locator("[data-mega-panel='3'] .mega-menu__subcategory").first
 before=dtile.evaluate("(e)=>{let s=getComputedStyle(e);return [s.transform,s.backgroundColor,s.boxShadow]}")
 dtile.hover();desktop.wait_for_timeout(220)
 after=dtile.evaluate("(e)=>{let s=getComputedStyle(e);return [s.transform,s.backgroundColor,s.boxShadow]}")
 dcol=dr.locator("[data-mega-panel='3'] .mega-menu__subcategories").evaluate("(e)=>getComputedStyle(e).columnCount")
 report["desktop"]={"http":dresp.status if dresp else None,"tabs":d_tabs,"panels":d_panels,"child_links":d_links,"images":d_imgs,"parents":d_hrefs,"masonry_columns":dcol,"hover_tile_before":before,"hover_tile_after":after}
 if d_tabs!=8 or d_panels!=8:errors.append("Desktop category tab/panel count is not eight.")
 if d_links!=25:errors.append("Desktop subcategory link count is not 25.")
 if d_imgs!=IMAGES or d_hrefs!=PARENTS:errors.append("Desktop images or parent URLs mismatch.")
 if dcol!="2":errors.append("Desktop masonry does not have two columns.")
 if before==after or after[0]=="none":errors.append("Desktop button hover styling did not change.")
 out=Path(os.environ["CLOUD_TASK_ARTIFACTS"]);out.mkdir(parents=True,exist_ok=True)
 desktop.screenshot(path=str(out/"mega-menu-desktop-success.png"),full_page=False)
 image_results=[]
 for src in IMAGES:
  r=desktop.request.get(urllib.parse.urljoin(SITE,src),timeout=30000)
  image_results.append({"src":src,"http":r.status})
  if r.status!=200:errors.append("Image did not return HTTP 200: "+src)
 report["image_http_checks"]=image_results

 mobile=browser.new_page(viewport={"width":390,"height":844},is_mobile=True,has_touch=True)
 mobile.on("pageerror",lambda e:page_errors.append("mobile: "+str(e)[:200]))
 mresp=mobile.goto(SITE+"?mega-menu-mobile-final=20261206d",wait_until="domcontentloaded",timeout=60000)
 if mresp is None or mresp.status!=200:errors.append("Mobile homepage not HTTP 200.")
 cookie=mobile.locator('#sg-cookie-banner [data-sg-cookie-choice="necessary"]')
 cookie_count=cookie.count()
 cookie_dismissed=False
 if cookie_count and cookie.is_visible():
  cookie.click()
  mobile.wait_for_timeout(350)
  cookie_dismissed=not mobile.locator("#sg-cookie-banner").is_visible()
 mobile.locator("#sg-mobile-nav-toggle").click()
 drawer=mobile.locator("#sg-mobile-nav")
 drawer.wait_for(state="visible",timeout=15000)
 mr=drawer.locator(".sg-mobile-mega-layout[data-mega-menu]")
 mr.wait_for(state="visible",timeout=15000)
 mt=mr.locator("[data-mega-tab]").count()
 mp=mr.locator("[data-mega-panel]").count()
 ml=mr.locator(".mega-menu__subcategory[href]").count()
 mi=mr.locator(".mega-menu__photo-card img").evaluate_all("(xs)=>xs.map(x=>x.getAttribute('src'))")
 mr.locator("[data-mega-tab='5']").tap()
 mobile.wait_for_timeout(150)
 selected=mr.locator("[data-mega-tab][aria-selected='true']").get_attribute("data-mega-tab")
 p5=mr.locator("[data-mega-panel='5']").is_visible()
 mcol=mr.locator("[data-mega-panel='5'] .mega-menu__subcategories").evaluate("(e)=>getComputedStyle(e).columnCount")
 fb=drawer.locator(".sg-mobile-service-fallback")
 fb.locator("summary").click()
 fb_open=fb.evaluate("(e)=>e.open")
 group_count=fb.locator(".sg-mobile-service-group").count()
 old_links=fb.locator(".sg-mobile-service-group a[href]").count()
 report["mobile"]={"http":mresp.status if mresp else None,"cookie_banner_present":bool(cookie_count),"cookie_banner_dismissed_for_test":cookie_dismissed,
 "tabs":mt,"panels":mp,"child_links":ml,"images":mi,"selected_after_tap":selected,"panel_5_visible":p5,
 "masonry_columns":mcol,"full_link_list_expanded":fb_open,"preserved_groups":group_count,"preserved_original_link_count":old_links,
 "drawer_open":drawer.evaluate("(e)=>e.classList.contains('is-open')")}
 if mt!=8 or mp!=8:errors.append("Mobile tabs/panels count is not eight.")
 if ml!=25:errors.append("Mobile subcategory link count is not 25.")
 if mi!=IMAGES:errors.append("Mobile images do not match homepage originals.")
 if selected!="5" or not p5:errors.append("Mobile tap did not switch to category five.")
 if mcol!="2":errors.append("Mobile masonry does not have two columns.")
 if not fb_open or group_count!=8 or old_links!=192:errors.append("Full mobile link list did not retain all 192 original links.")
 mobile.screenshot(path=str(out/"mega-menu-mobile-success.png"),full_page=False)
 browser.close()
report["browser_page_errors"]=page_errors
if page_errors:errors.append("Browser JavaScript errors detected.")
report["errors"]=errors
report["verified"]=not errors
(out/"mega-menu-final-verification.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
print(json.dumps(report,ensure_ascii=False,indent=2))
if errors:raise SystemExit(1)
