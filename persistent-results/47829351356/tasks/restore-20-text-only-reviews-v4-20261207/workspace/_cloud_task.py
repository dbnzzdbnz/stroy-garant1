from __future__ import annotations
import hashlib, json, os, re, shutil, subprocess, sys, tempfile, traceback
from pathlib import Path
from playwright.sync_api import sync_playwright
sys.path.insert(0,os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient
api=SiteFilesApiClient.from_environment()
ROUTER="site-page-router.php"
CSS="css/internal-pages.css"
SOURCE_BACKUP="private-backups/production-review-cleanup-site-page-router-php-20261207.bak"
EXPECTED_CURRENT_ROUTER="ac493186a884f6cd0366bae565e9a7bd615d2a7a3474e7eeae82b2b06819ad65"
EXPECTED_BACKUP="4e4f1e11ade53946ba357e7353a09b9a506e2fd0206bec1d46dd632a1a87ddd5"
EXPECTED_CURRENT_CSS="7620efdb368d8a7fe0441785e4856b5fc01e258dde337e17f2b3338a84ddd521"
EXPECTED_HOMEPAGE="cfca4faf4dc336bf9fb6a24d05c34b5e470243d5e01925cff447c8f7fe8c3ab6"
CSS_MARKER="SG_RESTORED_TEXT_ONLY_REVIEWS_20261207"
DISCLOSURE="Демонстрационные отзывы. Тексты и оценки ниже придуманы для показа оформления раздела. Они не являются реальными отзывами клиентов, подтверждёнными заказами или фактическим рейтингом компании."

artifacts=Path(os.environ["CLOUD_TASK_ARTIFACTS"])
artifacts.mkdir(parents=True,exist_ok=True)
report={
 "status":"running","site":"https://stroy-garant1.ru/otzyvy/",
 "database_accessed":False,"database_modified":False,
 "files_modified":[],"backups":{},"before":{},"after":{},
 "restore":{"review_count":20,"images":0,"svg_icons":True,"disclosure":True},
 "browser_qa":{},"rollback_performed":False
}
originals={}
new_files={}
written=[]

def sha(data:bytes)->str:
    return hashlib.sha256(data).hexdigest()

def remote_hash(path:str)->str:
    value=api.hash(path).get("sha256")
    if not isinstance(value,str) or not re.fullmatch(r"[a-f0-9]{64}",value):
        raise RuntimeError(f"Could not verify SHA-256 for {path}")
    return value

def upload(path:str,data:bytes,expected_sha:str):
    tmp=Path(tempfile.mkstemp(prefix="review-restore-",suffix=Path(path).suffix)[1])
    try:
        tmp.write_bytes(data)
        return api.upload_file(path,tmp,overwrite=True,expected_target_sha256=expected_sha,create_parents=False,chunk_bytes=262144)
    finally:
        tmp.unlink(missing_ok=True)

try:
    caps=api.capabilities(refresh=True)
    features=caps.get("features",{}) if isinstance(caps,dict) else {}
    if not isinstance(features,dict) or features.get("resumable_upload") is not True:
        raise RuntimeError("Resumable upload capability unavailable.")

    current_router=api.read_bytes(ROUTER)
    current_css=api.read_bytes(CSS)
    home=api.read_bytes("index.php")
    current_router_sha=sha(current_router)
    current_css_sha=sha(current_css)
    home_sha=sha(home)
    if current_router_sha!=EXPECTED_CURRENT_ROUTER:
        raise RuntimeError("Live site-page-router.php changed since audit; nothing modified.")
    if current_css_sha!=EXPECTED_CURRENT_CSS:
        raise RuntimeError("internal-pages.css changed since audit; nothing modified.")
    if home_sha!=EXPECTED_HOMEPAGE:
        raise RuntimeError("Homepage index.php changed since cleanup audit; nothing modified.")

    report["before"]={
        ROUTER:{"size":len(current_router),"sha256":current_router_sha},
        CSS:{"size":len(current_css),"sha256":current_css_sha},
        "index.php":{"size":len(home),"sha256":home_sha}
    }
    home_text=home.decode("utf-8-sig",errors="replace")
    if "ИИ‑иллюстрация · не фото заказчика" in home_text or "Макет текста" in home_text:
        raise RuntimeError("The homepage labels previously requested for removal have reappeared.")

    restored_router=api.read_bytes(SOURCE_BACKUP)
    backup_sha=sha(restored_router)
    if backup_sha!=EXPECTED_BACKUP:
        raise RuntimeError("Preserved router backup checksum mismatch.")
    router_text=restored_router.decode("utf-8-sig",errors="replace")
    if router_text.count("$objectVisuals = [")!=1 or router_text.count("$demoReviewTexts = [")!=1:
        raise RuntimeError("Preserved router does not contain one unique 20-review data block.")
    if "sg-demo-review" not in router_text or "Демонстрационные отзывы." not in router_text or "не являются реальными отзывами клиентов" not in router_text:
        raise RuntimeError("Preserved router review renderer/disclosure is incomplete.")
    if "ИИ‑иллюстрация · не фото заказчика" in router_text or "Макет текста" in router_text:
        raise RuntimeError("The preserved router contains a review label that was requested to be removed.")
    if router_text.count("if ($slug === 'otzyvy')")!=1 or "$main = $visualGallery;" not in router_text:
        raise RuntimeError("The preserved route does not map /otzyvy/ to the review gallery.")

    renderer_start_token='        $visualGallery = \'<section class="sg-demo-reviews"'
    renderer_start=router_text.find(renderer_start_token)
    renderer_end_token="        $visualGallery .= '</div></section>';"
    renderer_end=router_text.find(renderer_end_token,renderer_start)
    if renderer_start<0 or renderer_end<0:
        raise RuntimeError("Could not locate exact restored review renderer.")
    renderer_end += len(renderer_end_token)
    old_renderer=router_text[renderer_start:renderer_end]
    if old_renderer.count("foreach ($objectVisuals as $index => $object)")!=1 or "$demoReviewTexts[$index]" not in old_renderer:
        raise RuntimeError("Expected 20-review renderer structure was not found.")

    new_renderer = r'''        $visualGallery = '<section class="sg-demo-reviews" aria-labelledby="sg-demo-reviews-title"><div class="sg-demo-reviews__header"><span class="sg-eyebrow sg-eyebrow--dark">ОТЗЫВЫ И ОПЫТ СОТРУДНИЧЕСТВА</span><h2 id="sg-demo-reviews-title">Примеры отзывов по направлениям работ</h2><p>Подборка тематических примеров показывает, как можно описать задачи и впечатления от выполненных работ.</p></div><p class="sg-demo-reviews__notice"><strong>Демонстрационные отзывы.</strong> Тексты и оценки ниже придуманы для показа оформления раздела. Они не являются реальными отзывами клиентов, подтверждёнными заказами или фактическим рейтингом компании.</p><div class="sg-demo-reviews__list">';
        foreach ($objectVisuals as $index => $object) {
            $number = str_pad((string)($index + 1), 2, '0', STR_PAD_LEFT);
            $review = $demoReviewTexts[$index] ?? '';
            $visualGallery .= '<article class="sg-object-row sg-demo-review sg-demo-review--text" style="grid-template-columns:minmax(0,1fr)"><div class="sg-object-row__content"><div class="sg-demo-review__meta"><span class="sg-demo-review__index">' . $number . '</span><div class="sg-demo-review__rating" aria-label="Пять из пяти, условная демонстрационная оценка"><span class="sg-demo-review__stars" aria-hidden="true"><svg viewBox="0 0 24 24"><path d="M12 2.7 14.8 8.4 21.1 9.3 16.55 13.75 17.62 20 12 17.05 6.38 20l1.07-6.25L2.9 9.3l6.3-.9Z"/></svg><svg viewBox="0 0 24 24"><path d="M12 2.7 14.8 8.4 21.1 9.3 16.55 13.75 17.62 20 12 17.05 6.38 20l1.07-6.25L2.9 9.3l6.3-.9Z"/></svg><svg viewBox="0 0 24 24"><path d="M12 2.7 14.8 8.4 21.1 9.3 16.55 13.75 17.62 20 12 17.05 6.38 20l1.07-6.25L2.9 9.3l6.3-.9Z"/></svg><svg viewBox="0 0 24 24"><path d="M12 2.7 14.8 8.4 21.1 9.3 16.55 13.75 17.62 20 12 17.05 6.38 20l1.07-6.25L2.9 9.3l6.3-.9Z"/></svg><svg viewBox="0 0 24 24"><path d="M12 2.7 14.8 8.4 21.1 9.3 16.55 13.75 17.62 20 12 17.05 6.38 20l1.07-6.25L2.9 9.3l6.3-.9Z"/></svg></span><span class="sg-demo-review__score">5/5 · условная оценка</span></div></div><div class="sg-demo-review__topic"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M20 11.5a7.5 7.5 0 0 1-7.5 7.5H6l-3 2v-6a7.5 7.5 0 1 1 17-3.5Z"/><path d="M8 11h8M8 14.5h5"/></svg><span>' . sgp_escape($object['title']) . '</span></div><blockquote class="sg-demo-review__quote">«' . sgp_escape($review) . '»</blockquote></div></article>';
        }
        $visualGallery .= '</div></section>';'''

    router_text=router_text[:renderer_start]+new_renderer+router_text[renderer_end:]
    route_start=router_text.find("if ($slug === 'otzyvy') {")
    route_end=router_text.find("} elseif ($slug === 'raboty')",route_start)
    if route_start<0 or route_end<0:
        raise RuntimeError("Could not isolate the /otzyvy/ route for stylesheet cache busting.")
    route_segment=router_text[route_start:route_end]
    updated_segment,n=re.subn(r"(\$pageStylesheetUrl\s*=\s*['\"][^'\"]*\?v=)[^'\"]+(['\"]\s*;)",r"\g<1>20261207-text-reviews2\2",route_segment,count=1)
    if n==0:
        updated_segment=route_segment.replace("$main = $visualGallery;","$pageStylesheetUrl = '/css/internal-pages.css?v=20261207-text-reviews2';\n        $main = $visualGallery;",1)
    router_text=router_text[:route_start]+updated_segment+router_text[route_end:]
    if router_text.count("$objectVisuals = [")!=1 or router_text.count("$demoReviewTexts = [")!=1:
        raise RuntimeError("Review data arrays were changed unexpectedly.")
    if router_text.count("foreach ($objectVisuals as $index => $object)")!=1:
        raise RuntimeError("Review renderer does not loop exactly once.")
    if router_text.count("sg-demo-review--text")!=1:
        raise RuntimeError("Text-only review renderer marker missing.")
    if "Макет текста" in router_text or "ИИ‑иллюстрация · не фото заказчика" in router_text:
        raise RuntimeError("The forbidden labels reappeared in restored router.")
    render_end=router_text.find("$portfolioFiles",renderer_start)
    review_render=router_text[renderer_start:render_end]
    if "<img" in review_render or "assets/" in review_render:
        raise RuntimeError("The new /otzyvy/ review renderer contains a photographic asset.")

    router_bytes=(b"\xef\xbb\xbf" if restored_router.startswith(b"\xef\xbb\xbf") else b"")+router_text.encode("utf-8")
    css_text=current_css.decode("utf-8-sig",errors="replace")
    if CSS_MARKER in css_text:
        raise RuntimeError("Text-only review CSS patch already exists.")
    if ".sg-demo-reviews__notice" not in css_text or ".sg-demo-review__quote" not in css_text:
        raise RuntimeError("Existing review styles are missing; refusing stylesheet update.")

    css_append = r'''

/* SG_RESTORED_TEXT_ONLY_REVIEWS_20261207 */
.sg-demo-review--text {
  display: grid;
  grid-template-columns: minmax(0, 1fr);
  min-height: 0;
  align-items: stretch;
  border: 1px solid #e1eadf;
  border-radius: 18px;
  background: #fff;
  box-shadow: 0 10px 28px rgba(18, 54, 31, .06);
}
.sg-demo-review--text .sg-object-row__content {
  min-width: 0;
  padding: clamp(18px, 2.8vw, 28px);
}
.sg-demo-review__meta {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 14px;
}
.sg-demo-review__index {
  color: #76916a;
  font-size: 11px;
  font-weight: 900;
  letter-spacing: .14em;
}
.sg-demo-review--text .sg-demo-review__rating {
  display: inline-flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 9px;
  margin: 0;
}
.sg-demo-review--text .sg-demo-review__stars {
  display: inline-flex;
  align-items: center;
  gap: 3px;
  color: #d3a13a;
  font-size: 0;
  line-height: 1;
}
.sg-demo-review--text .sg-demo-review__stars svg {
  display: block;
  width: 15px;
  height: 15px;
  fill: currentColor;
}
.sg-demo-review--text .sg-demo-review__score {
  color: #7b897d;
  font-size: 11px;
  font-weight: 750;
}
.sg-demo-review--text .sg-demo-review__topic {
  display: flex;
  align-items: center;
  gap: 10px;
  margin: 0 0 13px;
  color: #254a30;
  font-size: 16px;
  font-weight: 850;
  line-height: 1.35;
}
.sg-demo-review--text .sg-demo-review__topic svg {
  display: block;
  flex: 0 0 20px;
  width: 20px;
  height: 20px;
  color: #6b9657;
}
.sg-demo-review--text .sg-demo-review__quote {
  margin: 0;
  padding: 0 0 0 17px;
  border: 0;
  border-left: 3px solid #dce9d5;
  color: #53665a;
  font-size: 14px;
  line-height: 1.7;
}
.sg-demo-review--text .sg-demo-review__quote::before,
.sg-demo-review--text .sg-demo-review__quote::after {
  content: none;
}
@media (max-width: 640px) {
  .sg-demo-review--text .sg-object-row__content {
    padding: 18px 17px 20px;
  }
  .sg-demo-review__meta {
    align-items: flex-start;
  }
  .sg-demo-review--text .sg-demo-review__topic {
    font-size: 15px;
  }
}
'''
    css_text += "\n\n" + css_append
    css_bytes=(b"\xef\xbb\xbf" if current_css.startswith(b"\xef\xbb\xbf") else b"")+css_text.encode("utf-8")

    title_start=router_text.find("$objectVisuals = [")
    title_end=router_text.find("];",title_start)
    topic_count=len(re.findall(r"\['title'=>'",router_text[title_start:title_end]))
    if topic_count!=20:
        raise RuntimeError("The preserved review dataset does not contain exactly 20 topics.")
    if "Демонстрационные отзывы." not in router_text or "не являются реальными отзывами клиентов" not in router_text:
        raise RuntimeError("Demonstration disclosure is missing from restored route.")

    php=shutil.which("php")
    if not php:
        raise RuntimeError("PHP CLI unavailable; no live changes made.")
    with tempfile.NamedTemporaryFile(prefix="reviews-router-lint-",suffix=".php",delete=False) as f:
        lint_router=Path(f.name)
        f.write(router_bytes)
    try:
        lint=subprocess.run([php,"-l",str(lint_router)],capture_output=True,text=True,timeout=60)
        report["php_lint"]={"returncode":lint.returncode,"stdout":lint.stdout.strip(),"stderr":lint.stderr.strip()}
        if lint.returncode!=0:
            raise RuntimeError("Restored router PHP lint failed.")
    finally:
        lint_router.unlink(missing_ok=True)

    backup_paths={
        ROUTER:"private-backups/reviews-recovery-20261207-site-page-router-current.bak",
        CSS:"private-backups/reviews-recovery-20261207-internal-pages-current.bak"
    }
    for path,bpath in backup_paths.items():
        if api.exists(bpath):
            raise RuntimeError("Recovery backup target already exists: "+bpath)
        api.copy(path,bpath,create_parents=True)
        expected=sha(current_router if path==ROUTER else current_css)
        actual=remote_hash(bpath)
        if actual!=expected:
            raise RuntimeError("Current-version backup failed checksum verification: "+path)
        report["backups"][path]={"path":bpath,"sha256":actual,"verified":True}
    report["backups"]["recovery_source"]={"path":SOURCE_BACKUP,"sha256":backup_sha,"verified":True}

    new_files={ROUTER:router_bytes,CSS:css_bytes}
    originals={ROUTER:current_router,CSS:current_css}
    for path,payload in new_files.items():
        (artifacts/(path.replace("/","_")+".new")).write_bytes(payload)
    (artifacts/"site-page-router.php.original").write_bytes(current_router)
    (artifacts/"css-internal-pages.css.original").write_bytes(current_css)

    for path in (ROUTER,CSS):
        expected=current_router_sha if path==ROUTER else current_css_sha
        if remote_hash(path)!=expected:
            raise RuntimeError("Live source changed before publish: "+path)
        upload(path,new_files[path],expected)
        actual=remote_hash(path)
        if actual!=sha(new_files[path]):
            raise RuntimeError("Post-upload hash mismatch: "+path)
        written.append(path)
        report["after"][path]={"size":len(new_files[path]),"sha256":actual,"readback_sha256":sha(api.read_bytes(path)),"read_back_verified":True}
    report["files_modified"]=[ROUTER,CSS]

    console_errors=[]
    page_errors=[]
    checks={}
    with sync_playwright() as p:
        browser=p.chromium.launch(channel="chrome",headless=True)
        for mode,viewport in [("desktop",{"width":1440,"height":1100}),("mobile",{"width":390,"height":844})]:
            context=browser.new_context(viewport=viewport,device_scale_factor=1,extra_http_headers={"Cache-Control":"no-cache","Pragma":"no-cache"})
            page=context.new_page()
            page.on("console",lambda msg: console_errors.append(msg.text) if msg.type=="error" else None)
            page.on("pageerror",lambda exc: page_errors.append(str(exc)))
            for key,url in [("reviews","https://stroy-garant1.ru/otzyvy/?sg-restore-reviews=20261207"),("home","https://stroy-garant1.ru/?sg-restore-reviews=20261207"),("services","https://stroy-garant1.ru/uslugi/")]:
                response=page.goto(url,wait_until="domcontentloaded",timeout=60000)
                page.wait_for_timeout(500)
                item={"http":None if response is None else response.status,"title":page.title()}
                if item["http"]!=200:
                    raise RuntimeError(f"{mode}/{key} returned HTTP {item['http']}")
                if key=="reviews":
                    cards=page.locator(".sg-demo-review")
                    notice=page.locator(".sg-demo-reviews__notice")
                    item.update({
                        "review_sections":page.locator(".sg-demo-reviews").count(),
                        "review_cards":cards.count(),
                        "review_topics":page.locator(".sg-demo-review__topic").count(),
                        "review_quotes":page.locator(".sg-demo-review__quote").count(),
                        "svg_star_icons":page.locator(".sg-demo-review__stars svg").count(),
                        "svg_topic_icons":page.locator(".sg-demo-review__topic svg").count(),
                        "photos_inside_reviews":page.locator(".sg-demo-review img, .sg-demo-review picture, .sg-demo-review video").count(),
                        "demo_disclosure_present":notice.count()==1 and DISCLOSURE in notice.inner_text(),
                        "forbidden_ai_caption_count":page.get_by_text("ИИ‑иллюстрация · не фото заказчика",exact=False).count(),
                        "forbidden_mock_label_count":page.get_by_text("Макет текста",exact=False).count(),
                        "horizontal_overflow":page.evaluate("document.documentElement.scrollWidth > document.documentElement.clientWidth")
                    })
                    if item["review_sections"]!=1 or item["review_cards"]!=20 or item["review_topics"]!=20 or item["review_quotes"]!=20:
                        raise RuntimeError(f"{mode}: expected 20 text review cards, got "+json.dumps(item,ensure_ascii=False))
                    if item["svg_star_icons"]!=100 or item["svg_topic_icons"]!=20:
                        raise RuntimeError(f"{mode}: expected 100 SVG stars and 20 SVG topic icons.")
                    if item["photos_inside_reviews"]!=0:
                        raise RuntimeError(f"{mode}: photos found in restored review cards.")
                    if not item["demo_disclosure_present"]:
                        raise RuntimeError(f"{mode}: demo disclosure missing.")
                    if item["forbidden_ai_caption_count"] or item["forbidden_mock_label_count"]:
                        raise RuntimeError(f"{mode}: a previously removed label reappeared.")
                    if item["horizontal_overflow"]:
                        raise RuntimeError(f"{mode}: horizontal overflow.")
                    if mode=="desktop":
                        page.screenshot(path=str(artifacts/"otzyvy-restored-desktop.png"),full_page=True)
                    if mode=="mobile":
                        page.screenshot(path=str(artifacts/"otzyvy-restored-mobile.png"),full_page=True)
                elif key=="home":
                    item.update({
                        "homepage_review_cards":page.locator("#reviews .review-card").count(),
                        "old_ai_caption_count":page.get_by_text("ИИ‑иллюстрация · не фото заказчика",exact=False).count(),
                        "old_mock_label_count":page.get_by_text("Макет текста",exact=False).count(),
                        "reviews_details_href":page.locator("#reviews a.btn--shine").get_attribute("href") if page.locator("#reviews a.btn--shine").count()==1 else None
                    })
                    if item["old_ai_caption_count"] or item["old_mock_label_count"] or item["reviews_details_href"]!="/otzyvy/":
                        raise RuntimeError("Homepage label/CTA regression detected.")
                else:
                    item["review_cards_on_services_page"]=page.locator(".sg-demo-review, .review-card").count()
                    if item["review_cards_on_services_page"]!=0:
                        raise RuntimeError("Review content has leaked back to /uslugi/.")
                checks[f"{mode}:{key}"]=item
            context.close()
        browser.close()
    if page_errors:
        raise RuntimeError("Browser page errors: "+" | ".join(page_errors[:8]))
    report["browser_qa"]={"checks":checks,"page_errors":page_errors,"console_errors":console_errors[:20],"status":"success"}
    report["status"]="success"

except Exception as exc:
    report["status"]="failed"
    report["error"]=type(exc).__name__+": "+str(exc)
    report["traceback"]=traceback.format_exc()[-8000:]
    rollback=[]
    for path in reversed(written):
        try:
            expected_payload=sha(new_files[path])
            current=remote_hash(path)
            if current!=expected_payload:
                rollback.append({"path":path,"restored":False,"reason":"live hash no longer matches this task payload"})
                continue
            upload(path,originals[path],current)
            rollback.append({"path":path,"restored":remote_hash(path)==sha(originals[path])})
        except Exception as rollback_exc:
            rollback.append({"path":path,"restored":False,"error":type(rollback_exc).__name__+": "+str(rollback_exc)[:200]})
    report["rollback_performed"]=any(x.get("restored") for x in rollback)
    report["rollback"]=rollback

(artifacts/"reviews-page-restoration-report.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
print("REVIEWS_PAGE_RESTORATION="+report["status"].upper())
print(json.dumps(report,ensure_ascii=False,indent=2))
if report["status"]!="success":
    raise RuntimeError(report.get("error","Unknown reviews restoration error"))

main()