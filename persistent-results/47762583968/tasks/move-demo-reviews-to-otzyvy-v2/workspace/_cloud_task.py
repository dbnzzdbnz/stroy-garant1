from __future__ import annotations
import hashlib, io, json, os, re, sys
from datetime import datetime, timezone
from pathlib import Path
sys.path.insert(0, os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient
from playwright.sync_api import sync_playwright

EXPECTED_BEFORE_SHA="664cfdcc5229fe08417f3a562937bb748df9bfbc9b2ce036051b139d2d75719c"
EXPECTED_CSS_SHA="66d46228e4ba3dab3648c7877e8a9f58351241693d70dba1ccccbf7705331212"
DISCLOSURE="Демонстрационные отзывы. Тексты и оценки ниже придуманы для показа оформления раздела. Они не являются реальными отзывами клиентов, подтверждёнными заказами или фактическим рейтингом компании."

api=SiteFilesApiClient.from_environment()
handler=api.handler_capabilities()
api.ping()
capabilities=api.capabilities(refresh=True)
if not isinstance(capabilities.get("features"),dict):
    raise RuntimeError("Site Handler capabilities response is invalid")

def sha(data:bytes)->str:
    return hashlib.sha256(data).hexdigest()

def remote_sha(path:str)->str:
    info=api.hash(path)
    value=info.get("sha256")
    if not isinstance(value,str) or not re.fullmatch(r"[a-f0-9]{64}",value):
        raise RuntimeError(f"Site Handler did not return a valid SHA-256 for {path}: {info}")
    return value

php_before=api.read_bytes("site-page-router.php")
css=api.read_bytes("css/internal-pages.css")
before_sha=sha(php_before)
css_sha=sha(css)
if before_sha != EXPECTED_BEFORE_SHA:
    raise RuntimeError(f"site-page-router.php changed since inspection: expected {EXPECTED_BEFORE_SHA}, got {before_sha}")
if css_sha != EXPECTED_CSS_SHA:
    raise RuntimeError(f"internal-pages.css changed since inspection: expected {EXPECTED_CSS_SHA}, got {css_sha}")
php=php_before.decode("utf-8-sig")

start_marker="        $objectVisuals = ["
end_marker="        $visualGallery .= '</div></section>';"
if php.count(start_marker)!=1 or php.count(end_marker)!=1:
    raise RuntimeError("Could not uniquely identify the existing reviews block.")
block_start=php.index(start_marker)
block_end=php.index(end_marker,block_start)+len(end_marker)
review_block=php[block_start:block_end]
if "$objectVisuals" not in review_block or "$demoReviewTexts" not in review_block or "sg-demo-review" not in review_block:
    raise RuntimeError("Extracted review block is incomplete.")
if len(re.findall(r"\['title'=>'",review_block)) != 20 or "★★★★★" not in review_block:
    raise RuntimeError("Expected 20 themed reviews and visible five-star scores in the source block.")

php_without_block=php[:block_start]+php[block_end:]
main_prefix="        $main = '<div class=\"sg-service-page-intro\"><p class=\"sg-eyebrow sg-eyebrow--dark\">НАПРАВЛЕНИЯ РАБОТ</p><h2>Выберите направление</h2>"
main_start=php_without_block.find(main_prefix)
if main_start<0:
    raise RuntimeError("Could not find the /uslugi/ catalogue main assignment.")
main_end=php_without_block.find(";",main_start)+1
if main_end<=main_start:
    raise RuntimeError("Could not find the end of the /uslugi/ main assignment.")
main_statement=php_without_block[main_start:main_end]
if " . $visualGallery" not in main_statement:
    raise RuntimeError("The /uslugi/ main assignment no longer appends the reviews block.")
main_statement_new=main_statement.replace(" . $visualGallery","")
php_without_block=php_without_block[:main_start]+main_statement_new+php_without_block[main_end:]

content_map_marker="    $contentMap=["
if php_without_block.count(content_map_marker)!=1:
    raise RuntimeError("Could not uniquely locate the information-page content map.")
php_with_reviews=php_without_block.replace(content_map_marker,review_block+"\n\n\n\n    $contentMap=[",1)

placeholder_loop="    if ($slug !== 'o-kompanii') foreach ($contentMap[$slug] as $item) $main .= sgp_placeholder_section($item,($slug==='raboty'||$slug==='proekty')?'gallery':'text');"
if php_with_reviews.count(placeholder_loop)!=1:
    raise RuntimeError("Could not uniquely locate the /otzyvy/ placeholder loop.")
review_route="""    if ($slug === 'otzyvy') {
        $pageTitle = 'Демонстрационные отзывы о работах — Строй Гарант';
        $pageDescription = 'Подборка демонстрационных примеров отзывов по направлениям работ. Тексты и оценки предназначены для показа оформления раздела и не являются реальными отзывами клиентов.';
        $pageHeroTitle = 'Отзывы о работах';
        $pageHeroEyebrow = 'СТРОЙ ГАРАНТ · ДЕМОНСТРАЦИОННЫЕ ОТЗЫВЫ';
        $pageHeroIntro = 'Ниже собраны демонстрационные примеры по разным направлениям работ. Каждый пример сопровождается тематической иллюстрацией и условной оценкой.';
        $pageHeroImage = '';
        $pageRobots = 'noindex,follow';
        $pageStylesheetUrl = '/css/internal-pages.css?v=20261207-demo-reviews1';
        $main = $visualGallery;
    } elseif ($slug !== 'o-kompanii') foreach ($contentMap[$slug] as $item) $main .= sgp_placeholder_section($item,($slug==='raboty'||$slug==='proekty')?'gallery':'text');"""
php_after=php_with_reviews.replace(placeholder_loop,review_route,1)
if "$visualGallery" in php_after[php_after.find("if ($category===null)"):php_after.find("} elseif ($section==='info')")]:
    raise RuntimeError("The source catalogue still references the reviews gallery.")
if php_after.count("$objectVisuals = [")!=1 or php_after.count("$demoReviewTexts = [")!=1:
    raise RuntimeError("Review data was not moved exactly once.")
if php_after.count("$visualGallery = '<section class=\"sg-demo-reviews\"")!=1:
    raise RuntimeError("Review gallery renderer was not moved exactly once.")
if "sg-demo-reviews" not in css.decode("utf-8-sig") or "sg-demo-review__stars" not in css.decode("utf-8-sig"):
    raise RuntimeError("Existing review styles are missing from internal-pages.css.")

php_after_bytes=php_after.encode("utf-8")
after_sha=sha(php_after_bytes)
if after_sha==before_sha:
    raise RuntimeError("The PHP file did not change.")
artifacts=Path(os.environ["CLOUD_TASK_ARTIFACTS"])
artifacts.mkdir(parents=True,exist_ok=True)
(artifacts/"site-page-router.php.original").write_bytes(php_before)
(artifacts/"site-page-router.php.new").write_bytes(php_after_bytes)

stamp=datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
backup_path=f"private-backups/site-page-router.php.{stamp}.{before_sha[:10]}.bak"
if api.exists(backup_path):
    raise RuntimeError("The intended backup path already exists.")
api.copy("site-page-router.php",backup_path,create_parents=True)
backup_sha=remote_sha(backup_path)
if backup_sha!=before_sha:
    raise RuntimeError(f"Remote backup verification failed: expected {before_sha}, got {backup_sha}")

uploaded=False
upload_result=None
rollback_result={"attempted":False,"succeeded":False}
browser_results={}
console_errors=[]
local_request_failures=[]
screenshots={}
try:
    upload_result=api.upload_file(
        "site-page-router.php",
        artifacts/"site-page-router.php.new",
        overwrite=True,
        expected_target_sha256=before_sha
    )
    uploaded=True
    actual_sha=remote_sha("site-page-router.php")
    if actual_sha!=after_sha:
        raise RuntimeError(f"Post-upload SHA-256 mismatch: expected {after_sha}, got {actual_sha}")

    with sync_playwright() as p:
        browser=p.chromium.launch(headless=True,channel="chrome")
        for label,viewport in [("desktop",{"width":1440,"height":1200}),("mobile",{"width":390,"height":844})]:
            for path in ["/uslugi/","/otzyvy/"]:
                page=browser.new_page(viewport=viewport,device_scale_factor=1)
                page.on("pageerror",lambda exc: console_errors.append(str(exc)))
                page.on("requestfailed",lambda req: local_request_failures.append({"url":req.url,"failure":req.failure}) if req.url.startswith("https://stroy-garant1.ru/") else None)
                response=page.goto("https://stroy-garant1.ru"+path,wait_until="domcontentloaded",timeout=60000)
                page.wait_for_timeout(1100)
                if path=="/otzyvy/":
                    page.locator(".sg-demo-review img").evaluate_all("(imgs)=>imgs.forEach((img)=>{img.loading='eager';})")
                    page.wait_for_function(
                        "() => Array.from(document.querySelectorAll('.sg-demo-review img')).every(img=>img.complete)",
                        timeout=60000
                    )
                    page.wait_for_timeout(250)
                review_count=page.locator(".sg-demo-review").count()
                route_data={
                    "http":response.status if response else None,
                    "title":page.title(),
                    "h1":page.locator("h1").all_text_contents(),
                    "review_sections":page.locator(".sg-demo-reviews").count(),
                    "review_cards":review_count,
                    "rating_rows":page.locator(".sg-demo-review__rating").count(),
                    "star_rows":page.locator(".sg-demo-review__stars").count(),
                    "image_count":page.locator(".sg-demo-review img").count(),
                    "image_failures":page.locator(".sg-demo-review img").evaluate_all("(imgs)=>imgs.filter(img=>!img.complete || img.naturalWidth===0).map(img=>img.src)"),
                    "demo_notice_present":page.locator(".sg-demo-reviews__notice").count()==1 and DISCLOSURE in page.locator(".sg-demo-reviews__notice").inner_text(),
                    "filler_placeholder_count":page.get_by_text("Раздел подготовлен к наполнению.",exact=True).count(),
                    "horizontal_overflow":page.evaluate("document.documentElement.scrollWidth > document.documentElement.clientWidth"),
                    "first_review_grid_columns":page.locator(".sg-demo-review").first.evaluate("(el)=>getComputedStyle(el).gridTemplateColumns") if review_count else None,
                    "first_review_image_left_of_text":page.locator(".sg-demo-review").first.evaluate("(el)=>{const a=el.querySelector('.sg-object-row__image').getBoundingClientRect();const b=el.querySelector('.sg-object-row__content').getBoundingClientRect();return a.left < b.left+1 && a.top <= b.top+1}") if review_count else None,
                }
                browser_results[f"{label}:{path}"]=route_data
                if label=="desktop" and path=="/otzyvy/":
                    shot=artifacts/"reviews-moved-desktop.png"
                    page.screenshot(path=str(shot),full_page=True)
                    screenshots["desktop"]=shot.name
                if label=="mobile" and path=="/otzyvy/":
                    shot=artifacts/"reviews-moved-mobile.png"
                    page.screenshot(path=str(shot),full_page=True)
                    screenshots["mobile"]=shot.name
                page.close()
        browser.close()

    errors=[]
    for key,item in browser_results.items():
        if item["http"]!=200: errors.append(f"{key}: expected HTTP 200, got {item['http']}")
        if item["horizontal_overflow"]: errors.append(f"{key}: horizontal overflow")
    for mode in ["desktop","mobile"]:
        src=browser_results[f"{mode}:/uslugi/"]
        dst=browser_results[f"{mode}:/otzyvy/"]
        if src["review_cards"]!=0 or src["review_sections"]!=0:
            errors.append(f"{mode}: reviews still appear on /uslugi/")
        if dst["review_cards"]!=20 or dst["review_sections"]!=1:
            errors.append(f"{mode}: expected 20 reviews in one section on /otzyvy/")
        if dst["rating_rows"]!=20 or dst["star_rows"]!=20:
            errors.append(f"{mode}: expected 20 rating rows and 20 five-star rows")
        if dst["image_count"]!=20 or dst["image_failures"]:
            errors.append(f"{mode}: themed review images missing or not loaded")
        if not dst["demo_notice_present"]:
            errors.append(f"{mode}: explicit demonstration disclosure missing")
        if dst["filler_placeholder_count"]!=0:
            errors.append(f"{mode}: placeholder copy remains on /otzyvy/")
        if dst["first_review_image_left_of_text"] is not True:
            errors.append(f"{mode}: review image is not positioned before text")
    if len(re.split(r"\s+",browser_results["desktop:/otzyvy/"]["first_review_grid_columns"] or ""))<2:
        errors.append("desktop: review layout is not two columns")
    if len(re.split(r"\s+",browser_results["mobile:/otzyvy/"]["first_review_grid_columns"] or ""))!=1:
        errors.append("mobile: review layout is not a single column")
    if console_errors:
        errors.append("browser page errors: "+ "; ".join(console_errors[:5]))
    if local_request_failures:
        errors.append("failed same-site requests: "+ "; ".join(x["url"] for x in local_request_failures[:5]))

    report={
      "status":"success" if not errors else "failed",
      "handler":{"version":(handler.get("capabilities",{}).get("handler",{}) or {}).get("version"),"site_files_api_reachable":True},
      "changes":{
        "site-page-router.php":{"bytes_before":len(php_before),"bytes_after":len(php_after_bytes),"sha256_before":before_sha,"sha256_after":after_sha,"backup":backup_path,"backup_sha256":backup_sha,"upload":upload_result},
        "css/internal-pages.css":{"changed":False,"sha256":css_sha,"review_styles_reused":True}
      },
      "movement":{"from":"/uslugi/","to":"/otzyvy/","review_count":20,"images":20,"stars_per_review":5,"source_reviews_removed":True,"destination_placeholders_removed":True,"demo_disclosure_preserved":True},
      "browser":browser_results,
      "screenshots":screenshots,
      "browser_page_errors":console_errors,
      "browser_same_site_request_failures":local_request_failures,
      "database_modified":False,
      "errors":errors
    }
    (artifacts/"move-demo-reviews-report.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
    print("MOVE_DEMO_REVIEWS_STATUS="+report["status"].upper())
    print(json.dumps({"changes":report["changes"],"movement":report["movement"],"browser":browser_results,"errors":errors},ensure_ascii=False,indent=2))
    if errors:
        raise RuntimeError("Post-deployment browser QA failed: "+ "; ".join(errors))
except Exception as exc:
    if uploaded:
        try:
            current_sha=remote_sha("site-page-router.php")
            backup_bytes=api.read_bytes(backup_path)
            if sha(backup_bytes)!=before_sha:
                raise RuntimeError("Backup bytes no longer match the original file.")
            api.upload_file(
                "site-page-router.php",
                io.BytesIO(backup_bytes),
                overwrite=True,
                expected_target_sha256=current_sha
            )
            restored_sha=remote_sha("site-page-router.php")
            rollback_result={"attempted":True,"succeeded":restored_sha==before_sha,"restored_sha256":restored_sha}
        except Exception as rollback_exc:
            rollback_result={"attempted":True,"succeeded":False,"error":str(rollback_exc)}
    failure={
      "status":"failed",
      "error":str(exc),
      "uploaded":uploaded,
      "backup_path":backup_path if "backup_path" in locals() else None,
      "rollback":rollback_result,
      "browser":browser_results,
      "browser_page_errors":console_errors,
      "browser_same_site_request_failures":local_request_failures,
      "database_modified":False
    }
    (artifacts/"move-demo-reviews-failure.json").write_text(json.dumps(failure,ensure_ascii=False,indent=2),encoding="utf-8")
    print("MOVE_DEMO_REVIEWS_STATUS=FAILED")
    print(json.dumps(failure,ensure_ascii=False,indent=2))
    raise
