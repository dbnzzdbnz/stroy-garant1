from __future__ import annotations
import hashlib, json, os, sys
from pathlib import Path
sys.path.insert(0,os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient
from playwright.sync_api import sync_playwright

EXPECTED={
 "site-header.php":"d1fe44e6438a6e64799611d0451de73b07718508d3c4edcb871a460891654d43",
 "site-page-router.php":"1cefc74f4c90e66ab6fe2d0b69a750dee51e838d977bdb481f102fa147d80898",
 "css/internal-pages.css":"93704153f71f76967c5ebd4856713ee4773e1f5266a4f821fdc3791e344f6a7e",
}
api=SiteFilesApiClient.from_environment()
handler=api.handler_capabilities()
ping=api.ping()
caps=api.capabilities(refresh=True)
features=caps.get("features",{}) if isinstance(caps,dict) else {}
if not isinstance(features,dict): features={}
hm=handler.get("capabilities",{}).get("handler",{}) if isinstance(handler,dict) else {}
db={"configured":features.get("database") is True,"checked":False,"connected":None}
if db["configured"]:
 d=api.db_ping(); db.update({"checked":True,"connected":d.get("connected") is True})
if not isinstance(ping,dict) or not isinstance(caps,dict): raise RuntimeError("Read-only preflight failed")

file_hashes={}
for path,expected in EXPECTED.items():
 actual=api.hash(path).get("sha256")
 file_hashes[path]={"sha256":actual,"matches_expected":actual==expected}
 if actual!=expected: raise RuntimeError("Unexpected site file hash after deployment: "+path)

pages={
 "home":"https://stroy-garant1.ru/",
 "services":"https://stroy-garant1.ru/uslugi/",
 "about":"https://stroy-garant1.ru/o-kompanii/",
 "nested":"https://stroy-garant1.ru/uslugi/landshaftnyy-dizayn/"
}
browser_results={"desktop":{},"mobile":{}}
asset_http=[]
page_errors=[]
with sync_playwright() as p:
 b=p.chromium.launch(channel="chrome",headless=True)
 for mode,viewport in (("desktop",{"width":1440,"height":1100}),("mobile",{"width":390,"height":844})):
  ctx=b.new_context(viewport=viewport,device_scale_factor=1)
  page=ctx.new_page()
  page.on("pageerror",lambda e:page_errors.append(str(e)[:250]))
  for key,url in pages.items():
   rec={"url":url,"http":None,"issue":None}
   try:
    resp=page.goto(url,wait_until="domcontentloaded",timeout=25000)
    rec["http"]=resp.status if resp else None
    page.wait_for_timeout(350)
    if rec["http"]!=200: rec["issue"]="http_not_200"
    menu=page.locator(".mega-menu__photo-card img").evaluate_all(
     """els=>els.map(i=>({src:i.getAttribute('src'),absolute:i.src}))"""
    )
    rec["mega_menu_image_count"]=len(menu)
    rec["mega_menu_root_relative_count"]=sum(1 for x in menu if isinstance(x.get("src"),str) and x["src"].startswith("/assets/"))
    rec["internal_stylesheet"]=page.locator('link[rel="stylesheet"]').evaluate_all(
     """els=>els.map(x=>x.href).find(x=>x.includes('internal-pages.css'))||null"""
    )
    if len(menu)!=16 or rec["mega_menu_root_relative_count"]!=16:
     rec["issue"]=rec["issue"] or "mega_menu_image_paths_not_root_relative"
    if key=="nested":
     unique=sorted(set(x["absolute"] for x in menu if x.get("absolute")))
     rec["mega_menu_unique_asset_count"]=len(unique)
     for image_url in unique:
      r=ctx.request.get(image_url,timeout=15000)
      asset_http.append({"mode":mode,"url":image_url,"status":r.status})
      if r.status!=200: rec["issue"]=rec["issue"] or "mega_menu_asset_http_error"
    if key=="services":
     rec["service_grid_count"]=page.locator(".service-grid").count()
     rec["service_card_count"]=page.locator(".service-grid .service-card").count()
     rec["styled_round_link_count"]=page.locator(".service-grid .round-link").count()
     rec["unmatched_card_cta_count"]=page.locator(".service-grid .service-card__more").count()
     rec["object_row_count"]=page.locator(".sg-object-gallery .sg-object-row").count()
     rec["review_note_count"]=page.locator(".sg-client-review-note").count()
     rec["placeholder_count"]=page.locator(".sg-fillable-slot").count()
     rec["grid_columns"]=page.locator(".service-grid").evaluate("(e)=>getComputedStyle(e).gridTemplateColumns") if rec["service_grid_count"] else None
     if rec["service_grid_count"]!=1 or rec["service_card_count"]!=8 or rec["styled_round_link_count"]!=8:
      rec["issue"]=rec["issue"] or "service_grid_incomplete"
     if rec["unmatched_card_cta_count"]!=0: rec["issue"]=rec["issue"] or "unstyled_service_card_cta"
     if rec["object_row_count"]!=20 or rec["review_note_count"]!=1 or rec["placeholder_count"]!=0:
      rec["issue"]=rec["issue"] or "services_content_incomplete"
     object_images=page.locator(".sg-object-row__image img").evaluate_all(
      """els=>els.map(i=>({src:i.getAttribute('src'),absolute:i.src,alt:i.alt}))"""
     )
     rec["object_image_count"]=len(object_images)
     for image in object_images:
      r=ctx.request.get(image["absolute"],timeout=15000)
      asset_http.append({"mode":mode,"url":image["absolute"],"status":r.status})
      if r.status!=200: rec["issue"]=rec["issue"] or "illustrative_object_asset_http_error"
     category_images=page.locator(".service-grid .service-card__image img").evaluate_all(
      """els=>els.map(i=>({src:i.getAttribute('src'),absolute:i.src}))"""
     )
     rec["category_image_count"]=len(category_images)
     for image in category_images:
      r=ctx.request.get(image["absolute"],timeout=15000)
      asset_http.append({"mode":mode,"url":image["absolute"],"status":r.status})
      if r.status!=200: rec["issue"]=rec["issue"] or "category_image_http_error"
    if key=="about":
     rec["about_root_count"]=page.locator(".sg-about").count()
     rec["about_heading_count"]=page.locator(".sg-about h2").count()
     rec["about_benefits_count"]=page.locator(".sg-about__benefit").count()
     rec["about_steps_count"]=page.locator(".sg-about__steps li").count()
     rec["about_placeholder_count"]=page.locator(".sg-fillable-slot").count()
     if rec["about_root_count"]!=1 or rec["about_heading_count"]<4 or rec["about_benefits_count"]!=4 or rec["about_steps_count"]!=4 or rec["about_placeholder_count"]!=0:
      rec["issue"]=rec["issue"] or "about_content_incomplete"
    rec["horizontal_overflow"]=page.evaluate("document.documentElement.scrollWidth>document.documentElement.clientWidth")
    if rec["horizontal_overflow"]: rec["issue"]=rec["issue"] or "horizontal_overflow"
    if key=="services" and mode=="desktop":
     page.screenshot(path=str(Path(os.environ["CLOUD_TASK_ARTIFACTS"])/"uslugi-final-desktop.png"),full_page=False)
    if key=="services" and mode=="mobile":
     page.screenshot(path=str(Path(os.environ["CLOUD_TASK_ARTIFACTS"])/"uslugi-final-mobile.png"),full_page=False)
    if key=="about" and mode=="desktop":
     page.screenshot(path=str(Path(os.environ["CLOUD_TASK_ARTIFACTS"])/"about-final-desktop.png"),full_page=True)
    if key=="about" and mode=="mobile":
     page.screenshot(path=str(Path(os.environ["CLOUD_TASK_ARTIFACTS"])/"about-final-mobile.png"),full_page=False)
   except Exception as e:
    rec["issue"]=type(e).__name__+": "+str(e)[:240]
   if rec.get("issue"): page_errors.append({"mode":mode,"page":key,**rec})
   browser_results[mode][key]=rec
  ctx.close()
 b.close()

bad_assets=[x for x in asset_http if x["status"]!=200]
failures=page_errors+([{"type":"asset_http","failures":bad_assets}] if bad_assets else [])
expected_asset_checks=(8+20+8+8)*2
report={
 "status":"success" if not failures and len(asset_http)==expected_asset_checks else "validation_failed",
 "site":"https://stroy-garant1.ru",
 "preflight":{"handler_version":hm.get("version") if isinstance(hm,dict) else None,
  "site_files_api_reachable":True,"credentials_emitted":False,"database":db,"database_modified":False},
 "file_hashes":file_hashes,
 "mega_menu":{"images_per_page":16,"root_relative_src_count":16,"unique_image_files":8,
  "desktop_mobile_asset_http_checks":len([x for x in asset_http if "urban-service-parent-" in x["url"]]),
  "desktop_mobile_asset_http_passed":all(x["status"]==200 for x in asset_http if "urban-service-parent-" in x["url"])},
 "services":{"category_cards":8,"illustrative_object_rows":20,"authentic_review_texts_fabricated":False,
  "real_customer_reviews":"awaiting verified customer text and permission"},
 "about":{"benefit_cards":4,"process_steps":4,"placeholder_sections":0},
 "browser":browser_results,
 "asset_http_checks":len(asset_http),
 "expected_asset_http_checks":expected_asset_checks,
 "asset_http_failures":bad_assets,
 "page_errors":page_errors,
 "failures":failures,
 "database_modified":False
}
out=Path(os.environ["CLOUD_TASK_ARTIFACTS"]); out.mkdir(parents=True,exist_ok=True)
(out/"final-services-about-mega-menu-qa.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
print("FINAL_SITE_QA="+report["status"].upper())
print(json.dumps(report,ensure_ascii=False,indent=2)[:35000])
if report["status"]!="success":
 raise RuntimeError("Read-only final QA did not pass: "+json.dumps(failures,ensure_ascii=False)[:5000])
