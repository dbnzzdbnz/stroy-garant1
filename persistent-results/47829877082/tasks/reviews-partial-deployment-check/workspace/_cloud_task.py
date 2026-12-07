from __future__ import annotations
import hashlib,json,os,sys
from pathlib import Path
from playwright.sync_api import sync_playwright
sys.path.insert(0,os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient
api=SiteFilesApiClient.from_environment()
r={"status":"running","database_accessed":False,"database_modified":False,"site_files_modified":False}
for path in ["site-page-router.php","css/internal-pages.css","index.php"]:
    h=api.hash(path)
    r[path]={"sha256":h.get("sha256"),"size":h.get("size")}
try:
    backup=api.hash("private-backups/production-review-cleanup-site-page-router-php-20261207.bak")
    r["backup"]={"sha256":backup.get("sha256"),"size":backup.get("size")}
except Exception as e:
    r["backup_error"]=type(e).__name__+": "+str(e)
with sync_playwright() as p:
    browser=p.chromium.launch(channel="chrome",headless=True)
    page=browser.new_page(viewport={"width":1440,"height":1000},extra_http_headers={"Cache-Control":"no-cache","Pragma":"no-cache"})
    for key,url in [("reviews","https://stroy-garant1.ru/otzyvy/?sg-recovery-state=20261207"),("home","https://stroy-garant1.ru/?sg-recovery-state=20261207")]:
        resp=page.goto(url,wait_until="domcontentloaded",timeout=60000)
        page.wait_for_timeout(500)
        r.setdefault("live",{})[key]={
            "http":None if resp is None else resp.status,
            "title":page.title(),
            "review_cards":page.locator(".sg-demo-review").count(),
            "review_sections":page.locator(".sg-demo-reviews").count(),
            "image_count":page.locator(".sg-demo-review img").count(),
            "star_svg_count":page.locator(".sg-demo-review__stars svg").count(),
            "topic_svg_count":page.locator(".sg-demo-review__topic svg").count(),
            "labels_ai":page.get_by_text("ИИ‑иллюстрация · не фото заказчика",exact=False).count(),
            "labels_mock":page.get_by_text("Макет текста",exact=False).count(),
            "body_preview":page.locator("body").inner_text()[:1000]
        }
    browser.close()
r["status"]="success"
out=Path(os.environ["CLOUD_TASK_ARTIFACTS"]); out.mkdir(parents=True,exist_ok=True)
(out/"reviews-partial-deployment-check.json").write_text(json.dumps(r,ensure_ascii=False,indent=2),encoding="utf-8")
print("REVIEWS_PARTIAL_DEPLOYMENT_CHECK=SUCCESS")
print(json.dumps(r,ensure_ascii=False,indent=2))