from __future__ import annotations
import os,sys,json,hashlib,zipfile,traceback
from pathlib import Path
sys.path.insert(0,os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient

api=SiteFilesApiClient.from_environment()
root=Path(os.environ["CLOUD_TASK_ARTIFACTS"])
backup_dir=root/"prechange"
stage_dir=root/"staged"
backup_dir.mkdir(parents=True,exist_ok=True)
stage_dir.mkdir(parents=True,exist_ok=True)

expected={
 "index.php":"cfca4faf4dc336bf9fb6a24d05c34b5e470243d5e01925cff447c8f7fe8c3ab6",
 "site-page-router.php":"19815422f38c88c8f527c2713a20195f8ef3a962c22f9254e6c125584217a461",
 "styleguide.html":"d8bdb75238ba75ef8b9049107470f6a029edf9815b15ca0bb6d7291f045637de",
 "css/internal-pages.css":"96e74610c47b46dde4adbddfbc70a0162ce3a74712faa54892cc1eadbae1decd"
}
original={}
original_sha={}
for path,want in expected.items():
    raw=api.read_bytes(path)
    got=hashlib.sha256(raw).hexdigest()
    if got!=want:
        raise RuntimeError("Safe-write stopped: source hash changed for "+path+" (expected "+want+", received "+got+")")
    original[path]=raw
    original_sha[path]=got
    dest=backup_dir/path
    dest.parent.mkdir(parents=True,exist_ok=True)
    dest.write_bytes(raw)

def decode(raw):
    bom=raw.startswith(b"\xef\xbb\xbf")
    return raw.decode("utf-8-sig"),bom

def encode(s,bom):
    data=s.encode("utf-8")
    return (b"\xef\xbb\xbf"+data) if bom else data

# 1) Homepage: replace fictitious project/review cards with real navigation and an honest empty state.
idx,bom_idx=decode(original["index.php"])
p0=idx.find('<section class="section showcase-section sg-home-projects-section"')
r0=idx.find('<section class="section section--soft review-section"',p0)
c0=idx.find('<section class="section company-section"',r0)
if not (0<=p0<r0<c0):
    raise RuntimeError("Homepage section boundaries changed; no homepage write was made.")
home_replacement="""<section class="section showcase-section" id="works" aria-labelledby="works-title">
  <div class="wrap">
    <div class="showcase-heading">
      <div class="showcase-heading__copy">
        <div class="section-kicker">НАШИ РАБОТЫ</div>
        <h2 id="works-title">Фотогалерея <span>выполненных работ</span></h2>
        <p>Фотографии выполненных работ собраны в отдельной галерее.</p>
      </div>
    </div>
    <div class="showcase-footer">
      <span>Фотографии объектов и рабочих процессов</span>
      <a class="btn btn--shine" href="/raboty/"><span>Открыть фотогалерею</span><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 12h15M13 5l7 7-7 7"/></svg></a>
    </div>
  </div>
</section>

<section class="section section--soft review-section" id="reviews" aria-labelledby="reviews-title">
  <div class="wrap">
    <div class="showcase-heading">
      <div class="showcase-heading__copy">
        <div class="section-kicker">ОТЗЫВЫ КЛИЕНТОВ</div>
        <h2 id="reviews-title">Отзывы клиентов</h2>
        <p>Пока нет опубликованных отзывов.</p>
      </div>
    </div>
    <div class="showcase-footer">
      <span>Связаться с компанией</span>
      <a class="btn btn--shine" href="/kontakty/"><span>Контакты</span><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 12h15M13 5l7 7-7 7"/></svg></a>
    </div>
  </div>
</section>

"""
idx=idx[:p0]+home_replacement+idx[c0:]
if "демонстр" in idx.lower() or "/proekty/" in idx or "review-card" in idx or "sg-home-project-card" in idx:
    raise RuntimeError("Homepage cleanup validation failed; no homepage write was made.")
new_files={"index.php":encode(idx,bom_idx)}

# 2) Router: remove the invented review dataset and renderer.
router,bom_router=decode(original["site-page-router.php"])
obj=router.find("$objectVisuals = [")
portfolio=router.find("$portfolioFiles = [",obj)
if obj<0 or portfolio<=obj:
    raise RuntimeError("Review-data block boundaries changed; no router write was made.")
obj_line=router.rfind("\n",0,obj)+1
portfolio_line=router.rfind("\n",0,portfolio)+1
router=router[:obj_line]+router[portfolio_line:]
if "$objectVisuals" in router or "$demoReviewTexts" in router:
    raise RuntimeError("Invented review data remains in router source.")

# Replace invented project details and catalogue with a redirect to the genuine work gallery.
project=router.find("if ($slug === 'proekty') {")
reviews=router.find("if ($slug === 'otzyvy') {",project)
if project<0 or reviews<=project:
    raise RuntimeError("Project route boundaries changed; no router write was made.")
project_line=router.rfind("\n",0,project)+1
reviews_line=router.rfind("\n",0,reviews)+1
project_replacement="""    if ($slug === 'proekty') {
        $projectSlug = isset($_GET['project']) && is_string($_GET['project']) ? strtolower(trim($_GET['project'])) : '';
        if ($projectSlug !== '') {
            http_response_code(410);
            exit('Страница проекта больше не доступна.');
        }
        header('Location: /raboty/', true, 301);
        exit;
    }

"""
router=router[:project_line]+project_replacement+router[reviews_line:]

# Keep the reviews URL but replace invented identities, text and ratings with an honest empty state.
reviews=router.find("if ($slug === 'otzyvy') {")
raboty=router.find("} elseif ($slug === 'raboty') {",reviews)
if reviews<0 or raboty<=reviews:
    raise RuntimeError("Reviews route boundaries changed; no router write was made.")
reviews_line=router.rfind("\n",0,reviews)+1
raboty_line=router.rfind("\n",0,raboty)+1
review_replacement="""    if ($slug === 'otzyvy') {
        $pageTitle = 'Отзывы клиентов — Строй Гарант';
        $pageDescription = 'Отзывы клиентов компании Строй Гарант.';
        $pageHeroTitle = 'Отзывы клиентов';
        $pageHeroEyebrow = 'СТРОЙ ГАРАНТ · ОТЗЫВЫ КЛИЕНТОВ';
        $pageHeroIntro = 'Пока нет опубликованных отзывов.';
        $pageHeroImage = '';
        $pageRobots = 'noindex,follow';
        $pageStylesheetUrl = '/css/internal-pages.css?v=20261207-clean-public-content1';
        $main = '<div class="sg-service-page-cta"><div><span class="sg-eyebrow">СТРОЙ ГАРАНТ</span><strong>Пока нет опубликованных отзывов.</strong></div><a href="/kontakty/">Связаться с нами ' . sgp_icon('arrow-right', 'sg-arrow-icon') . '</a></div>';
"""
router=router[:reviews_line]+review_replacement+router[raboty_line:]
router=router.replace('/css/internal-pages.css?v=20261207-demo-reviews1','/css/internal-pages.css?v=20261207-clean-public-content1')
if "демонстр" in router.lower() or "sg-demo-review" in router or "$projectCatalog" in router or "$visualGallery" in router:
    raise RuntimeError("Router cleanup validation failed; no router write was made.")
if "Демонтаж" not in router:
    raise RuntimeError("Guard check failed: unrelated demolition content appears to have been removed.")
new_files["site-page-router.php"]=encode(router,bom_router)

# 3) Internal style-guide copy: remove the remaining visible demo labels.
style,bom_style=decode(original["styleguide.html"])
style_replacements={
    "Демонстрация работы модального окна.":"Модальное окно",
    "Пример модального окна":"Информационное окно",
    "Это демонстрация работы оверлеев. Нажмите Esc или кликните вне окна, чтобы закрыть.":"Нажмите Esc или кликните вне окна, чтобы закрыть."
}
for old,new in style_replacements.items():
    if style.count(old)!=1:
        raise RuntimeError("Style guide text boundary changed: "+old)
    style=style.replace(old,new)
if "демонстр" in style.lower():
    raise RuntimeError("Style guide still contains demo wording.")
new_files["styleguide.html"]=encode(style,bom_style)

# 4) Remove isolated CSS rules used only by the removed fabricated review cards.
css,bom_css=decode(original["css/internal-pages.css"])
marker="/* SG_DEMO_REVIEWS_20261207 */"
if css.count(marker)!=1:
    raise RuntimeError("Isolated review CSS marker changed; no stylesheet write was made.")
css=css[:css.find(marker)].rstrip()+"\n"
if "sg-demo" in css.lower():
    raise RuntimeError("Obsolete review CSS selectors remain.")
new_files["css/internal-pages.css"]=encode(css,bom_css)

# Validate all staged outputs before touching the live site.
for path,data in new_files.items():
    dest=stage_dir/path
    dest.parent.mkdir(parents=True,exist_ok=True)
    dest.write_bytes(data)
    if not data:
        raise RuntimeError("Refusing to upload an empty file: "+path)

# Save source copies in the job artifact for a durable rollback path.
backup_zip=root/"prechange-source-backup.zip"
with zipfile.ZipFile(backup_zip,"w",compression=zipfile.ZIP_DEFLATED,compresslevel=5) as z:
    for f in backup_dir.rglob("*"):
        if f.is_file():
            z.write(f,f.relative_to(backup_dir).as_posix())

report={
 "status":"staged",
 "source_sha256":original_sha,
 "new_sha256":{p:hashlib.sha256(d).hexdigest() for p,d in new_files.items()},
 "old_sizes":{p:len(original[p]) for p in original},
 "new_sizes":{p:len(new_files[p]) for p in new_files},
 "database_accessed":False,
 "database_modified":False,
 "site_files_modified":False,
 "backups":{"directory":str(backup_dir),"zip":str(backup_zip)},
 "changes":{
  "index.php":"Removed 13 fictitious project cards and 10 fictitious review cards; added a link to the real photo gallery and an honest empty reviews state.",
  "site-page-router.php":"Removed the fictitious project catalog/detail pages and 20 invented reviews; /proekty/ redirects to /raboty/, old project detail URLs return 410, /otzyvy/ displays an honest empty state.",
  "styleguide.html":"Replaced the remaining visible modal-demo labels with neutral interface wording.",
  "css/internal-pages.css":"Removed the isolated CSS block belonging to the deleted invented review cards."
 }
}
(root/"cleanup-staging-report.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")

# Upload only after each source hash is checked. Roll back any successfully changed file if an upload fails.
uploaded=[]
try:
    for path in ["site-page-router.php","index.php","styleguide.html","css/internal-pages.css"]:
        result=api.upload_file(path,stage_dir/path,overwrite=True,expected_target_sha256=original_sha[path],create_parents=False,chunk_bytes=1024*1024)
        uploaded.append(path)
        report.setdefault("upload_results",{})[path]=result
    # Verify the exact remote bytes, not just the upload response.
    remote_hashes={}
    for path in new_files:
        remote=api.hash(path)
        digest=remote.get("sha256") or remote.get("hash")
        if not isinstance(digest,str) or len(digest)!=64:
            remote_raw=api.read_bytes(path)
            digest=hashlib.sha256(remote_raw).hexdigest()
        remote_hashes[path]=digest
        if digest!=hashlib.sha256(new_files[path]).hexdigest():
            raise RuntimeError("Remote SHA-256 verification failed for "+path)
    report["remote_sha256"]=remote_hashes
    report["status"]="success"
    report["site_files_modified"]=True
except Exception as exc:
    report["status"]="failed"
    report["error"]=type(exc).__name__+": "+str(exc)
    rollback=[]
    for path in reversed(uploaded):
        try:
            api.upload_file(path,backup_dir/path,overwrite=True,expected_target_sha256=hashlib.sha256(new_files[path]).hexdigest(),create_parents=False,chunk_bytes=1024*1024)
            rollback.append({"path":path,"status":"restored"})
        except Exception as rollback_exc:
            rollback.append({"path":path,"status":"rollback_failed","error":type(rollback_exc).__name__+": "+str(rollback_exc)})
    report["rollback"]=rollback
    (root/"cleanup-final-report.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
    print(json.dumps(report,ensure_ascii=False,indent=2))
    raise

# Browser QA: desktop and mobile, public pages plus old project-detail URL and an unaffected service route.
qa={"desktop":[],"mobile":[],"database_accessed":False,"database_modified":False}
try:
    from playwright.sync_api import sync_playwright
    base="https://stroy-garant1.ru"
    checks=[
      ("/","home"),
      ("/otzyvy/","reviews"),
      ("/proekty/","projects_redirect"),
      ("/raboty/","work_gallery"),
      ("/proekty/asfaltovyy-vyezd-petrovskoe/","removed_old_project"),
      ("/o-kompanii/","about"),
      ("/uslugi/snos-i-demontazh/","demolition_service"),
      ("/styleguide.html","styleguide")
    ]
    with sync_playwright() as p:
        browser=p.chromium.launch(channel="chrome",headless=True)
        for label,viewport in [("desktop",{"width":1440,"height":1000}),("mobile",{"width":390,"height":844})]:
            context=browser.new_context(viewport=viewport)
            page=context.new_page()
            page_errors=[]
            page.on("pageerror",lambda e:page_errors.append(str(e)))
            results=[]
            for path,name in checks:
                entry={"path":path,"name":name}
                try:
                    response=page.goto(base+path,wait_until="domcontentloaded",timeout=45000)
                    entry["status"]=response.status if response else None
                    entry["final_url"]=page.url
                    body=page.locator("body").inner_text(timeout=10000)
                    low=body.lower()
                    entry["demo_word_count"]=low.count("демонстр")
                    entry["contains_fake_review_class"]=page.locator(".sg-demo-review, .review-card").count()>0
                    entry["contains_fake_home_project_cards"]=page.locator(".sg-home-project-card").count()>0
                    if name=="reviews":
                        entry["empty_state_present"]="пока нет опубликованных отзывов." in low
                    if name=="projects_redirect":
                        entry["redirected_to_work_gallery"]=page.url.rstrip("/").endswith("/raboty")
                    if name=="removed_old_project":
                        entry["expected_gone_status"]=entry["status"]==410
                    if name in ("home","reviews","work_gallery"):
                        sizes=page.evaluate("({width:document.documentElement.clientWidth,scroll:document.documentElement.scrollWidth})")
                        entry["horizontal_overflow"]=sizes["scroll"]>sizes["width"]+1
                    if entry["demo_word_count"]!=0:
                        raise RuntimeError("Visible demo wording remains on "+path)
                    if name in ("home","reviews","work_gallery","about","demolition_service","styleguide") and entry["status"]!=200:
                        raise RuntimeError("Unexpected HTTP status on "+path+": "+str(entry["status"]))
                    if name=="reviews" and not entry.get("empty_state_present"):
                        raise RuntimeError("Reviews page did not show the honest empty state.")
                    if name=="projects_redirect" and not entry.get("redirected_to_work_gallery"):
                        raise RuntimeError("Projects route did not redirect to the real work gallery.")
                    if name=="removed_old_project" and not entry.get("expected_gone_status"):
                        raise RuntimeError("Old fictitious project URL did not return HTTP 410.")
                    if entry.get("horizontal_overflow"):
                        raise RuntimeError("Horizontal overflow detected on "+path+" at "+label)
                except Exception as page_exc:
                    entry["error"]=type(page_exc).__name__+": "+str(page_exc)[:350]
                    results.append(entry)
                    raise
                results.append(entry)
            qa[label]=results
            qa[label+"_page_errors"]=page_errors
            context.close()
        browser.close()
    report["browser_qa"]=qa
    report["browser_qa_status"]="success"
except Exception as qa_exc:
    report["browser_qa"]=qa
    report["browser_qa_status"]="failed"
    report["browser_qa_error"]=type(qa_exc).__name__+": "+str(qa_exc)[:500]

report["status"]="success" if report["browser_qa_status"]=="success" else "published_qa_failed"
report["site_files_modified"]=True
report["database_accessed"]=False
report["database_modified"]=False
(root/"cleanup-final-report.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
print(json.dumps(report,ensure_ascii=False,indent=2)[:50000])
print("TASK_FINISHED")
