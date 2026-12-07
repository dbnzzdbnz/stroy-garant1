from __future__ import annotations
import base64, hashlib, json, os, re, shutil, subprocess, sys, tempfile, traceback
from pathlib import Path
from playwright.sync_api import sync_playwright

sys.path.insert(0, os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient

api=SiteFilesApiClient.from_environment()
EXPECTED_SHA="7b296e38294b7d4dddde565b85e7d56e60ec24a1b789df0e84c08d099299dbd2"
AI_SPAN='<span>ИИ‑иллюстрация · не фото заказчика</span>'
LABEL_SPAN='<span class="review-card__label">Макет текста</span>'
CTA_OLD='<div class="showcase-footer"><span>Демонстрационные примеры. Используйте подтверждённые отзывы и согласованные фотографии клиентов.</span><a class="btn btn--shine" href="#contacts"><span>Подробнее</span>'
CTA_NEW='<div class="showcase-footer"><span>Демонстрационные примеры. Используйте подтверждённые отзывы и согласованные фотографии клиентов.</span><a class="btn btn--shine" href="/otzyvy/"><span>Подробнее</span>'
FORBIDDEN_TEXTS=["ИИ‑иллюстрация · не фото заказчика","Макет текста"]
report={
 "status":"running","site":"https://stroy-garant1.ru/",
 "database_accessed":False,"database_modified":False,
 "files_modified":[],"backup":None,"before":{},"after":{},
 "removed":{"ai_caption":0,"mock_label":0},"cta":{},
 "global_active_source_scan":{},"php_lint":{},"browser_qa":{},
 "rollback_performed":False,"credentials_emitted":False
}
artifacts=Path(os.environ["CLOUD_TASK_ARTIFACTS"])
artifacts.mkdir(parents=True,exist_ok=True)
old_bytes=b""
new_bytes=b""
old_sha=""
new_sha=""
written=False
backup_path=None

def sha(data:bytes)->str:
 return hashlib.sha256(data).hexdigest()

def upload(path:str,data:bytes,expected_hash:str):
 tmp=Path(tempfile.mkstemp(prefix="site-edit-",suffix=".php")[1])
 try:
  tmp.write_bytes(data)
  return api.upload_file(path,tmp,overwrite=True,expected_target_sha256=expected_hash,create_parents=False,chunk_bytes=262144)
 finally:
  try: tmp.unlink(missing_ok=True)
  except Exception: pass

try:
 caps=api.capabilities(refresh=True)
 features=caps.get("features",{}) if isinstance(caps,dict) else {}
 if not isinstance(features,dict) or features.get("resumable_upload") is not True:
  raise RuntimeError("Resumable upload capability unavailable; no changes made.")
 current=api.hash("index.php")
 old_bytes=api.read_bytes("index.php")
 old_sha=sha(old_bytes)
 if old_sha!=EXPECTED_SHA or current.get("sha256")!=EXPECTED_SHA:
  raise RuntimeError("index.php changed after audit; no changes made.")
 source=old_bytes.decode("utf-8-sig")
 counts={
  "ai_caption":source.count(AI_SPAN),
  "mock_label":source.count(LABEL_SPAN),
  "review_cta":source.count(CTA_OLD)
 }
 report["before"]={"index.php":{"size":len(old_bytes),"sha256":old_sha},"target_counts":counts}
 if counts!={"ai_caption":10,"mock_label":10,"review_cta":1}:
  raise RuntimeError("Source guard mismatch: expected 10 of each label and exactly one review CTA; no changes made.")
 changed=source.replace(AI_SPAN,"")
 changed=changed.replace(LABEL_SPAN,"")
 changed=changed.replace(CTA_OLD,CTA_NEW,1)
 if changed.count(AI_SPAN) or changed.count(LABEL_SPAN) or changed.count("Макет текста"):
  raise RuntimeError("Target labels remain in the edited index.php; no changes made.")
 if changed.count(CTA_NEW)!=1:
  raise RuntimeError("The review CTA link did not update exactly once; no changes made.")
 start=changed.find('<section class="section section--soft review-section"')
 if start<0:
  raise RuntimeError("Could not locate the homepage reviews section; no changes made.")
 end=changed.find("</section>",start)
 if end<0:
  raise RuntimeError("Homepage reviews section is not closed; no changes made.")
 review_html=changed[start:end+len("</section>")]
 if review_html.count('href="/otzyvy/"')!=1:
  raise RuntimeError("The reviews section does not contain exactly one /otzyvy/ CTA.")
 if any(term in review_html for term in FORBIDDEN_TEXTS):
  raise RuntimeError("A forbidden review label remains inside the reviews section.")
 new_bytes=changed.encode("utf-8")
 new_sha=sha(new_bytes)
 report["removed"]={"ai_caption":counts["ai_caption"],"mock_label":counts["mock_label"]}
 report["cta"]={"review_details_button_before":"#contacts","review_details_button_after":"/otzyvy/","updated_exactly_once":True}
 report["planned_diff"]={"file":"index.php","bytes_before":len(old_bytes),"bytes_after":len(new_bytes),"sha256_before":old_sha,"sha256_after":new_sha,"other_files_changed":False}

 # Keep a verified private backup before changing the live file.
 base="private-backups/index-php-review-label-cleanup-20261207.bak"
 backup_path=base
 suffix=2
 while api.exists(backup_path) and suffix<20:
  backup_path=f"private-backups/index-php-review-label-cleanup-20261207-{suffix}.bak"
  suffix+=1
 if api.exists(backup_path):
  raise RuntimeError("Could not select an unused private backup path.")
 api.copy("index.php",backup_path,create_parents=True)
 backup_hash=api.hash(backup_path)
 if backup_hash.get("sha256")!=old_sha:
  raise RuntimeError("Private backup hash mismatch; no live changes made.")
 report["backup"]={"path":backup_path,"sha256":old_sha,"verified":True}

 # Lint locally before upload.
 php=shutil.which("php")
 if php:
  with tempfile.NamedTemporaryFile(prefix="index-php-lint-",suffix=".php",delete=False) as f:
   lint_path=Path(f.name); f.write(new_bytes)
  try:
   lint=subprocess.run([php,"-l",str(lint_path)],capture_output=True,text=True,timeout=30)
   report["php_lint"]={"available":True,"returncode":lint.returncode,"stdout":lint.stdout.strip(),"stderr":lint.stderr.strip()}
   if lint.returncode!=0: raise RuntimeError("PHP syntax check failed before deployment.")
  finally:
   lint_path.unlink(missing_ok=True)
 else:
  report["php_lint"]={"available":False,"note":"PHP CLI unavailable on runner; browser/source validation will be used."}

 # Publish only index.php with compare-and-swap protection.
 if api.hash("index.php").get("sha256")!=old_sha:
  raise RuntimeError("index.php changed before publish; no changes made.")
 upload("index.php",new_bytes,old_sha)
 written=True
 post=api.hash("index.php")
 if post.get("sha256")!=new_sha:
  raise RuntimeError("Post-upload index.php hash mismatch.")
 readback=api.read_bytes("index.php")
 if sha(readback)!=new_sha:
  raise RuntimeError("index.php read-back bytes do not match the deployed payload.")
 deployed=readback.decode("utf-8-sig")
 if any(t in deployed for t in FORBIDDEN_TEXTS) or deployed.count("Макет текста")!=0:
  raise RuntimeError("Forbidden label text remains after write.")
 if deployed.count(CTA_NEW)!=1:
  raise RuntimeError("The /otzyvy/ review CTA did not survive write verification.")
 report["after"]["index.php"]={"size":len(readback),"sha256":new_sha,"read_back_verified":True}
 report["files_modified"]=["index.php"]

 # Search active root-level HTML/PHP files for both exact user-specified labels.
 listing=api.list_dir("",limit=1000)
 entries=listing.get("entries",listing.get("items",[]))
 active=[]
 for entry in entries:
  path=entry.get("path") or entry.get("name")
  typ=entry.get("type")
  if typ=="file" and isinstance(path,str) and path.lower().endswith((".php",".html")):
   active.append(path)
 scan={}
 for path in sorted(set(active)):
  try:
   if path=="index.php":
    content=deployed
   elif path=="site-page-router.php":
    # The active router was read in the immediately preceding audit; require its audited hash.
    meta=api.hash(path)
    if meta.get("sha256")!="ac493186a884f6cd0366bae565e9a7bd615d2a7a3474e7eeae82b2b06819ad65":
     raise RuntimeError("Router changed since audited source scan.")
    scan[path]={"sha256":meta.get("sha256"),"verified_against_previous_full_scan":True,"ai_caption":0,"mock_label":0}
    continue
   else:
    content=api.read_bytes(path).decode("utf-8-sig",errors="replace")
   scan[path]={
    "ai_caption":content.count("ИИ‑иллюстрация · не фото заказчика"),
    "mock_label":content.count("Макет текста")
   }
  except Exception as exc:
   scan[path]={"error":type(exc).__name__+": "+str(exc)[:180]}
   raise
 report["global_active_source_scan"]=scan
 offenders={p:v for p,v in scan.items() if v.get("ai_caption",0) or v.get("mock_label",0)}
 if offenders:
  raise RuntimeError("The requested labels remain in active top-level source files: "+json.dumps(offenders,ensure_ascii=False))

 # Live browser QA: homepage labels are gone, review CTA points to /otzyvy/, destination remains clean.
 console_errors=[]
 page_errors=[]
 pages={}
 with sync_playwright() as p:
  browser=p.chromium.launch(channel="chrome",headless=True)
  page=browser.new_page(viewport={"width":1440,"height":1000},device_scale_factor=1,extra_http_headers={"Cache-Control":"no-cache","Pragma":"no-cache"})
  page.on("console",lambda msg: console_errors.append(msg.text) if msg.type=="error" else None)
  page.on("pageerror",lambda exc: page_errors.append(str(exc)))
  checks=[
   ("home","https://stroy-garant1.ru/?sg-review-cleanup-check=20261207"),
   ("reviews","https://stroy-garant1.ru/otzyvy/?sg-review-cleanup-check=20261207"),
   ("portfolio","https://stroy-garant1.ru/raboty/"),
   ("about","https://stroy-garant1.ru/o-kompanii/")
  ]
  for key,url in checks:
   response=page.goto(url,wait_until="domcontentloaded",timeout=60000)
   page.wait_for_timeout(450)
   if response is None or response.status!=200:
    raise RuntimeError(f"Browser QA: {key} returned HTTP {None if response is None else response.status}")
   pages[key]={"url":url,"status":response.status,"title":page.title()}
   if key=="home":
    review=page.locator("#reviews")
    if review.count()!=1: raise RuntimeError("Homepage must contain exactly one #reviews section.")
    if page.locator("#reviews .review-card").count()!=10:
     raise RuntimeError("Expected 10 existing review cards; this edit should remove labels only.")
    labels=page.locator("#reviews .review-card__label").count()
    visible=review.inner_text()
    markup=review.inner_html()
    if labels!=0 or "ИИ‑иллюстрация · не фото заказчика" in (visible+markup) or "Макет текста" in (visible+markup):
     raise RuntimeError("One or more requested labels remain in live homepage review section.")
    hrefs=review.locator(".showcase-footer a.btn--shine").evaluate_all("(els)=>els.map(a=>a.getAttribute('href'))")
    if hrefs!=["/otzyvy/"]:
     raise RuntimeError("Homepage reviews detail button has wrong target: "+repr(hrefs))
    pages[key].update({"review_cards":10,"ai_caption_labels":0,"mock_text_labels":0,"review_details_hrefs":hrefs,"truthful_disclaimer_retained":"Портреты созданы ИИ" in visible})
    page.locator("#reviews").screenshot(path=str(artifacts/"homepage-reviews-after-cleanup.png"))
   elif key=="reviews":
    body=page.locator("body").inner_text()
    content=page.content()
    if "ИИ‑иллюстрация · не фото заказчика" in body+content or "Макет текста" in body+content:
     raise RuntimeError("Requested label text remains on /otzyvy/.")
    if page.locator(".review-card__label, .sg-demo-review, .sg-demo-reviews").count()!=0:
     raise RuntimeError("The reviews destination unexpectedly contains demo review blocks.")
    pages[key].update({"requested_labels":0,"demo_review_nodes":0})
  browser.close()
 if page_errors:
  raise RuntimeError("Browser page errors: "+" | ".join(page_errors[:8]))
 report["browser_qa"]={"pages":pages,"page_errors":page_errors,"console_errors":console_errors[:20],"status":"success"}
 report["status"]="success"

except Exception as exc:
 report["status"]="failed"
 report["error"]=type(exc).__name__+": "+str(exc)
 report["traceback"]=traceback.format_exc()[-8000:]
 # Roll back only our own exact payload, never overwrite a later edit.
 if written and new_sha:
  try:
   if api.hash("index.php").get("sha256")==new_sha:
    upload("index.php",old_bytes,new_sha)
    report["rollback_performed"]=True
    report["rollback_sha256_verified"]=api.hash("index.php").get("sha256")==old_sha
  except Exception as rollback_exc:
   report["rollback_error"]=type(rollback_exc).__name__+": "+str(rollback_exc)[:300]

(artifacts/"homepage-review-cleanup-deployment-report.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
print("HOMEPAGE_REVIEW_CLEANUP="+report["status"].upper())
print(json.dumps(report,ensure_ascii=False,indent=2))
if report["status"]!="success":
 raise RuntimeError(report.get("error","Unknown homepage review cleanup failure"))