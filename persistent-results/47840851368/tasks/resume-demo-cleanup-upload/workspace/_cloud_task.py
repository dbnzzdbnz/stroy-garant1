from __future__ import annotations
import os,sys,json,hashlib,time,traceback
from pathlib import Path
sys.path.insert(0,os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient

api=SiteFilesApiClient.from_environment()
root=Path(os.environ["CLOUD_TASK_ARTIFACTS"])
backup=root/"prechange"
stage=root/"staged"
backup.mkdir(parents=True,exist_ok=True)
stage.mkdir(parents=True,exist_ok=True)
expected={
 "index.php":"cfca4faf4dc336bf9fb6a24d05c34b5e470243d5e01925cff447c8f7fe8c3ab6",
 "site-page-router.php":"19815422f38c88c8f527c2713a20195f8ef3a962c22f9254e6c125584217a461",
 "styleguide.html":"d8bdb75238ba75ef8b9049107470f6a029edf9815b15ca0bb6d7291f045637de",
 "css/internal-pages.css":"96e74610c47b46dde4adbddfbc70a0162ce3a74712faa54892cc1eadbae1decd"
}
old={}
for p,w in expected.items():
    raw=api.read_bytes(p)
    digest=hashlib.sha256(raw).hexdigest()
    if digest!=w:
        raise RuntimeError("Unexpected live-file version; stopped safely at "+p+": "+digest)
    old[p]=raw
    dest=backup/p
    dest.parent.mkdir(parents=True,exist_ok=True)
    dest.write_bytes(raw)

def decode(raw):
    return raw.decode("utf-8-sig"),raw.startswith(b"\xef\xbb\xbf")
def encode(text,bom):
    data=text.encode("utf-8")
    return b"\xef\xbb\xbf"+data if bom else data

idx,bom=decode(old["index.php"])
p0=idx.find('<section class="section showcase-section sg-home-projects-section"')
r0=idx.find('<section class="section section--soft review-section"',p0)
c0=idx.find('<section class="section company-section"',r0)
if not (0<=p0<r0<c0): raise RuntimeError("Homepage section boundaries changed.")
home="""<section class="section showcase-section" id="works" aria-labelledby="works-title">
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
idx=idx[:p0]+home+idx[c0:]
if "демонстр" in idx.lower() or "/proekty/" in idx or "review-card" in idx: raise RuntimeError("Homepage content check failed.")
new={"index.php":encode(idx,bom)}

router,bom=decode(old["site-page-router.php"])
obj=router.find("$objectVisuals = [")
portfolio=router.find("$portfolioFiles = [",obj)
if obj<0 or portfolio<=obj: raise RuntimeError("Invented review-data boundaries changed.")
router=router[:router.rfind("\n",0,obj)+1]+router[router.rfind("\n",0,portfolio)+1:]
if "$objectVisuals" in router or "$demoReviewTexts" in router: raise RuntimeError("Review data remains.")
project=router.find("if ($slug === 'proekty') {")
reviews=router.find("if ($slug === 'otzyvy') {",project)
if project<0 or reviews<=project: raise RuntimeError("Project route boundaries changed.")
project_block="""    if ($slug === 'proekty') {
        $projectSlug = isset($_GET['project']) && is_string($_GET['project']) ? strtolower(trim($_GET['project'])) : '';
        if ($projectSlug !== '') {
            http_response_code(410);
            exit('Страница проекта больше не доступна.');
        }
        header('Location: /raboty/', true, 301);
        exit;
    }

"""
router=router[:router.rfind("\n",0,project) + 1]+project_block+router[router.rfind("\n",0,reviews)+1:]
reviews=router.find("if ($slug === 'otzyvy') {")
raboty=router.find("} elseif ($slug === 'raboty') {",reviews)
if reviews<0 or raboty<=reviews: raise RuntimeError("Reviews route boundaries changed.")
review_block="""    if ($slug === 'otzyvy') {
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
router=router[:router.rfind("\n",0,reviews)+1]+review_block+router[router.rfind("\n",0,raboty)+1:]
router=router.replace('/css/internal-pages.css?v=20261207-demo-reviews1','/css/internal-pages.css?v=20261207-clean-public-content1')
if "демонстр" in router.lower() or "sg-demo-review" in router or "$projectCatalog" in router or "$visualGallery" in router:
    raise RuntimeError("Router content check failed.")
if "Демонтаж" not in router: raise RuntimeError("Unrelated demolition text check failed.")
new["site-page-router.php"]=encode(router,bom)

style,bom=decode(old["styleguide.html"])
for a,b in {
 "Демонстрация работы модального окна.":"Модальное окно",
 "Пример модального окна":"Информационное окно",
 "Это демонстрация работы оверлеев. Нажмите Esc или кликните вне окна, чтобы закрыть.":"Нажмите Esc или кликните вне окна, чтобы закрыть."
}.items():
    if style.count(a)!=1: raise RuntimeError("Style guide marker mismatch: "+a)
    style=style.replace(a,b)
if "демонстр" in style.lower(): raise RuntimeError("Style guide content check failed.")
new["styleguide.html"]=encode(style,bom)

css,bom=decode(old["css/internal-pages.css"])
marker="/* SG_DEMO_REVIEWS_20261207 */"
if css.count(marker)!=1: raise RuntimeError("Review CSS marker mismatch.")
css=css[:css.find(marker)].rstrip()+"\n"
if "sg-demo" in css.lower(): raise RuntimeError("Review CSS selectors remain.")
new["css/internal-pages.css"]=encode(css,bom)

for path,data in new.items():
    f=stage/path
    f.parent.mkdir(parents=True,exist_ok=True)
    f.write_bytes(data)

report={"status":"staged","database_accessed":False,"database_modified":False,
 "old_sha256":expected,"new_sha256":{p:hashlib.sha256(v).hexdigest() for p,v in new.items()},
 "old_sizes":{p:len(old[p]) for p in old},"new_sizes":{p:len(new[p]) for p in new},
 "resumed_upload_id":"87abc7d7c19432bb2aa07fda7bd36326",
 "backups":str(backup),"staging":str(stage)}

def remote_sha(path):
    v=api.hash(path)
    return v.get("sha256") or v.get("hash")

def upload_new(path):
    want=hashlib.sha256(new[path]).hexdigest()
    current=remote_sha(path)
    if current==want: return {"path":path,"status":"already_uploaded","sha256":current}
    if current!=expected[path]: raise RuntimeError("Live file has unexpected hash before write: "+path+" "+str(current))
    for attempt in range(1,6):
        try:
            result=api.upload_file(path,stage/path,overwrite=True,expected_target_sha256=expected[path],create_parents=False,chunk_bytes=1024*1024)
            return {"path":path,"status":"uploaded","result":result}
        except Exception as exc:
            upload_id=getattr(exc,"upload_id",None)
            if upload_id:
                try:
                    result=api.resume_upload(upload_id,stage/path,chunk_bytes=1024*1024)
                    return {"path":path,"status":"resumed","upload_id":upload_id,"result":result}
                except Exception:
                    if attempt==5: raise
            elif attempt==5:
                raise
            time.sleep(min(2*attempt,8))
    raise RuntimeError("Upload retry limit reached for "+path)

upload_results=[]
# The first file from the previous interrupted run is resumed using its original server-side session.
route_want=hashlib.sha256(new["site-page-router.php"]).hexdigest()
route_current=remote_sha("site-page-router.php")
if route_current==route_want:
    upload_results.append({"path":"site-page-router.php","status":"already_uploaded"})
elif route_current==expected["site-page-router.php"]:
    last=None
    for attempt in range(1,7):
        try:
            result=api.resume_upload("87abc7d7c19432bb2aa07fda7bd36326",stage/"site-page-router.php",chunk_bytes=1024*1024)
            upload_results.append({"path":"site-page-router.php","status":"resumed","result":result})
            last=None
            break
        except Exception as exc:
            last=exc
            time.sleep(min(2*attempt,10))
    if last is not None: raise last
else:
    raise RuntimeError("Router hash is neither pre-change nor expected new version.")

for path in ["index.php","styleguide.html","css/internal-pages.css"]:
    upload_results.append(upload_new(path))

remote={}
for path in new:
    digest=remote_sha(path)
    remote[path]=digest
    if digest!=hashlib.sha256(new[path]).hexdigest():
        raise RuntimeError("Final SHA-256 verification failed for "+path)

report.update({"status":"success","site_files_modified":True,"upload_results":upload_results,"remote_sha256":remote})
(root/"cleanup-resume-report.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
print(json.dumps(report,ensure_ascii=False,indent=2))
print("TASK_FINISHED")
