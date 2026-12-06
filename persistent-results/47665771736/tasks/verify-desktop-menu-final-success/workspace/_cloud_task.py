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
actual=hashlib.sha256(api.read_bytes("site-header.php")).hexdigest()
bk=api.backup_list(limit=100);items=bk.get("items",bk.get("backups",[]))
oldbacks=[x for x in items if isinstance(x,dict) and x.get("sha256")==OLD] if isinstance(items,list) else []
report={"site_header_sha256":actual,"site_header_matches_expected":actual==EXPECTED,"previous_backup_present":bool(oldbacks),
"database_modified":False,"verification_site_mutation":False}
errors=[]
if actual!=EXPECTED:errors.append("Production file hash mismatch.")
if not oldbacks:errors.append("Site Handler previous file backup missing.")
with sync_playwright() as p:
 browser=p.chromium.launch(channel="msedge",headless=True)
 page=browser.new_page(viewport={"width":1440,"height":1000},device_scale_factor=1)
 js=[];page.on("pageerror",lambda e:js.append(str(e)[:250]))
 resp=page.goto(SITE+"?desktop-menu-final-verified=20261206g",wait_until="domcontentloaded",timeout=60000)
 if resp is None or resp.status!=200:errors.append("Homepage is not HTTP 200.")
 page.locator("details.nav-services").evaluate("(e)=>{e.open=true}")
 root=page.locator(".main-nav .mega-menu__layout[data-mega-menu]")
 root.wait_for(state="visible",timeout=20000)
 tabs=root.locator("[data-mega-tab]");panels=root.locator("[data-mega-panel]")
 tab_count=tabs.count();panel_count=panels.count()
 child_count=root.locator(".mega-menu__subcategory[href]").count()
 images=root.locator(".mega-menu__photo-card img").evaluate_all("(xs)=>xs.map(x=>x.getAttribute('src'))")
 parents=root.locator(".mega-menu__photo-card[href]").evaluate_all("(xs)=>xs.map(x=>x.getAttribute('href'))")
 grid=root.evaluate("(e)=>getComputedStyle(e).gridTemplateColumns")
 columns=root.locator("[data-mega-panel='1'] .mega-menu__subcategories").evaluate("(e)=>getComputedStyle(e).columnCount")
 if tab_count!=8 or panel_count!=8:errors.append("Desktop tab/panel count is not eight.")
 if child_count!=25:errors.append("Desktop subcategory link count is not 25.")
 if images!=IMAGES:errors.append("Desktop parent image mapping differs from homepage.")
 if parents!=PARENTS:errors.append("Desktop parent URLs differ from source navigation.")
 if columns!="2":errors.append("Desktop child masonry is not two columns.")
 if len(grid.split())<2:errors.append("Desktop outer layout is not two columns.")
 switches=[]
 for i in range(1,9):
  tabs.nth(i-1).hover()
  page.wait_for_timeout(65)
  selected=root.locator("[data-mega-tab][aria-selected='true']").get_attribute("data-mega-tab")
  visible=root.locator(f"[data-mega-panel='{i}']").is_visible()
  switches.append({"category":i,"selected":selected,"panel_visible":visible})
  if selected!=str(i) or not visible:errors.append(f"Hover did not activate category {i}.")
 root.locator("[data-mega-tab='3']").hover();page.wait_for_timeout(100)
 tile=root.locator("[data-mega-panel='3'] .mega-menu__subcategory").first
 before=tile.evaluate("(e)=>{let s=getComputedStyle(e);return {transform:s.transform,bg:s.backgroundColor,shadow:s.boxShadow,border:s.borderLeftColor}}")
 tile.hover();page.wait_for_timeout(220)
 after=tile.evaluate("(e)=>{let s=getComputedStyle(e);return {transform:s.transform,bg:s.backgroundColor,shadow:s.boxShadow,border:s.borderLeftColor}}")
 if before==after or after["transform"]=="none" or after["shadow"]==before["shadow"]:errors.append("Child tile hover visual state did not change.")
 image_results=[]
 for src in IMAGES:
  r=page.request.get(urllib.parse.urljoin(SITE,src),timeout=30000)
  image_results.append({"src":src,"http":r.status})
  if r.status!=200:errors.append("Image did not return HTTP 200: "+src)
 report["desktop"]={"http":resp.status if resp else None,"tab_count":tab_count,"panel_count":panel_count,
 "child_link_count":child_count,"outer_grid_columns":grid,"masonry_columns":columns,
 "parent_image_sources":images,"parent_urls":parents,"hover_switches":switches,
 "tile_hover_before":before,"tile_hover_after":after,"images_http":image_results}
 out=Path(os.environ["CLOUD_TASK_ARTIFACTS"]);out.mkdir(parents=True,exist_ok=True)
 page.screenshot(path=str(out/"desktop-mega-menu-verified.png"),full_page=False)
 browser.close()
report["browser_js_errors"]=js
if js:errors.append("JavaScript errors detected.")
report["errors"]=errors;report["verified"]=not errors
out=Path(os.environ["CLOUD_TASK_ARTIFACTS"]);out.mkdir(parents=True,exist_ok=True)
(out/"desktop-mega-menu-verification.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
print(json.dumps(report,ensure_ascii=False,indent=2))
if errors:raise SystemExit(1)
