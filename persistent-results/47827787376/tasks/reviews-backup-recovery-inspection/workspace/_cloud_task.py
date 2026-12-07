from __future__ import annotations
import base64, hashlib, json, os, re, sys
from pathlib import Path
from playwright.sync_api import sync_playwright
sys.path.insert(0,os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient
api=SiteFilesApiClient.from_environment()
report={"status":"running","database_accessed":False,"database_modified":False,"site_files_modified":False}
router_path="site-page-router.php"
current_backup="private-backups/production-review-cleanup-site-page-router-php-20261207.bak"
backup2="private-backups/production-review-cleanup-site-page-router-php-20261207-2.bak"
try:
 current=api.read_bytes(router_path)
 current_sha=hashlib.sha256(current).hexdigest()
 backup=api.read_bytes(current_backup)
 backup_sha=hashlib.sha256(backup).hexdigest()
 router=backup.decode("utf-8-sig",errors="replace")
 css=api.read_bytes("css/internal-pages.css").decode("utf-8-sig",errors="replace")
 report["current_router"]={"sha256":current_sha,"size":len(current)}
 report["backup"]={"path":current_backup,"sha256":backup_sha,"size":len(backup),"second_backup_exists":api.exists(backup2)}
 if api.exists(backup2):
  b2=api.hash(backup2); report["second_backup"]={"path":backup2,"sha256":b2.get("sha256"),"size":b2.get("size")}
 # Extract the exact PHP branch and renderer, not the whole source.
 patterns=["$objectVisuals = [","$demoReviewTexts = [","$visualGallery = '<section class=","if ($slug === 'otzyvy')"]
 contexts={}
 for term in patterns:
  pos=router.find(term)
  contexts[term]={"found":pos>=0,"offset":pos,"snippet":None if pos<0 else router[max(0,pos-350):pos+2200]}
 report["review_source_contexts"]=contexts
 report["review_code_counts"]={
  "object_visuals_count":router.count("$objectVisuals = ["),
  "demo_texts_count":router.count("$demoReviewTexts = ["),
  "sg_demo_review_occurrences":router.count("sg-demo-review"),
  "disclosure_occurrences":router.lower().count("демонстрационные отзывы"),
  "exact_ai_caption_count":router.count("ИИ‑иллюстрация · не фото заказчика"),
  "mock_label_count":router.count("Макет текста")
 }
 report["css"]={
  "sha256":hashlib.sha256(api.read_bytes("css/internal-pages.css")).hexdigest(),
  "sg_demo_reviews":".sg-demo-reviews" in css,
  "sg_demo_review":".sg-demo-review" in css,
  "object_row_rules":".sg-object-row" in css,
  "text_only_markers":[s for s in ["sg-demo-review__quote","sg-demo-review__rating","sg-demo-reviews__notice"] if s in css]
 }
 index=api.read_bytes("index.php").decode("utf-8-sig",errors="replace")
 report["homepage_current"]={"exact_ai_caption_count":index.count("ИИ‑иллюстрация · не фото заказчика"),"mock_label_count":index.count("Макет текста"),"review_cta_otzyvy":'href="/otzyvy/"' in index}
 with sync_playwright() as p:
  browser=p.chromium.launch(channel="chrome",headless=True)
  page=browser.new_page(viewport={"width":1440,"height":1000},extra_http_headers={"Cache-Control":"no-cache"})
  for key,url in [("home","https://stroy-garant1.ru/"),("reviews","https://stroy-garant1.ru/otzyvy/")]:
   response=page.goto(url,wait_until="domcontentloaded",timeout=60000)
   page.wait_for_timeout(500)
   report.setdefault("live",{})[key]={
    "http":None if response is None else response.status,
    "title":page.title(),
    "sg_demo_review_count":page.locator(".sg-demo-review").count(),
    "review_card_count":page.locator(".review-card").count(),
    "text_preview":page.locator("body").inner_text()[:750]
   }
  browser.close()
 report["status"]="success"
except Exception as e:
 report["status"]="failed"; report["error"]=type(e).__name__+": "+str(e)
out=Path(os.environ["CLOUD_TASK_ARTIFACTS"]); out.mkdir(parents=True,exist_ok=True)
(out/"reviews-backup-recovery-inspection.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
print("REVIEWS_BACKUP_RECOVERY_INSPECTION="+report["status"].upper())
print(json.dumps(report,ensure_ascii=False,indent=2))
if report["status"]!="success": raise RuntimeError(report["error"])