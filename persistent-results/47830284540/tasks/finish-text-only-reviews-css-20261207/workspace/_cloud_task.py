from __future__ import annotations
import hashlib,io,json,os,sys,traceback
from pathlib import Path
from playwright.sync_api import sync_playwright
sys.path.insert(0,os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient
api=SiteFilesApiClient.from_environment()
CSS="css/internal-pages.css"
ROUTER="site-page-router.php"
EXPECTED_CSS="7620efdb368d8a7fe0441785e4856b5fc01e258dde337e17f2b3338a84ddd521"
EXPECTED_ROUTER="19815422f38c88c8f527c2713a20195f8ef3a962c22f9254e6c125584217a461"
EXPECTED_HOME="cfca4faf4dc336bf9fb6a24d05c34b5e470243d5e01925cff447c8f7fe8c3ab6"
MARKER="SG_RESTORED_TEXT_ONLY_REVIEWS_20261207"
report={"status":"running","database_accessed":False,"database_modified":False,"site_files_modified":False,"backups":{},"before":{},"after":{},"browser_qa":{},"rollback_performed":False}
written=False
old=b""
new=b""

def sha(data:bytes)->str:
    return hashlib.sha256(data).hexdigest()

try:
    caps=api.capabilities(refresh=True)
    if caps.get("features",{}).get("resumable_upload") is not True:
        raise RuntimeError("Resumable upload capability unavailable.")
    old=api.read_bytes(CSS)
    router=api.read_bytes(ROUTER)
    home=api.read_bytes("index.php")
    old_sha=sha(old)
    router_sha=sha(router)
    home_sha=sha(home)
    if old_sha!=EXPECTED_CSS:
        raise RuntimeError("internal-pages.css changed since the partial-deployment audit; no write made.")
    if router_sha!=EXPECTED_ROUTER:
        raise RuntimeError("site-page-router.php changed since the partial-deployment audit; no write made.")
    if home_sha!=EXPECTED_HOME:
        raise RuntimeError("Homepage index.php changed since the cleanup; no write made.")
    route_text=router.decode("utf-8-sig",errors="replace")
    if "/css/internal-pages.css?v=20261207-text-reviews2" not in route_text:
        raise RuntimeError("The live /otzyvy/ route does not reference the new stylesheet cache key.")
    if "$main = $visualGallery;" not in route_text or "sg-demo-review--text" not in route_text:
        raise RuntimeError("The restored text-only review renderer is not present.")
    if MARKER in old.decode("utf-8-sig",errors="replace"):
        raise RuntimeError("The text-only CSS patch is already present; no duplicate styles will be added.")
    report["before"]={CSS:{"size":len(old),"sha256":old_sha},ROUTER:{"size":len(router),"sha256":router_sha},"index.php":{"size":len(home),"sha256":home_sha}}
    css_text=old.decode("utf-8-sig",errors="replace")
    css_append=r"""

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
"""
    css_text += "\n\n"+css_append
    new=(b"\xef\xbb\xbf" if old.startswith(b"\xef\xbb\xbf") else b"")+css_text.encode("utf-8")
    new_sha=sha(new)
    backup_path="private-backups/reviews-recovery-20261207-internal-pages-current.bak"
    backup_sha=sha(api.read_bytes(backup_path))
    if backup_sha!=old_sha:
        raise RuntimeError("Verified CSS backup does not match the pre-restoration stylesheet.")
    report["backups"][CSS]={"path":backup_path,"sha256":backup_sha,"verified":True}
    out=Path(os.environ["CLOUD_TASK_ARTIFACTS"])
    out.mkdir(parents=True,exist_ok=True)
    (out/"css-internal-pages.css.new").write_bytes(new)
    # Use BytesIO directly; do not unlink an open temporary file on Windows.
    stream=io.BytesIO(new)
    result=api.upload_file(CSS,stream,overwrite=True,expected_target_sha256=old_sha,create_parents=False,chunk_bytes=262144)
    written=True
    actual=api.hash(CSS).get("sha256")
    if actual!=new_sha:
        raise RuntimeError("CSS post-upload SHA-256 mismatch.")
    readback=api.read_bytes(CSS)
    if sha(readback)!=new_sha:
        raise RuntimeError("CSS read-back verification failed.")
    report["after"][CSS]={"size":len(readback),"sha256":new_sha,"read_back_verified":True,"upload":result}
    report["site_files_modified"]=True

    checks={}
    console_errors=[]
    page_errors=[]
    with sync_playwright() as p:
        browser=p.chromium.launch(channel="chrome",headless=True)
        for mode,viewport in [("desktop",{"width":1440,"height":1100}),("mobile",{"width":390,"height":844})]:
            context=browser.new_context(viewport=viewport,device_scale_factor=1,extra_http_headers={"Cache-Control":"no-cache","Pragma":"no-cache"})
            page=context.new_page()
            page.on("console",lambda msg: console_errors.append(msg.text) if msg.type=="error" else None)
            page.on("pageerror",lambda exc: page_errors.append(str(exc)))
            response=page.goto("https://stroy-garant1.ru/otzyvy/?sg-css-check=20261207",wait_until="domcontentloaded",timeout=60000)
            page.wait_for_timeout(500)
            item={
                "http":None if response is None else response.status,
                "review_sections":page.locator(".sg-demo-reviews").count(),
                "review_cards":page.locator(".sg-demo-review--text").count(),
                "review_quotes":page.locator(".sg-demo-review__quote").count(),
                "svg_stars":page.locator(".sg-demo-review__stars svg").count(),
                "svg_topics":page.locator(".sg-demo-review__topic svg").count(),
                "images_inside_cards":page.locator(".sg-demo-review img, .sg-demo-review picture, .sg-demo-review video").count(),
                "stylesheet_href":page.locator('link[rel="stylesheet"][href*="internal-pages.css"]').get_attribute("href"),
                "first_card_columns":page.locator(".sg-demo-review--text").first.evaluate("(el)=>getComputedStyle(el).gridTemplateColumns"),
                "first_star_width":page.locator(".sg-demo-review__stars svg").first.evaluate("(el)=>Math.round(el.getBoundingClientRect().width)"),
                "horizontal_overflow":page.evaluate("document.documentElement.scrollWidth > document.documentElement.clientWidth"),
                "forbidden_ai_caption_count":page.get_by_text("ИИ‑иллюстрация · не фото заказчика",exact=False).count(),
                "forbidden_mock_label_count":page.get_by_text("Макет текста",exact=False).count()
            }
            if item["http"]!=200 or item["review_sections"]!=1 or item["review_cards"]!=20 or item["review_quotes"]!=20:
                raise RuntimeError(f"{mode}: restored review content count failed: "+json.dumps(item,ensure_ascii=False))
            if item["svg_stars"]!=100 or item["svg_topics"]!=20 or item["images_inside_cards"]!=0:
                raise RuntimeError(f"{mode}: SVG/photo review QA failed: "+json.dumps(item,ensure_ascii=False))
            if item["stylesheet_href"] is None or "text-reviews2" not in item["stylesheet_href"]:
                raise RuntimeError(f"{mode}: stylesheet cache key is not refreshed.")
            if item["first_star_width"]!=15:
                raise RuntimeError(f"{mode}: SVG star sizing did not load from refreshed CSS.")
            if item["horizontal_overflow"] or item["forbidden_ai_caption_count"] or item["forbidden_mock_label_count"]:
                raise RuntimeError(f"{mode}: layout or deleted-label regression: "+json.dumps(item,ensure_ascii=False))
            checks[mode]=item
            if mode=="desktop":
                page.screenshot(path=str(out/"otzyvy-restored-desktop-final.png"),full_page=True)
            else:
                page.screenshot(path=str(out/"otzyvy-restored-mobile-final.png"),full_page=True)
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
    if written and new_sha:
        try:
            current=api.hash(CSS).get("sha256")
            if current==new_sha:
                old_stream=io.BytesIO(old)
                api.upload_file(CSS,old_stream,overwrite=True,expected_target_sha256=current,create_parents=False,chunk_bytes=262144)
                report["rollback_performed"]=api.hash(CSS).get("sha256")==old_sha
        except Exception as rollback_exc:
            report["rollback_error"]=type(rollback_exc).__name__+": "+str(rollback_exc)[:300]

(out/"reviews-css-finish-report.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
print("REVIEWS_CSS_FINISH="+report["status"].upper())
print(json.dumps(report,ensure_ascii=False,indent=2))
if report["status"]!="success":
    raise RuntimeError(report.get("error","Unknown CSS finish error"))