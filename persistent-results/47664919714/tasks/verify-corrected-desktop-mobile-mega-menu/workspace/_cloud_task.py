from __future__ import annotations
import os, sys, json, hashlib, urllib.parse
from pathlib import Path
sys.path.insert(0, os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient
from playwright.sync_api import sync_playwright

SITE = "https://stroy-garant1.ru/"
IMAGES = [
 "assets/urban-service-parent-01-landscape-design-2026.png",
 "assets/urban-service-parent-02-landscape-works-2026.png",
 "assets/urban-service-parent-03-engineering-communications-2026.png",
 "assets/urban-service-parent-04-greening-2026.png",
 "assets/urban-service-parent-05-site-improvement-2026.png",
 "assets/urban-service-parent-06-cleanup-clearing-2026.png",
 "assets/urban-service-parent-07-demolition-2026.png",
 "assets/urban-service-parent-08-engineering-survey-2026.png",
]
PARENTS = [
 "/uslugi/landshaftnyy-dizayn/","/uslugi/landshaftnye-raboty/",
 "/uslugi/inzhenernye-kommunikatsii/","/uslugi/ozelenenie/",
 "/uslugi/blagoustroystvo/","/uslugi/uborka-i-raschistka/",
 "/uslugi/snos-i-demontazh/","/uslugi/inzhenernyy-zamer/",
]
EXPECTED_SHA = "6d13cd0a364977837a1872df375b815a88f57f414ff36cc1ce0c443108e5ec7f"
OLD_BACKUP_SHA = "a09ef1eb8321b1d6eeb51e318ff6800d85fb616df73fde76dd79fa87175fec16"
api=SiteFilesApiClient.from_environment()
raw=api.read_bytes("site-header.php")
current=hashlib.sha256(raw).hexdigest()
backs=api.backup_list(limit=100)
items=backs.get("items",backs.get("backups",[]))
backups=[]
for item in items if isinstance(items,list) else []:
 if isinstance(item,dict) and item.get("sha256")==OLD_BACKUP_SHA:
  backups.append({k:item[k] for k in ("backup_id","original_path","created_at","sha256") if k in item})
report={
 "site_header_sha256":current,
 "site_header_matches_expected":current==EXPECTED_SHA,
 "previous_site_header_backup_found":bool(backups),
 "previous_site_header_backups":backups,
 "database_modified":False,
 "verification_mutated_site_files":False,
}
errors=[]
if current!=EXPECTED_SHA:errors.append("Production site-header.php hash does not match implementation.")
if not backups:errors.append("Previous site-header.php backup not present in Site Handler backup list.")

with sync_playwright() as p:
 browser=p.chromium.launch(channel="msedge",headless=True)
 js_errors=[]
 desktop=browser.new_page(viewport={"width":1440,"height":1100},device_scale_factor=1)
 desktop.on("pageerror",lambda e:js_errors.append("desktop: "+str(e)[:250]))
 resp=desktop.goto(SITE+"?mega-menu-verify=20261206c",wait_until="domcontentloaded",timeout=60000)
 report["homepage_http_status"]=resp.status if resp else None
 if resp is None or resp.status!=200:errors.append("Homepage HTTP status is not 200.")
 desktop.locator("details.nav-services").evaluate("(e)=>{e.open=true}")
 root=desktop.locator(".main-nav .mega-menu__layout[data-mega-menu]")
 root.wait_for(state="visible",timeout=20000)
 tab_count=root.locator("[data-mega-tab]").count()
 panel_count=root.locator("[data-mega-panel]").count()
 child_count=root.locator(".mega-menu__subcategory[href]").count()
 photos=root.locator(".mega-menu__photo-card img").evaluate_all("(els)=>els.map(e=>e.getAttribute('src'))")
 parent_hrefs=root.locator(".mega-menu__photo-card[href]").evaluate_all("(els)=>els.map(e=>e.getAttribute('href'))")
 columns=root.locator("[data-mega-panel='1'] .mega-menu__subcategories").evaluate("(e)=>getComputedStyle(e).columnCount")
 report["desktop"]={"tabs":tab_count,"panels":panel_count,"subcategory_links":child_count,"image_sources":photos,"parent_hrefs":parent_hrefs,"masonry_columns":columns}
 if tab_count!=8:errors.append(f"Desktop tabs: expected 8, got {tab_count}.")
 if panel_count!=8:errors.append(f"Desktop panels: expected 8, got {panel_count}.")
 if child_count!=25:errors.append(f"Desktop child links: expected 25, got {child_count}.")
 if photos!=IMAGES:errors.append("Desktop image set mismatch.")
 if parent_hrefs!=PARENTS:errors.append("Desktop parent URLs mismatch.")
 if columns!="2":errors.append(f"Desktop masonry columns: expected 2, got {columns}.")
 hover=[]
 for i in range(1,9):
  root.locator(f"[data-mega-tab='{i}']").hover()
  desktop.wait_for_timeout(55)
  selected=root.locator("[data-mega-tab][aria-selected='true']").get_attribute("data-mega-tab")
  visible=root.locator(f"[data-mega-panel='{i}']").is_visible()
  hover.append({"category":i,"selected":selected,"visible":visible})
  if selected!=str(i) or not visible:errors.append(f"Desktop parent hover did not activate category {i}.")
 # Activate panel 3 before hovering one of its child tiles.
 root.locator("[data-mega-tab='3']").hover()
 desktop.wait_for_timeout(120)
 tile=root.locator("[data-mega-panel='3'] .mega-menu__subcategory").first
 before=tile.evaluate("(e)=>{let s=getComputedStyle(e);return {transform:s.transform,bg:s.backgroundColor,shadow:s.boxShadow}}")
 tile.hover()
 desktop.wait_for_timeout(240)
 after=tile.evaluate("(e)=>{let s=getComputedStyle(e);return {transform:s.transform,bg:s.backgroundColor,shadow:s.boxShadow}}")
 report["desktop"]["hover_switches"]=hover
 report["desktop"]["tile_hover_before"]=before
 report["desktop"]["tile_hover_after"]=after
 if after["transform"]=="none" or after["shadow"]==before["shadow"] or after["bg"]==before["bg"]:
  errors.append("Child tile hover visual effects did not change.")
 image_checks=[]
 for src in IMAGES:
  r=desktop.request.get(urllib.parse.urljoin(SITE,src),timeout=30000)
  image_checks.append({"src":src,"status":r.status})
  if r.status!=200:errors.append(f"Image returned HTTP {r.status}: {src}")
 report["image_http_checks"]=image_checks

 out=Path(os.environ["CLOUD_TASK_ARTIFACTS"]);out.mkdir(parents=True,exist_ok=True)
 desktop.screenshot(path=str(out/"mega-menu-desktop-verified.png"),full_page=False)

 mobile=browser.new_page(viewport={"width":390,"height":844},device_scale_factor=1,is_mobile=True,has_touch=True)
 mobile.on("pageerror",lambda e:js_errors.append("mobile: "+str(e)[:250]))
 mr=mobile.goto(SITE+"?mega-menu-mobile-verify=20261206c",wait_until="domcontentloaded",timeout=60000)
 if mr is None or mr.status!=200:errors.append("Mobile homepage HTTP status is not 200.")
 mobile.locator("#sg-mobile-nav-toggle").click()
 drawer=mobile.locator("#sg-mobile-nav")
 drawer.wait_for(state="visible",timeout=15000)
 mobile_root=drawer.locator(".sg-mobile-mega-layout[data-mega-menu]")
 mobile_root.wait_for(state="visible",timeout=15000)
 mt=mobile_root.locator("[data-mega-tab]").count()
 mp=mobile_root.locator("[data-mega-panel]").count()
 mc=mobile_root.locator(".mega-menu__subcategory[href]").count()
 mimgs=mobile_root.locator(".mega-menu__photo-card img").evaluate_all("(els)=>els.map(e=>e.getAttribute('src'))")
 mobile_root.locator("[data-mega-tab='5']").tap()
 mobile.wait_for_timeout(160)
 selected=mobile_root.locator("[data-mega-tab][aria-selected='true']").get_attribute("data-mega-tab")
 panel_visible=mobile_root.locator("[data-mega-panel='5']").is_visible()
 mobile_columns=mobile_root.locator("[data-mega-panel='5'] .mega-menu__subcategories").evaluate("(e)=>getComputedStyle(e).columnCount")
 fallback=drawer.locator(".sg-mobile-service-fallback")
 fallback.locator("summary").click()
 fallback_open=fallback.evaluate("(e)=>e.open")
 group_count=fallback.locator(".sg-mobile-service-group").count()
 old_anchor_count=fallback.locator(".sg-mobile-service-group a[href]").count()
 report["mobile"]={
  "tab_count":mt,"panel_count":mp,"subcategory_links":mc,
  "image_sources":mimgs,"selected_after_tap":selected,
  "fifth_panel_visible":panel_visible,"masonry_columns":mobile_columns,
  "fallback_open":fallback_open,"original_groups":group_count,
  "preserved_original_links":old_anchor_count,
  "drawer_open":drawer.evaluate("(e)=>e.classList.contains('is-open')")
 }
 if mt!=8:errors.append(f"Mobile tabs expected 8, got {mt}.")
 if mp!=8:errors.append(f"Mobile panels expected 8, got {mp}.")
 if mc!=25:errors.append(f"Mobile child links expected 25, got {mc}.")
 if mimgs!=IMAGES:errors.append("Mobile image set mismatch.")
 if selected!="5" or not panel_visible:errors.append("Mobile tap did not activate the fifth category.")
 if mobile_columns!="2":errors.append(f"Mobile masonry columns expected 2, got {mobile_columns}.")
 if not fallback_open or group_count!=8:errors.append("Full service-link fallback did not expand with all 8 groups.")
 if old_anchor_count!=192:errors.append(f"Preserved deep/category links expected 192, got {old_anchor_count}.")
 mobile.screenshot(path=str(out/"mega-menu-mobile-verified.png"),full_page=False)
 browser.close()

 report["browser_js_errors"]=js_errors
 if js_errors:errors.append("JavaScript errors: "+"; ".join(js_errors[:3]))
report["errors"]=errors
report["verified"]=not errors
out=Path(os.environ["CLOUD_TASK_ARTIFACTS"]);out.mkdir(parents=True,exist_ok=True)
(out/"mega-menu-final-verification.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
print(json.dumps(report,ensure_ascii=False,indent=2))
if errors:raise SystemExit(1)
