from __future__ import annotations
import os,sys,json,hashlib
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
EXPECTED="6d13cd0a364977837a1872df375b815a88f57f414ff36cc1ce0c443108e5ec7f"
OLD="a09ef1eb8321b1d6eeb51e318ff6800d85fb616df73fde76dd79fa87175fec16"
api=SiteFilesApiClient.from_environment()
actual=hashlib.sha256(api.read_bytes("site-header.php")).hexdigest()
bk=api.backup_list(limit=100);items=bk.get("items",bk.get("backups",[]))
oldbacks=[x for x in items if isinstance(x,dict) and x.get("sha256")==OLD] if isinstance(items,list) else []
report={"site_header_sha256":actual,"site_header_matches_expected":actual==EXPECTED,"previous_backup_present":bool(oldbacks),
"database_modified":False,"verification_site_mutation":False}
errors=[]
if actual!=EXPECTED:errors.append("Production file hash mismatch.")
if not oldbacks:errors.append("Previous Site Handler backup missing.")
with sync_playwright() as p:
 browser=p.chromium.launch(channel="msedge",headless=True)
 page=browser.new_page(viewport={"width":390,"height":844},is_mobile=True,has_touch=True)
 js=[];page.on("pageerror",lambda e:js.append(str(e)[:250]))
 resp=page.goto(SITE+"?mobile-menu-verified=20261206f",wait_until="domcontentloaded",timeout=60000)
 if resp is None or resp.status!=200:errors.append("Mobile homepage HTTP not 200.")
 cookie=page.locator('#sg-cookie-banner [data-sg-cookie-choice="necessary"]')
 if cookie.count() and cookie.is_visible():
  cookie.click()
  page.wait_for_timeout(300)
 page.locator("#sg-mobile-nav-toggle").click()
 drawer=page.locator("#sg-mobile-nav")
 drawer.wait_for(state="visible",timeout=15000)
 root=drawer.locator(".sg-mobile-mega-layout[data-mega-menu]")
 root.wait_for(state="visible",timeout=15000)
 tab_count=root.locator("[data-mega-tab]").count()
 panel_count=root.locator("[data-mega-panel]").count()
 links=root.locator(".mega-menu__subcategory[href]").count()
 images=root.locator(".mega-menu__photo-card img").evaluate_all("(xs)=>xs.map(x=>x.getAttribute('src'))")
 root.locator("[data-mega-tab='5']").tap()
 page.wait_for_timeout(150)
 selected=root.locator("[data-mega-tab][aria-selected='true']").get_attribute("data-mega-tab")
 panel_visible=root.locator("[data-mega-panel='5']").is_visible()
 cols=root.locator("[data-mega-panel='5'] .mega-menu__subcategories").evaluate("(e)=>getComputedStyle(e).columnCount")
 fallback=drawer.locator(".sg-mobile-service-fallback")
 fallback.evaluate("(e)=>{e.open=true}")
 page.wait_for_timeout(100)
 fallback_open=fallback.evaluate("(e)=>e.open")
 group_count=fallback.locator(".sg-mobile-service-group").count()
 original_links=fallback.locator(".sg-mobile-service-group a[href]").count()
 report["mobile"]={"http":resp.status if resp else None,"tabs":tab_count,"panels":panel_count,"child_links":links,
 "images_match_homepage":images==IMAGES,"image_sources":images,"selected_after_real_tap":selected,
 "selected_panel_visible":panel_visible,"masonry_columns":cols,"full_list_open":fallback_open,
 "preserved_group_count":group_count,"preserved_original_link_count":original_links,
 "drawer_open":drawer.evaluate("(e)=>e.classList.contains('is-open')")}
 if tab_count!=8 or panel_count!=8:errors.append("Mobile category count mismatch.")
 if links!=25:errors.append("Mobile direct subcategory count mismatch.")
 if images!=IMAGES:errors.append("Mobile parent images mismatch.")
 if selected!="5" or not panel_visible:errors.append("A real tap did not activate category five.")
 if cols!="2":errors.append("Mobile masonry is not two columns.")
 if not fallback_open or group_count!=8 or original_links!=192:errors.append("Full list does not contain all 192 original service links.")
 out=Path(os.environ["CLOUD_TASK_ARTIFACTS"]);out.mkdir(parents=True,exist_ok=True)
 page.screenshot(path=str(out/"mobile-mega-menu-verified.png"),full_page=False)
 browser.close()
report["browser_js_errors"]=js
if js:errors.append("JavaScript errors reported.")
report["errors"]=errors
report["verified"]=not errors
out=Path(os.environ["CLOUD_TASK_ARTIFACTS"]);out.mkdir(parents=True,exist_ok=True)
(out/"mobile-mega-menu-verification.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
print(json.dumps(report,ensure_ascii=False,indent=2))
if errors:raise SystemExit(1)
